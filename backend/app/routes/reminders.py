from flask import Blueprint, request, jsonify, send_file
from flask_jwt_extended import jwt_required, verify_jwt_in_request
from app.models import MedicationEvent, GeneratedAudio, Patient
from app.providers import get_storage
from app.i18n.reminder_generator import build_reminder_content
from app.services.security import (
    authorized_for_patient,
    guardian_required,
    get_guardian_patient_ids,
    get_current_user,
    guardian_owns_patient,
    verify_push_action_token,
)
from app.services.ack_service import process_patient_response
from app.services.scheduler_service import (
    dispatch_event,
    generate_upcoming_events,
    process_due_and_escalations,
)

reminders_bp = Blueprint("reminders", __name__, url_prefix="/api/reminders")


@reminders_bp.route("/events", methods=["GET"])
@jwt_required()
def list_events():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401

    patient_id = request.args.get("patient_id")
    status_filter = request.args.get("status")
    date_filter = request.args.get("date")
    limit = min(int(request.args.get("limit", 100)), 300)

    q = MedicationEvent.query
    if user.role == "guardian" and user.guardian_profile:
        pids = get_guardian_patient_ids(user.guardian_profile)
        if patient_id:
            if patient_id not in pids:
                return jsonify({"error": "Unauthorized for this patient."}), 403
            q = q.filter_by(patient_id=patient_id)
        else:
            q = q.filter(MedicationEvent.patient_id.in_(pids)) if pids else q.filter(False)
    elif user.role == "patient" and user.patient_profile:
        q = q.filter_by(patient_id=user.patient_profile.id)
    else:
        return jsonify({"error": "Unauthorized"}), 403

    if status_filter:
        q = q.filter_by(status=status_filter)
    if date_filter:
        q = q.filter_by(scheduled_local_date=date_filter)

    events = q.order_by(MedicationEvent.scheduled_for_utc.desc()).limit(limit).all()
    return jsonify({"events": [e.to_dict() for e in events]}), 200


@reminders_bp.route("/events/<event_id>/respond", methods=["POST"])
@jwt_required()
def respond_to_event(event_id: str):
    event = MedicationEvent.query.get(event_id)
    if not event:
        return jsonify({"error": "Reminder event not found."}), 404
    ok, _, user = authorized_for_patient(event.patient_id)
    if not ok:
        return jsonify({"error": "Unauthorized for this reminder event."}), 403

    data = request.get_json(silent=True) or {}
    response_type = (data.get("response_type") or "").strip().lower()
    if response_type not in ("taken", "not_taken", "remind_later"):
        return jsonify({"error": "response_type must be taken, not_taken, or remind_later."}), 400

    channel = "guardian_manual" if user.role == "guardian" else "smartphone_web"
    try:
        result = process_patient_response(
            event=event,
            response_type=response_type,
            channel=channel,
            raw_input=data.get("raw_input") or response_type,
            defer_minutes=int(data.get("defer_minutes") or 10),
            notes=data.get("notes"),
            actor_user_id=user.id,
            actor_role=user.role,
        )
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 409
    return jsonify(result), 200


@reminders_bp.route("/events/<event_id>/push-action", methods=["POST"])
def respond_via_push_action(event_id: str):
    """Authenticated endpoint for interactive Service Worker notification buttons.

    Accepts either:
    - A valid HMAC-signed `action_token` bound to `(event_id, patient_id)`, OR
    - A valid Bearer JWT authorized for that patient.

    Prevents duplicate final responses and validates strict patient ownership.
    """
    event = MedicationEvent.query.get(event_id)
    if not event:
        return jsonify({"error": "Medication reminder event not found."}), 404

    data = request.get_json(silent=True) or {}
    raw_action = (data.get("action") or data.get("response_type") or "").strip().lower()
    action_map = {
        "taken": "taken",
        "i_will_take": "remind_later",
        "remind_later": "remind_later",
        "not_taken": "not_taken",
    }
    response_type = action_map.get(raw_action)
    if not response_type:
        return jsonify({"error": "Invalid action. Expected: taken, i_will_take, or not_taken."}), 400

    # Authenticate request (signed push token OR JWT)
    actor_user_id = None
    actor_role = "patient"
    token = (data.get("action_token") or "").strip()
    if token:
        payload = verify_push_action_token(token, max_age_seconds=86400)
        if not payload:
            return jsonify({"error": "Invalid or expired notification action token."}), 401
        if payload["event_id"] != event.id or payload["patient_id"] != event.patient_id:
            return jsonify({"error": "Action token does not match this patient medication record."}), 403
        if event.patient and event.patient.user_id:
            actor_user_id = event.patient.user_id
    else:
        try:
            verify_jwt_in_request()
        except Exception:
            return jsonify({"error": "Authentication required."}), 401
        ok, _, user = authorized_for_patient(event.patient_id)
        if not ok or not user:
            return jsonify({"error": "Unauthorized for this medication record."}), 403
        actor_user_id = user.id
        actor_role = user.role

    try:
        result = process_patient_response(
            event=event,
            response_type=response_type,
            channel="web_push_action",
            raw_input=f"PUSH:{raw_action.upper()}",
            defer_minutes=10,  # I WILL TAKE always re-schedules after 10 minutes
            actor_user_id=actor_user_id,
            actor_role=actor_role,
        )
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 409

    messages = {
        "taken": "Thank you! Medicine marked as TAKEN and your guardian has been notified.",
        "remind_later": "Okay! We will remind you again in 10 minutes.",
        "not_taken": "Recorded as NOT TAKEN. Your guardian has been notified immediately.",
    }
    result["confirmation_message"] = messages[response_type]
    return jsonify(result), 200


