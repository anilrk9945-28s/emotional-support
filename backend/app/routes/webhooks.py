"""Telephony IVR & SMS webhooks with HMAC signature verification.

Note: Signed temporary audio tokens allow Twilio <Play> to stream a single private
audio file for up to 5 minutes without exposing private recordings publicly.
"""
import re
from datetime import datetime, timezone
from flask import Blueprint, request, jsonify, Response, send_file, current_app
from app.extensions import db
from app.models import MedicationEvent, TelephonyCallLog, Patient, GeneratedAudio, NotificationLog
from app.providers import get_telephony_provider, get_storage
from app.services.ack_service import process_patient_response
from app.services.security import (
    verify_webhook_signature,
    create_signed_media_token,
    verify_signed_media_token,
)

webhooks_bp = Blueprint("webhooks", __name__, url_prefix="/api/webhooks")


@webhooks_bp.route("/media/<token>", methods=["GET"])
def stream_signed_audio(token: str):
    payload = verify_signed_media_token(token, max_age_seconds=300)
    if not payload or payload.get("t") != "audio":
        return jsonify({"error": "Invalid or expired media token."}), 403
    audio = GeneratedAudio.query.get(payload.get("id"))
    if not audio or not audio.storage_key:
        return jsonify({"error": "Audio not found."}), 404
    path = get_storage().get_absolute_path(audio.storage_key)
    if not path:
        return jsonify({"error": "Audio file missing."}), 404
    return send_file(path, mimetype=audio.mime_type or "audio/mpeg", as_attachment=False)


@webhooks_bp.route("/telephony/ivr/<event_id>", methods=["POST"])
def telephony_ivr_entry(event_id: str):
    if not verify_webhook_signature():
        return jsonify({"error": "Invalid webhook signature."}), 401
    event = MedicationEvent.query.get(event_id)
    if not event:
        return Response('<?xml version="1.0" encoding="UTF-8"?><Response><Hangup/></Response>', mimetype="text/xml")

    patient = event.patient
    msg_text = (
        event.reminder_message.message_text
        if event.reminder_message
        else f"Hello, it is time for your scheduled medicine {event.medication.medicine_name}."
    )
    signed_url = None
    if event.generated_audio and event.generated_audio.status == "ready" and event.generated_audio.storage_key:
        token = create_signed_media_token("audio", event.generated_audio.id)
        signed_url = f"{current_app.config['PUBLIC_BACKEND_URL']}/api/webhooks/media/{token}"

    twiml = get_telephony_provider().build_ivr_twiml(
        event_id=event.id,
        message_text=msg_text,
        language=patient.preferred_language,
        signed_audio_url=signed_url,
    )
    return Response(twiml, mimetype="text/xml")


@webhooks_bp.route("/telephony/dtmf/<event_id>", methods=["POST"])
def telephony_dtmf_callback(event_id: str):
    if not verify_webhook_signature():
        return jsonify({"error": "Invalid webhook signature."}), 401
    event = MedicationEvent.query.get(event_id)
    if not event:
        return jsonify({"error": "Event not found."}), 404

    payload = request.get_json(silent=True) or request.form.to_dict() or {}
    digit = str(payload.get("Digits") or payload.get("dtmf") or "").strip()
    call_sid = payload.get("CallSid") or payload.get("call_sid")

    mapping = {"1": "taken", "2": "not_taken", "3": "remind_later"}
    response_type = mapping.get(digit)

    if call_sid:
        call_log = TelephonyCallLog.query.filter_by(provider_call_sid=call_sid).first()
        if call_log:
            call_log.dtmf_digit = digit
            call_log.status = "completed"
            db.session.commit()

    if not response_type:
        if request.is_json:
            return jsonify({"error": "Invalid DTMF digit. Expected 1, 2, or 3."}), 400
        twiml = get_telephony_provider().build_dtmf_reply_twiml("invalid", event.patient.preferred_language)
        return Response(twiml, mimetype="text/xml")

    result = process_patient_response(
        event=event,
        response_type=response_type,
        channel="ivr_dtmf",
        raw_input=f"DTMF:{digit}",
        defer_minutes=15,
        actor_role="patient",
    )

    if request.is_json:
        return jsonify(result), 200
    twiml = get_telephony_provider().build_dtmf_reply_twiml(response_type, event.patient.preferred_language)
    return Response(twiml, mimetype="text/xml")


