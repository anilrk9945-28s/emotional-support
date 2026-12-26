"""Database-backed automatic medication response monitoring (restart-safe).

Timeline per reminder cycle (all deadlines stored in DB, zero in-memory timers!):
1. T = 0 min  : Reminder triggered -> create/restart monitor (`state='awaiting_initial'`,
                `initial_deadline_utc = T + 15 min`).
2. T = 15 min : No response -> send another interactive Web Push notification,
                transition to `state='awaiting_followup'`, `followup_deadline_utc = now + 10 min`.
3. T = 25 min : Still no response -> mark `MedicationEvent.status = 'unconfirmed'`,
                `state='expired_unconfirmed'`, send ONE deduplicated email alert to the guardian.
- If patient responds (`taken` / `not_taken`) before timeout:
  cancel pending monitor (`state='cancelled_responded'`).
- If patient selects `I WILL TAKE` (`remind_later`):
  pause current monitor (`state='paused_deferred'`); when rescheduled reminder triggers 10 min
  later, `start_or_restart_monitor(...)` increments `cycle_number` and restarts a fresh 15m->10m cycle.
- Never marks an unresponsive patient as `not_taken`.
"""
import logging
from datetime import datetime, timedelta, timezone
from app.extensions import db
from app.models import MedicationEvent, MedicationResponseMonitor, Patient
from app.services.push_service import send_web_push_to_patient
from app.services.notification_service import notify_patient_guardians, send_patient_reminder_sms

logger = logging.getLogger("carebridge.monitor")

INITIAL_WAIT_MINUTES = 15
FOLLOWUP_WAIT_MINUTES = 10


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def start_or_restart_monitor(
    *,
    event: MedicationEvent,
    patient: Patient,
    triggered_at: datetime | None = None,
    initial_wait_minutes: int = INITIAL_WAIT_MINUTES,
) -> MedicationResponseMonitor:
    """Create a pending response monitor record or restart it for a rescheduled reminder."""
    now = _ensure_utc(triggered_at) or datetime.now(timezone.utc)
    monitor = MedicationResponseMonitor.query.filter_by(event_id=event.id).first()

    if monitor:
        monitor.cycle_number = (monitor.cycle_number or 1) + 1
        monitor.state = "awaiting_initial"
        monitor.reminder_triggered_at = now
        monitor.initial_deadline_utc = now + timedelta(minutes=initial_wait_minutes)
        monitor.followup_sent_at = None
        monitor.followup_deadline_utc = None
        monitor.resolved_at = None
        monitor.guardian_notified_unconfirmed = False
        monitor.last_note = f"Cycle {monitor.cycle_number} started (waiting {initial_wait_minutes} min)."
    else:
        monitor = MedicationResponseMonitor(
            event_id=event.id,
            patient_id=patient.id,
            state="awaiting_initial",
            cycle_number=1,
            reminder_triggered_at=now,
            initial_deadline_utc=now + timedelta(minutes=initial_wait_minutes),
            guardian_notified_unconfirmed=False,
            last_note=f"Cycle 1 started (waiting {initial_wait_minutes} min).",
        )
        db.session.add(monitor)

    db.session.flush()
    logger.info(
        "Response monitor active: event=%s patient=%s cycle=%d deadline=%s",
        event.id,
        patient.id,
        monitor.cycle_number,
        monitor.initial_deadline_utc.isoformat(),
    )
    return monitor


def cancel_monitor(event_id: str, new_state: str = "cancelled_responded", note: str | None = None) -> bool:
    """Cancel or pause pending timeout monitoring when the patient responds."""
    monitor = MedicationResponseMonitor.query.filter_by(event_id=event_id).first()
    if not monitor or monitor.state in ("cancelled_responded", "expired_unconfirmed"):
        return False
    monitor.state = new_state
    monitor.resolved_at = datetime.now(timezone.utc)
    monitor.last_note = note or f"Stopped due to state '{new_state}'."
    db.session.flush()
    logger.info("Response monitor %s for event=%s", new_state, event_id)
    return True


