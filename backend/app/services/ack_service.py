"""Unified medication acknowledgment processor for Web, IVR DTMF, SMS, and manual logging."""
from datetime import datetime, timedelta, timezone
from app.extensions import db
from app.models import MedicationEvent, PatientResponse, Patient
from app.services.notification_service import notify_patient_guardians
from app.services.video_service import select_ready_memory_video, prepare_memory_video
from app.services.monitor_service import cancel_monitor
from app.services.audit import log_audit


def process_patient_response(
    *,
    event: MedicationEvent,
    response_type: str,  # taken | not_taken | remind_later
    channel: str,        # smartphone_web | ivr_dtmf | sms | guardian_manual
    raw_input: str | None = None,
    defer_minutes: int = 15,
    notes: str | None = None,
    actor_user_id: str | None = None,
    actor_role: str = "patient",
) -> dict:
    if response_type not in ("taken", "not_taken", "remind_later"):
        raise ValueError("Invalid response_type. Expected: taken, not_taken, or remind_later.")

    # Prevent duplicate final responses (while allowing responses again after 'deferred' / I WILL TAKE!)
    if event.status in ("acknowledged_taken", "reported_not_taken"):
        raise PermissionError(
            f"Duplicate response blocked: this medication reminder was already recorded as '{event.status}'."
        )

    now = datetime.now(timezone.utc)
    patient = Patient.query.get(event.patient_id)
    med_name = event.medication.medicine_name if event.medication else "Scheduled medication"

    resp = PatientResponse(
        event_id=event.id,
        patient_id=event.patient_id,
        response_type=response_type,
        channel=channel,
        raw_input=raw_input,
        defer_minutes=defer_minutes if response_type == "remind_later" else None,
        notes=notes,
    )
    db.session.add(resp)

    event.response_received_at = now
    event.response_channel = channel

    memory_video = None
    if response_type == "taken":
        event.status = "acknowledged_taken"
        cancel_monitor(event.id, new_state="cancelled_responded", note="Patient responded TAKEN before timeout.")
        # Attach a ready memory video if available — never block the patient waiting for rendering
        memory_video = select_ready_memory_video(patient)
        if not memory_video:
            # Queue/prepare a warm storyboard silently so patient has something gentle ready
            memory_video = prepare_memory_video(patient=patient)
        event.memory_video_id = memory_video.id if memory_video else None

        # Notify guardian (email + dashboard + SMS per guardian preferences) of dose confirmation
        notify_patient_guardians(
            patient=patient,
            alert_type="dose_confirmed",
            subject=f"CareBridge AI – Dose Confirmed: {med_name} ({patient.full_name})",
            body=(
                f"{patient.full_name} reported that they have taken their scheduled medication.\n\n"
                f"Patient: {patient.full_name}\n"
                f"Medication: {med_name}\n"
                f"Scheduled: {event.scheduled_local_date} at {event.scheduled_local_time}\n"
                f"Response channel: {channel}\n\n"
                "Note: This is a patient-reported acknowledgment (not medically verified ingestion)."
            ),
            event_id=event.id,
            dedupe_prefix=f"dose_confirmed:{event.id}",
        )

    elif response_type == "not_taken":
        event.status = "reported_not_taken"
        cancel_monitor(event.id, new_state="cancelled_responded", note="Patient responded NOT TAKEN before timeout.")
        if not event.guardian_alerted_not_taken:
            subject = "CareBridge AI – Patient Reported Medicine Not Taken"
            body = (
                f"{patient.full_name} reported that they have NOT taken their scheduled medication.\n\n"
                f"Patient: {patient.full_name}\n"
                f"Medication: {med_name}\n"
                f"Scheduled: {event.scheduled_local_date} at {event.scheduled_local_time}\n"
                f"Response channel: {channel}\n\n"
                "Please gently check in with your family member to see if assistance is needed."
            )
            notify_patient_guardians(
                patient=patient,
                alert_type="reported_not_taken",
                subject=subject,
                body=body,
                event_id=event.id,
                dedupe_prefix=f"not_taken:{event.id}",
            )
            event.guardian_alerted_not_taken = True

    elif response_type == "remind_later":
        mins = max(5, min(int(defer_minutes or 10), 180))
        event.status = "deferred"
        event.deferred_until_utc = now + timedelta(minutes=mins)
        cancel_monitor(
            event.id,
            new_state="paused_deferred",
            note=f"Patient selected I WILL TAKE; paused until rescheduled reminder in {mins} min.",
        )

    log_audit(
        action=f"medication_response_{response_type}",
        resource_type="medication_event",
        resource_id=event.id,
        patient_id=event.patient_id,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        metadata={"channel": channel, "raw_input": raw_input, "status": event.status},
    )

    db.session.commit()
    return {
        "event": event.to_dict(),
        "response": resp.to_dict(),
        "memory_video": memory_video.to_dict() if memory_video else None,
        "disclaimer": "Patient-reported acknowledgment only; not medically verified ingestion.",
    }
