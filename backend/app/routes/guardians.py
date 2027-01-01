from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models import Guardian, AuditLog
from app.providers import (
    get_integrations_status,
    verify_service_connection,
    record_verification_result,
    _fingerprint,
    get_email_provider,
    get_sms_provider,
    get_telephony_provider,
    get_voice_provider,
)
from app.providers.base import ProviderResult
from app.providers.sms import mask_phone_number
from app.models import NotificationLog
from app.services.env_config import update_env_and_reload
from app.services.security import guardian_required, validate_phone, normalize_e164_phone, get_guardian_patient_ids
from app.i18n.translations import normalize_language
from app.services.audit import log_audit

guardians_bp = Blueprint("guardians", __name__, url_prefix="/api/guardians")


@guardians_bp.route("/profile", methods=["GET"])
@guardian_required
def get_profile(guardian: Guardian):
    return jsonify({"guardian": guardian.to_dict()}), 200


@guardians_bp.route("/profile", methods=["PUT", "PATCH"])
@guardian_required
def update_profile(guardian: Guardian):
    data = request.get_json(silent=True) or {}
    if "full_name" in data and len((data["full_name"] or "").strip()) >= 2:
        guardian.full_name = data["full_name"].strip()
    if "phone" in data:
        if not validate_phone(data["phone"]):
            return jsonify({"error": "Invalid phone number."}), 400
        guardian.user.phone = data["phone"].strip()
    if "relationship_default" in data:
        guardian.relationship_default = (data["relationship_default"] or "").strip()
    if "preferred_language" in data:
        guardian.preferred_language = normalize_language(data["preferred_language"])
    for flag in ("notify_sms", "notify_email", "notify_dashboard"):
        if flag in data:
            setattr(guardian, flag, bool(data[flag]))

    log_audit(
        action="guardian_profile_updated",
        resource_type="guardian",
        resource_id=guardian.id,
        actor_user_id=guardian.user_id,
        actor_role="guardian",
    )
    db.session.commit()
    return jsonify({"guardian": guardian.to_dict()}), 200


@guardians_bp.route("/integrations", methods=["GET"])
@guardian_required
def integrations_status(guardian: Guardian):
    return jsonify({"integrations": get_integrations_status()}), 200


@guardians_bp.route("/integrations/configure", methods=["POST"])
@guardian_required
def configure_integrations(guardian: Guardian):
    """Save external provider credentials to backend/.env and hot-reload runtime config.

    Never echoes secrets back to the browser.
    """
    data = request.get_json(silent=True) or {}
    try:
        updated_keys = update_env_and_reload(data)
    except OSError as exc:
        return jsonify({"error": str(exc)}), 400
    if not updated_keys:
        return jsonify({"error": "No valid credential fields provided."}), 400
    log_audit(
        action="integrations_updated",
        resource_type="system",
        actor_user_id=guardian.user_id,
        actor_role="guardian",
        metadata={"updated_keys": updated_keys},
    )
    db.session.commit()
    return jsonify({
        "updated_keys": updated_keys,
        "integrations": get_integrations_status(),
        "message": f"Saved {len(updated_keys)} setting(s) and reloaded immediately.",
    }), 200


@guardians_bp.route("/integrations/verify/<service>", methods=["POST"])
@guardian_required
def verify_integration(guardian: Guardian, service: str):
    """NON-destructive connection check — NEVER sends SMS/email, NEVER places calls, NEVER clones voice."""
    res = verify_service_connection(service)
    log_audit(
        action=f"integration_verified_{service.lower()}",
        resource_type="integration",
        actor_user_id=guardian.user_id,
        actor_role="guardian",
        metadata={"status": res.status, "ok": res.ok},
    )
    db.session.commit()
    return jsonify({
        "ok": res.ok,
        "status": res.status,
        "provider": res.provider,
        "message": res.message,
        **({} if res.ok else {"error": res.message}),
        "integrations": get_integrations_status(),
    }), (200 if res.ok else 400)