def process_response_monitors(now: datetime | None = None) -> dict:
    """Restart-safe tick: process all overdue 15-min follow-up pushes and 10-min UNCONFIRMED escalations."""
    now = _ensure_utc(now) or datetime.now(timezone.utc)
    stats = {"followup_pushes": 0, "marked_unconfirmed": 0, "cancelled_already_answered": 0}

    active_monitors = MedicationResponseMonitor.query.filter(
        MedicationResponseMonitor.state.in_(["awaiting_initial", "awaiting_followup"])
    ).all()

    for monitor in active_monitors:
        event = db.session.get(MedicationEvent, monitor.event_id)
        if not event:
            monitor.state = "cancelled_responded"
            monitor.resolved_at = now
            db.session.commit()
            continue

        # Safety net: if patient already answered through any channel, cancel immediately!
        if event.status in ("acknowledged_taken", "reported_not_taken", "deferred"):
            monitor.state = "paused_deferred" if event.status == "deferred" else "cancelled_responded"
            monitor.resolved_at = now
            monitor.last_note = f"Cancelled automatically because event status is '{event.status}'."
            db.session.commit()
            stats["cancelled_already_answered"] += 1
            continue

        patient = db.session.get(Patient, monitor.patient_id)
        if not patient:
            continue

        if monitor.state == "awaiting_initial":
            deadline = _ensure_utc(monitor.initial_deadline_utc)
            if deadline and now >= deadline:
                # 15 minutes elapsed with no response -> send follow-up Web Push + SMS (if enabled)
                push_res = send_web_push_to_patient(
                    patient=patient,
                    title="CareBridge AI - Medicine Reminder",
                    body="It is time to take your scheduled medicine.",
                    url="/patient",
                    tag=f"med-followup-{event.id}-{monitor.cycle_number}",
                    event_id=event.id,
                )
                sms_note = ""
                pref = (patient.reminder_delivery_preference or "ivr_and_sms").lower()
                want_sms = "sms" in pref or "both" in pref or patient.device_type == "keypad"
                if want_sms:
                    med_name = event.medication.medicine_name if event.medication else "Scheduled medicine"
                    patient_label = patient.affectionate_name or patient.full_name
                    followup_sms_text = (
                        f"CareBridge AI Reminder: {patient_label}, gentle follow-up for your "
                        f"{med_name} scheduled at {event.scheduled_local_time}. Please confirm once taken."
                    )
                    sms_log, _ = send_patient_reminder_sms(
                        patient=patient,
                        body=followup_sms_text,
                        subject=f"CareBridge AI – Follow-up SMS: {med_name}",
                        event_id=event.id,
                        dedupe_key=f"patient_followup_sms:{event.id}:{monitor.cycle_number}",
                        alert_type="patient_followup_sms",
                        dlt_variables=[patient_label, med_name, event.scheduled_local_time or ""],
                    )
                    sms_note = f" Follow-up SMS: {sms_log.status}."
                event.followup_sent_at = now
                event.retry_count = (event.retry_count or 0) + 1
                monitor.state = "awaiting_followup"
                monitor.followup_sent_at = now
                monitor.followup_deadline_utc = now + timedelta(minutes=FOLLOWUP_WAIT_MINUTES)
                monitor.last_note = (
                    f"15-min timeout reached; follow-up push sent ({push_res['sent']}/{push_res['total_devices']} device(s))."
                    f"{sms_note} Waiting {FOLLOWUP_WAIT_MINUTES} min more before marking UNCONFIRMED."
                )
                db.session.commit()
                stats["followup_pushes"] += 1
                logger.info(
                    "Sent 15-min follow-up push for event=%s cycle=%d; next deadline=%s",
                    event.id,
                    monitor.cycle_number,
                    monitor.followup_deadline_utc.isoformat(),
                )
                continue

        elif monitor.state == "awaiting_followup":
            f_deadline = _ensure_utc(monitor.followup_deadline_utc)
            if f_deadline and now >= f_deadline:
                # Another 10 minutes elapsed with no response -> mark UNCONFIRMED (NEVER NOT_TAKEN!)
                event.status = "unconfirmed"
                event.guardian_alerted_no_response = True
                monitor.state = "expired_unconfirmed"
                monitor.resolved_at = now

                if not monitor.guardian_notified_unconfirmed:
                    med_name = event.medication.medicine_name if event.medication else "Scheduled medication"
                    subject = f"CareBridge AI – Unconfirmed Medication Alert: {patient.full_name}"
                    body = (
                        f"Your parent has not responded after two reminders (initial + 15-min follow-up + 10-min wait).\n\n"
                        f"Patient: {patient.full_name}\n"
                        f"Medication: {med_name}\n"
                        f"Scheduled: {event.scheduled_local_date} at {event.scheduled_local_time}\n"
                        "Status: UNCONFIRMED\n\n"
                        "Important: UNCONFIRMED does NOT mean the medicine was skipped or not taken.\n"
                        "Please gently call or check in with your family member to confirm their wellbeing."
                    )
                    notify_patient_guardians(
                        patient=patient,
                        alert_type="unconfirmed",
                        subject=subject,
                        body=body,
                        event_id=event.id,
                        dedupe_prefix=f"unconfirmed:{event.id}",  # Prevents duplicate guardian emails forever!
                    )
                    monitor.guardian_notified_unconfirmed = True
                    monitor.last_note = "Marked UNCONFIRMED after 15m + 10m timeout; guardian alerted."

                db.session.commit()
                stats["marked_unconfirmed"] += 1
                logger.warning(
                    "Marked event=%s patient=%s as UNCONFIRMED and notified guardian (deduplicated).",
                    event.id,
                    patient.id,
                )

    return stats