@reminders_bp.route("/events/<event_id>/dispatch", methods=["POST"])
@guardian_required
def manual_dispatch(guardian, event_id: str):
    event = MedicationEvent.query.get(event_id)
    if not event or not guardian_owns_patient(guardian, event.patient_id):
        return jsonify({"error": "Event not found or unauthorized."}), 404
    dispatch_event(event, is_followup=False)
    return jsonify({"event": event.to_dict()}), 200


@reminders_bp.route("/generate-now", methods=["POST"])
@guardian_required
def trigger_scheduler_tick(guardian):
    """Idempotent manual scheduler run for testing/ops inside guardian workspace."""
    stats = process_due_and_escalations()
    return jsonify({"stats": stats}), 200


@reminders_bp.route("/internal/scheduler-tick", methods=["GET", "POST"])
def cron_scheduler_tick():
    """Secret-protected endpoint for Vercel Cron or external 1-minute cron workers.

    On Vercel serverless, in-memory APScheduler does not run continuously. Trigger this
    endpoint every 1 minute with header: `Authorization: Bearer <CRON_SECRET>`.
    """
    import hmac
    from flask import current_app

    secret = (current_app.config.get("CRON_SECRET") or "").strip()
    if not secret:
        return jsonify({"error": "CRON_SECRET is not configured on the server."}), 503

    auth_header = (request.headers.get("Authorization") or "").strip()
    expected = f"Bearer {secret}"
    if not hmac.compare_digest(auth_header, expected):
        return jsonify({"error": "Unauthorized cron trigger."}), 401

    stats = process_due_and_escalations()
    return jsonify({"ok": True, "stats": stats}), 200


@reminders_bp.route("/monitors", methods=["GET"])
@jwt_required()
def list_response_monitors():
    """Inspect active/completed DB-backed medication response monitors."""
    from app.models import MedicationResponseMonitor

    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401

    q = MedicationResponseMonitor.query
    if user.role == "guardian" and user.guardian_profile:
        pids = get_guardian_patient_ids(user.guardian_profile)
        q = q.filter(MedicationResponseMonitor.patient_id.in_(pids)) if pids else q.filter(False)
    elif user.role == "patient" and user.patient_profile:
        q = q.filter_by(patient_id=user.patient_profile.id)
    else:
        return jsonify({"error": "Unauthorized"}), 403

    monitors = q.order_by(MedicationResponseMonitor.updated_at.desc()).limit(100).all()
    return jsonify({"monitors": [m.to_dict() for m in monitors]}), 200


@reminders_bp.route("/preview-message", methods=["POST"])
@jwt_required()
def preview_message():
    data = request.get_json(silent=True) or {}
    content = build_reminder_content(
        patient_name=data.get("patient_name") or "",
        medicine_name=data.get("medicine_name") or "Morning Medicine",
        slot_label=data.get("slot_label") or "morning",
        language=data.get("language") or "en",
        emotional_tone=data.get("emotional_tone") or "loving",
        template_index=int(data.get("template_index") or 0),
        custom_note=data.get("custom_note"),
    )
    return jsonify({"preview": content}), 200


@reminders_bp.route("/audio/<audio_id>/stream", methods=["GET"])
@jwt_required()
def stream_generated_audio(audio_id: str):
    audio = GeneratedAudio.query.get(audio_id)
    if not audio or not audio.storage_key:
        return jsonify({"error": "Audio file not found."}), 404
    ok, _, _ = authorized_for_patient(audio.patient_id)
    if not ok:
        return jsonify({"error": "Unauthorized to access this audio file."}), 403
    path = get_storage().get_absolute_path(audio.storage_key)
    if not path:
        return jsonify({"error": "Audio file missing from private storage."}), 404
    return send_file(path, mimetype=audio.mime_type or "audio/mpeg", as_attachment=False)
