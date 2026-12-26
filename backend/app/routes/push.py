"""Web Push subscription endpoints — strictly bound to authenticated patient accounts."""
import logging
from flask import Blueprint, request, jsonify, current_app
from app.extensions import db
from app.models import Patient, PushSubscription
from app.services.security import patient_required
from app.services.push_service import is_push_configured, send_web_push_to_patient
from app.services.audit import log_audit

push_bp = Blueprint("push", __name__, url_prefix="/api/push")
logger = logging.getLogger("carebridge.webpush")


@push_bp.route("/vapid-public-key", methods=["GET"])
def get_vapid_public_key():
    """Return ONLY the public VAPID key (never the private key!)."""
    pub_key = (current_app.config.get("VAPID_PUBLIC_KEY") or "").strip()
    configured = is_push_configured()
    return jsonify({
        "configured": configured,
        "public_key": pub_key if configured else None,
    }), 200


@push_bp.route("/subscribe", methods=["POST"])
@patient_required
def subscribe_patient_device(patient: Patient):
    """Save or refresh a PushManager subscription strictly for the authenticated patient."""
    data = request.get_json(silent=True) or {}
    endpoint = (data.get("endpoint") or "").strip()
    keys = data.get("keys") or {}
    p256dh = (keys.get("p256dh") or "").strip()
    auth = (keys.get("auth") or "").strip()

    if not endpoint or not p256dh or not auth:
        return jsonify({"error": "Invalid push subscription payload. Required: endpoint, keys.p256dh, keys.auth."}), 400
    if not (endpoint.startswith("https://") or endpoint.startswith("http://localhost")):
        return jsonify({"error": "Push subscription endpoint must use HTTPS."}), 400

    ua = (request.headers.get("User-Agent") or "")[:250]
    existing = PushSubscription.query.filter_by(endpoint=endpoint).first()

    if existing:
        existing.patient_id = patient.id
        existing.p256dh = p256dh
        existing.auth = auth
        existing.user_agent = ua
        existing.is_active = True
        existing.last_error = None
        sub = existing
        status_code = 200
    else:
        sub = PushSubscription(
            patient_id=patient.id,
            endpoint=endpoint,
            p256dh=p256dh,
            auth=auth,
            user_agent=ua,
            is_active=True,
        )
        db.session.add(sub)
        status_code = 201

    log_audit(
        action="patient_push_subscribed",
        resource_type="push_subscription",
        resource_id=sub.id if existing else None,
        patient_id=patient.id,
        actor_user_id=patient.user_id,
        actor_role="patient",
    )
    db.session.commit()
    active_count = PushSubscription.query.filter_by(patient_id=patient.id, is_active=True).count()
    logger.info("Saved push subscription for patient_id=%s (active devices=%d)", patient.id, active_count)
    return jsonify({
        "subscription": sub.to_dict(),
        "active_devices": active_count,
        "message": "Device registered for medicine reminder push notifications!",
    }), status_code


@push_bp.route("/unsubscribe", methods=["POST"])
@patient_required
def unsubscribe_patient_device(patient: Patient):
    data = request.get_json(silent=True) or {}
    endpoint = (data.get("endpoint") or "").strip()
    if endpoint:
        sub = PushSubscription.query.filter_by(endpoint=endpoint, patient_id=patient.id).first()
        if sub:
            sub.is_active = False
            db.session.commit()
    active_count = PushSubscription.query.filter_by(patient_id=patient.id, is_active=True).count()
    return jsonify({"ok": True, "active_devices": active_count}), 200


@push_bp.route("/subscriptions", methods=["GET"])
@patient_required
def list_patient_subscriptions(patient: Patient):
    subs = PushSubscription.query.filter_by(patient_id=patient.id, is_active=True).all()
    return jsonify({
        "active_devices": len(subs),
        "subscriptions": [s.to_dict() for s in subs],
    }), 200


@push_bp.route("/test", methods=["POST"])
@patient_required
def test_patient_push(patient: Patient):
    res = send_web_push_to_patient(
        patient=patient,
        title="CareBridge AI – Test Reminder",
        body=f"Hello {patient.affectionate_name or patient.full_name}! Web Push notifications are working on this device.",
        url="/patient",
        tag="carebridge-test-push",
    )
    code = 200 if res["sent"] > 0 else 400
    return jsonify(res), code
