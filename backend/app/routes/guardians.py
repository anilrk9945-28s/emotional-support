from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models import Guardian, AuditLog
from app.providers import (
    get_integrations_status,
    get_email_provider,
    get_sms_provider,
    get_telephony_provider,
    get_voice_provider,
)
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
    updated_keys = update_env_and_reload(data)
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


@guardians_bp.route("/integrations/test/<service>", methods=["POST"])
@guardian_required
def test_integration(guardian: Guardian, service: str):
    """Send a REAL test Email / SMS / IVR Call / Voice API ping using configured credentials."""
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
        return jsonify({"ok": res.ok, "status": res.status, "provider": res.provider, "message": res.message}), (200 if res.ok else 400)

    if svc == "sms":
        to_phone = normalize_e164_phone(data.get("to") or guardian.user.phone or "")
        if not to_phone:
            return jsonify({"error": "Provide a recipient mobile number."}), 400
        res = get_sms_provider().send_sms(
            to_phone,
            "CareBridge AI Test SMS: Your medication reminder SMS gateway is connected!",
        )
        return jsonify({"ok": res.ok, "status": res.status, "provider": res.provider, "message": res.message, "to": to_phone}), (200 if res.ok else 400)

    if svc == "telephony_ivr":
        to_phone = normalize_e164_phone(data.get("to") or guardian.user.phone or "")
        res = get_telephony_provider().place_outbound_call(to_phone, "test-verification")
        return jsonify({"ok": res.ok, "status": res.status, "provider": res.provider, "message": res.message, "to": to_phone}), (200 if res.ok else 400)

    if svc == "voice_cloning":
        vp = get_voice_provider()
        if not vp.is_configured:
            return jsonify({"ok": False, "status": "unconfigured", "provider": vp.provider, "message": "Set VOICE_PROVIDER_API_KEY first."}), 400
        return jsonify({"ok": True, "status": "configured", "provider": vp.provider, "message": f"{vp.provider} API key is loaded and ready for voice cloning & TTS."}), 200

    return jsonify({"error": f"Unknown service '{service}'."}), 404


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