@guardians_bp.route("/integrations/test/<service>", methods=["POST"])
@guardian_required
def test_integration(guardian: Guardian, service: str):
    """Send a test Email / SMS, or run non-destructive verification for Twilio/Voice."""
    data = request.get_json(silent=True) or {}
    svc = service.lower()

    if svc == "email":
        to_email = (data.get("to") or guardian.user.email or "").strip()
        if not to_email:
            return jsonify({"error": "Provide a recipient email address."}), 400
        res = get_email_provider().send_email(
            to_email,
            "CareBridge AI – Test Email Alert",
            "Your CareBridge AI email notification channel is working! Medicine reminders and missed-response alerts will arrive here.",
        )
        return jsonify({
            "ok": res.ok,
            "status": res.status,
            "provider": res.provider,
            "message": res.message,
            **({} if res.ok else {"error": res.message}),
        }), (200 if res.ok else 400)

    if svc == "sms":
        raw_phone = (data.get("to") or guardian.user.phone or "").strip()
        if not raw_phone:
            return jsonify({"error": "Provide a recipient mobile number."}), 400
        to_phone = normalize_e164_phone(raw_phone)
        masked_to = mask_phone_number(to_phone)
        msg_text = (data.get("message") or "").strip() or (
            "CareBridge AI Test SMS: Your medication reminder SMS gateway is configured."
        )
        dlt_vars = data.get("dlt_variables")
        sm = get_sms_provider()
        res = sm.send_sms(to_phone, msg_text, dlt_variables=dlt_vars)

        # Persist honest test SMS log with request_id so DLR can be checked afterward
        test_log = NotificationLog(
            guardian_id=guardian.id,
            patient_id=None,
            event_id=None,
            alert_type="test_sms",
            channel="sms",
            recipient=to_phone,
            subject="CareBridge AI – Manual Test SMS",
            body=msg_text,
            status=res.status,  # sent | failed | unconfigured (NEVER faked delivered!)
            provider=res.provider,
            provider_message_id=res.external_id,
            error_message=None if res.ok else res.message,
        )
        db.session.add(test_log)

        # Update integration status honestly based on ACTUAL send result
        # (never show Connected when Fast2SMS rejects with HTTP 400!)
        sms_fp = _fingerprint(
            sm.provider,
            sm.api_key,
            sm.api_secret,
            sm.sender_id,
            sm.fast2sms_api_key,
            sm.fast2sms_route,
            sm.fast2sms_dlt_message_id,
            str(sm.enabled),
        )
        if res.ok:
            cache_res = ProviderResult(
                ok=True,
                status="connected",
                provider=res.provider,
                external_id=res.external_id,
                message=f"Last test SMS accepted by {res.provider} (status: {res.status.upper()}, request_id: {res.external_id}). Check Delivery Report to confirm handset delivery.",
            )
        elif res.status == "unconfigured":
            cache_res = ProviderResult(ok=False, status="needs_credentials", provider=res.provider, message=res.message)
        else:
            cache_res = ProviderResult(ok=False, status="connection_failed", provider=res.provider, message=res.message)
        record_verification_result("sms", sms_fp, cache_res)

        log_audit(
            action="manual_sms_test",
            resource_type="integration",
            actor_user_id=guardian.user_id,
            actor_role="guardian",
            metadata={
                "provider": res.provider,
                "route": sm.fast2sms_route if sm.provider == "fast2sms" else None,
                "masked_to": masked_to,
                "status": res.status,
                "request_id": res.external_id,
            },
        )
        db.session.commit()

        d = res.data or {}
        return jsonify({
            "ok": res.ok,
            "status": res.status,
            "provider": res.provider,
            "route": d.get("route") or (sm.fast2sms_route if sm.provider == "fast2sms" else None),
            "http_status": d.get("http_status"),
            "request_id": res.external_id,
            "masked_to": masked_to,
            "raw_response_message": d.get("raw_response_message"),
            "failure_reason": d.get("failure_reason") or (None if res.ok else res.message),
            "delivery_report_available": bool(res.external_id and sm.provider == "fast2sms"),
            "notification_log_id": test_log.id,
            "message": res.message,
            **({} if res.ok else {"error": res.message}),
            "integrations": get_integrations_status(),
        }), (200 if res.ok else 400)

    if svc == "telephony_ivr":
        # Non-destructive check by default — NEVER place a real phone call without explicit confirm!
        if not data.get("confirm_real_call"):
            res = verify_service_connection("telephony_ivr")
            return jsonify({"ok": res.ok, "status": res.status, "provider": res.provider, "message": res.message, "integrations": get_integrations_status()}), (200 if res.ok else 400)
        to_phone = normalize_e164_phone(data.get("to") or guardian.user.phone or "")
        res = get_telephony_provider().place_outbound_call(to_phone, "test-verification")
        return jsonify({"ok": res.ok, "status": res.status, "provider": res.provider, "message": res.message, "to": to_phone}), (200 if res.ok else 400)

    if svc == "voice_cloning":
        res = verify_service_connection("voice_cloning")
        return jsonify({"ok": res.ok, "status": res.status, "provider": res.provider, "message": res.message, "integrations": get_integrations_status()}), (200 if res.ok else 400)

    return jsonify({"error": f"Unknown service '{service}'."}), 404


@guardians_bp.route("/integrations/sms/delivery-report/<request_id>", methods=["GET"])
@guardian_required
def check_fast2sms_dlr(guardian: Guardian, request_id: str):
    """Fetch live Fast2SMS Delivery Report by request_id (read-only)."""
    res = get_sms_provider().fetch_delivery_report(request_id)
    return jsonify({
        "ok": res.ok,
        "status": res.status,
        "provider": res.provider,
        "request_id": request_id,
        "message": res.message,
        "data": res.data,
    }), (200 if res.ok else 400)


@guardians_bp.route("/audit-logs", methods=["GET"])
@guardian_required
def get_audit_logs(guardian: Guardian):
    pids = get_guardian_patient_ids(guardian)
    logs = (
        AuditLog.query.filter(
            db.or_(AuditLog.actor_user_id == guardian.user_id, AuditLog.patient_id.in_(pids) if pids else False)
        )
        .order_by(AuditLog.created_at.desc())
        .limit(100)
        .all()
    )
    return jsonify({"audit_logs": [l.to_dict() for l in logs]}), 200