@webhooks_bp.route("/telephony/status", methods=["POST"])
def telephony_status_callback():
    if not verify_webhook_signature():
        return jsonify({"error": "Invalid webhook signature."}), 401
    payload = request.get_json(silent=True) or request.form.to_dict() or {}
    call_sid = payload.get("CallSid") or payload.get("call_sid")
    call_status = (payload.get("CallStatus") or payload.get("status") or "").strip().lower()
    duration = payload.get("CallDuration") or payload.get("duration")

    call_log = TelephonyCallLog.query.filter_by(provider_call_sid=call_sid).first() if call_sid else None
    if call_log:
        call_log.status = call_status or call_log.status
        if duration is not None:
            try:
                call_log.duration_seconds = int(duration)
            except ValueError:
                pass
        call_log.raw_callback_summary = {
            "status": call_status,
            "duration": duration,
            "received_at": datetime.now(timezone.utc).isoformat(),
        }
        # Only mark MedicationEvent as delivered when provider confirms call answered/completed
        if call_log.event_id and call_status in ("answered", "in-progress", "completed"):
            ev = MedicationEvent.query.get(call_log.event_id)
            if ev and ev.status == "sent":
                ev.status = "delivered"
                ev.delivered_at = datetime.now(timezone.utc)
        elif call_log.event_id and call_status in ("failed", "busy", "no-answer"):
            ev = MedicationEvent.query.get(call_log.event_id)
            if ev and ev.status == "sent":
                ev.delivery_detail = f"Call ended with provider status: {call_status}"
        db.session.commit()
    return jsonify({"ok": True}), 200


@webhooks_bp.route("/sms/status", methods=["POST"])
def sms_delivery_status():
    if not verify_webhook_signature():
        return jsonify({"error": "Invalid webhook signature."}), 401
    payload = request.get_json(silent=True) or request.form.to_dict() or {}
    msg_sid = payload.get("MessageSid") or payload.get("message_id")
    sms_status = (payload.get("MessageStatus") or payload.get("status") or "").strip().lower()

    if msg_sid:
        log = NotificationLog.query.filter_by(provider_message_id=msg_sid).first()
        if log:
            if sms_status == "delivered":
                log.status = "delivered"
            elif sms_status in ("failed", "undelivered"):
                log.status = "failed"
                log.error_message = payload.get("ErrorMessage") or sms_status
            db.session.commit()
    return jsonify({"ok": True}), 200


@webhooks_bp.route("/sms/inbound", methods=["POST"])
def sms_inbound_reply():
    if not verify_webhook_signature():
        return jsonify({"error": "Invalid webhook signature."}), 401
    payload = request.get_json(silent=True) or request.form.to_dict() or {}
    from_number = (payload.get("From") or payload.get("from") or "").strip()
    body = (payload.get("Body") or payload.get("body") or "").strip().upper()

    digits = re.sub(r"\D", "", from_number)
    patient = None
    for p in Patient.query.filter_by(is_active=True).all():
        pd = re.sub(r"\D", "", p.mobile_number or "")
        if pd == digits or (len(digits) >= 10 and pd.endswith(digits[-10:])):
            patient = p
            break
    if not patient:
        return jsonify({"error": "Unknown sender phone number."}), 404

    event = (
        MedicationEvent.query.filter(
            MedicationEvent.patient_id == patient.id,
            MedicationEvent.status.in_(["sent", "delivered", "scheduled", "deferred"]),
        )
        .order_by(MedicationEvent.scheduled_for_utc.desc())
        .first()
    )
    if not event:
        return jsonify({"error": "No pending medication reminder event found for this patient."}), 404

    if body in ("1", "TAKEN", "YES", "DONE"):
        rtype = "taken"
    elif body in ("2", "NOT TAKEN", "NO", "SKIP"):
        rtype = "not_taken"
    elif body in ("3", "LATER", "REMIND", "SNOOZE"):
        rtype = "remind_later"
    else:
        return jsonify({"error": "Unrecognized SMS reply. Reply 1=Taken, 2=Not taken, 3=Remind later."}), 400

    res = process_patient_response(
        event=event,
        response_type=rtype,
        channel="sms",
        raw_input=f"SMS:{body}",
        actor_role="patient",
    )
    return jsonify(res), 200
