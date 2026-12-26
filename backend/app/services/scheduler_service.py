"""Idempotent reminder scheduling, dispatch, follow-up, and no-response escalation engine.

In production with multiple server instances, run this ONLY inside the dedicated `worker.py`
process (with ENABLE_IN_PROCESS_SCHEDULER=false on web dynos) to prevent duplicate dispatch.
"""
import logging
from datetime import datetime, timedelta, timezone, date
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from app.models import (
    Medication,
    MedicationSchedule,
    MedicationEvent,
    Patient,
    VoiceModel,
    VoiceSample,
    VoiceConsent,
    GeneratedAudio,
    TelephonyCallLog,
)
from app.i18n.reminder_generator import generate_and_store_reminder_message
from app.providers import (
    get_sms_provider,
    get_telephony_provider,
    get_voice_provider,
    get_storage,
)
from app.services.notification_service import (
    notify_patient_guardians,
    send_patient_reminder_email,
    send_patient_reminder_sms,
)
from app.services.push_service import send_web_push_to_patient
from app.services.monitor_service import start_or_restart_monitor, process_response_monitors
from app.services.security import normalize_e164_phone

logger = logging.getLogger("carebridge.scheduler")


def _safe_tz(tz_name: str) -> ZoneInfo:
    try:
        return ZoneInfo(tz_name or "Asia/Kolkata")
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        return ZoneInfo("Asia/Kolkata")


def _is_schedule_active_on_date(med: Medication, sched: MedicationSchedule, local_date: date) -> bool:
    if med.status != "active" or not sched.is_active:
        return False
    if local_date < med.start_date:
        return False
    if med.end_date and local_date > med.end_date:
        return False
    if med.frequency == "alternate_days":
        delta = (local_date - med.start_date).days
        if delta % 2 != 0:
            return False
    elif med.frequency == "weekdays":
        if local_date.weekday() >= 5:
            return False
    allowed_days = sched.days_of_week if isinstance(sched.days_of_week, list) else list(range(7))
    if local_date.weekday() not in allowed_days:
        return False
    return True


def generate_upcoming_events(horizon_hours: int = 24) -> int:
    """Create upcoming MedicationEvent rows idempotently using patient timezones."""
    now_utc = datetime.now(timezone.utc)
    created = 0

    schedules = (
        MedicationSchedule.query.join(Medication)
        .join(Patient)
        .filter(
            MedicationSchedule.is_active.is_(True),
            Medication.status == "active",
            Patient.is_active.is_(True),
        )
        .all()
    )

    for sched in schedules:
        med = sched.medication
        patient = med.patient
        tz = _safe_tz(patient.timezone)
        local_now = now_utc.astimezone(tz)
        horizon_end_local = (now_utc + timedelta(hours=horizon_hours)).astimezone(tz)

        try:
            hh, mm = [int(p) for p in sched.reminder_time.split(":")]
        except (ValueError, AttributeError):
            continue

        day_cursor = local_now.date()
        end_date = horizon_end_local.date()
        while day_cursor <= end_date:
            if _is_schedule_active_on_date(med, sched, day_cursor):
                local_dt = datetime(day_cursor.year, day_cursor.month, day_cursor.day, hh, mm, tzinfo=tz)
                sched_utc = local_dt.astimezone(timezone.utc)

                # Create events within [now - 5m, now + horizon]
                if (now_utc - timedelta(minutes=5)) <= sched_utc <= (now_utc + timedelta(hours=horizon_hours)):
                    exists = MedicationEvent.query.filter_by(
                        schedule_id=sched.id, scheduled_for_utc=sched_utc
                    ).first()
                    if not exists:
                        ev = MedicationEvent(
                            patient_id=patient.id,
                            medication_id=med.id,
                            schedule_id=sched.id,
                            slot_label=sched.slot_label,
                            scheduled_for_utc=sched_utc,
                            scheduled_local_date=day_cursor.isoformat(),
                            scheduled_local_time=sched.reminder_time,
                            status="scheduled",
                        )
                        try:
                            with db.session.begin_nested():
                                db.session.add(ev)
                                db.session.flush()
                            created += 1
                        except IntegrityError:
                            pass  # Unique constraint protected against duplicate event
            day_cursor += timedelta(days=1)

    db.session.commit()
    return created


def _ensure_message_and_audio(event: MedicationEvent):
    patient = event.patient
    med = event.medication
    if not event.reminder_message:
        msg = generate_and_store_reminder_message(
            patient=patient,
            medication=med,
            slot_label=event.slot_label,
        )
        event.reminder_message_id = msg.id
        event.reminder_message = msg

    # Always link patient's active consented real family voice sample (works without paid cloning API!)
    if not event.voice_sample_id:
        default_sample = (
            VoiceSample.query.join(VoiceConsent, VoiceSample.consent_id == VoiceConsent.id)
            .filter(
                VoiceSample.patient_id == patient.id,
                VoiceSample.is_default_note.is_(True),
                VoiceConsent.status == "active",
            )
            .first()
        )
        if not default_sample:
            default_sample = (
                VoiceSample.query.join(VoiceConsent, VoiceSample.consent_id == VoiceConsent.id)
                .filter(
                    VoiceSample.patient_id == patient.id,
                    VoiceConsent.status == "active",
                )
                .order_by(VoiceSample.created_at.desc())
                .first()
            )
        if default_sample:
            event.voice_sample_id = default_sample.id

    # Attempt AI family-voice audio synthesis ONLY if an active consented voice model exists
    if not event.generated_audio_id:
        vm = (
            VoiceModel.query.filter_by(patient_id=patient.id, is_default=True, status="ready")
            .first()
        )
        if vm and vm.consent and vm.consent.status == "active" and vm.provider_voice_id:
            res = get_voice_provider().synthesize_speech(
                event.reminder_message.message_text, vm.provider_voice_id, patient.preferred_language
            )
            if res.ok and res.raw_bytes:
                key = get_storage().save_bytes(
                    "audio", patient.id, f"reminder_{event.id}.mp3", res.raw_bytes
                )
                audio = GeneratedAudio(
                    patient_id=patient.id,
                    voice_model_id=vm.id,
                    reminder_message_id=event.reminder_message_id,
                    language=patient.preferred_language,
                    provider=res.provider,
                    storage_key=key,
                    mime_type=res.mime_type or "audio/mpeg",
                    file_size_bytes=len(res.raw_bytes),
                    status="ready",
                    status_message="AI-generated reminder audio ready.",
                    is_ai_generated=True,
                )
                db.session.add(audio)
                db.session.flush()
                event.generated_audio_id = audio.id


def dispatch_event(event: MedicationEvent, is_followup: bool = False) -> MedicationEvent:
    """Send reminder via patient's own channels (IVR, SMS, patient email, voice note).

    Guardian email is NEVER used as a fallback for patient medication reminders.
    """
    patient = db.session.get(Patient, event.patient_id)
    if not patient:
        logger.error("Cannot dispatch event %s: patient_id=%s not found.", event.id, event.patient_id)
        return event
    now = datetime.now(timezone.utc)
    _ensure_message_and_audio(event)

    pref = (patient.reminder_delivery_preference or "ivr_and_sms").lower()
    want_ivr = ("ivr" in pref or "call" in pref or patient.device_type == "keypad") and "sms_only" not in pref
    want_sms = "sms" in pref or "both" in pref or patient.device_type == "keypad"

    notes = []
    any_accepted = False
    any_failed = False

    normalized_mobile = normalize_e164_phone(patient.mobile_number)

    if want_ivr:
        tp = get_telephony_provider()
        if not tp.enabled:
            notes.append("IVR disabled (TELEPHONY_ENABLED=false)")
        else:
            call_res = tp.place_outbound_call(normalized_mobile, event.id)
            call_log = TelephonyCallLog(
                patient_id=patient.id,
                event_id=event.id,
                direction="outbound",
                to_number=normalized_mobile,
                provider=call_res.provider,
                provider_call_sid=call_res.external_id,
                status=call_res.status,
                error_message=None if call_res.ok else call_res.message,
            )
            db.session.add(call_log)
            if call_res.ok:
                any_accepted = True
                notes.append(f"IVR call {call_res.status} ({call_res.provider})")
            else:
                notes.append(f"IVR: {call_res.message}")
                if call_res.status == "failed":
                    any_failed = True
                    notify_patient_guardians(
                        patient=patient,
                        alert_type="call_failure",
                        subject="CareBridge AI – Medication Call Delivery Failed",
                        body=(
                            f"Could not place automated reminder call to {patient.full_name} "
                            f"({normalized_mobile}) for {event.medication.medicine_name}.\n"
                            f"Reason: {call_res.message}"
                        ),
                        event_id=event.id,
                        dedupe_prefix=f"call_fail:{event.id}:{event.retry_count}",
                    )

    if want_sms:
        sms_text = event.reminder_message.sms_text if event.reminder_message else "CareBridge AI: Time for your scheduled medicine."
        med_label = event.medication.medicine_name if event.medication else "Scheduled Medicine"
        patient_label = patient.affectionate_name or patient.full_name
        sms_log, sms_ok = send_patient_reminder_sms(
            patient=patient,
            body=sms_text,
            subject=f"CareBridge AI – SMS Reminder: {med_label}",
            event_id=event.id,
            dedupe_key=f"patient_reminder_sms:{event.id}:{'f' if is_followup else 'i'}:{event.retry_count}",
            dlt_variables=[patient_label, med_label, event.scheduled_local_time or ""],
        )
        if sms_ok:
            any_accepted = True
            req_note = f", request_id: {sms_log.provider_message_id}" if sms_log.provider_message_id else ""
            notes.append(f"SMS {sms_log.status} ({sms_log.provider}{req_note})")
        else:
            notes.append(f"SMS: {sms_log.error_message or sms_log.status}")
            if sms_log.status == "failed":
                any_failed = True

    # Send medication reminder email directly to the PATIENT'S registered email (never guardian email!)
    phase_label = "Follow-up Reminder" if is_followup else "Medicine Time Reminder"
    med_name = event.medication.medicine_name if event.medication else "Scheduled Medicine"
    reminder_subject = f"CareBridge AI – {phase_label}: {med_name}"
    reminder_body = (
        f"Hello {patient.affectionate_name or patient.full_name},\n\n"
        f"{event.reminder_message.message_text if event.reminder_message else f'It is time for your scheduled medicine ({med_name}).'}\n\n"
        f"Medication: {med_name}\n"
        f"Scheduled: {event.scheduled_local_date} at {event.scheduled_local_time}\n"
        f"Instructions: {event.medication.instructions if (event.medication and event.medication.instructions) else 'Follow your doctor instructions.'}\n\n"
        "Please take care and stay healthy!\n— CareBridge AI"
    )
    email_log, email_ok = send_patient_reminder_email(
        patient=patient,
        subject=reminder_subject,
        body=reminder_body,
        event_id=event.id,
        dedupe_key=f"patient_reminder_email:{event.id}:{'f' if is_followup else 'i'}:{event.retry_count}",
    )
    if email_ok:
        any_accepted = True
        notes.append(f"Patient email {email_log.status} ({email_log.recipient})")
    else:
        notes.append(f"Patient email: {email_log.error_message or email_log.status}")

    # Send interactive persistent Web Push notification to all active devices for THIS PATIENT
    push_res = send_web_push_to_patient(
        patient=patient,
        title="CareBridge AI - Medicine Reminder",
        body="It is time to take your scheduled medicine.",
        url="/patient",
        tag=f"med-{event.id}",
        event_id=event.id,
    )
    if push_res["sent"] > 0:
        any_accepted = True
        notes.append(f"Web Push sent to {push_res['sent']}/{push_res['total_devices']} device(s)")
    elif push_res["total_devices"] > 0 and (push_res["failed"] > 0 or push_res["expired"] > 0):
        notes.append(f"Web Push: {push_res['expired']} expired, {push_res['failed']} failed")
    elif not push_res["configured"]:
        notes.append("Web Push: VAPID keys not configured")

    if is_followup:
        event.followup_sent_at = now
        event.retry_count = (event.retry_count or 0) + 1
    else:
        event.notification_sent_at = now

    if any_accepted:
        event.status = "sent"  # Upgraded to 'delivered' only by provider webhook
    elif any_failed:
        event.status = "failed_delivery"
    else:
        # Provider unconfigured (honest dev mode): smartphone portal still shows it!
        if patient.device_type == "smartphone":
            event.status = "sent"
            notes.append("Available in patient smartphone portal (external SMS/IVR not configured).")
        else:
            event.status = "failed_delivery"

    event.delivery_detail = " | ".join(notes)

    # Record a DASHBOARD-ONLY log for guardians so they see dispatch status WITHOUT receiving
    # the patient's medication reminder by email or SMS (missed/not-taken/confirmation alerts still email guardians!).
    voice_note_line = (
        "Attached family voice note: YES (ready in Patient Portal)"
        if event.voice_sample_id
        else "Attached family voice note: None (record/set default in My Family Voice)"
    )
    delivery_summary = (
        f"Delivery status: {event.status.upper()}\n"
        f"{voice_note_line}\n"
        f"Channel details: {event.delivery_detail}"
    )
    notify_patient_guardians(
        patient=patient,
        alert_type="reminder_dispatched",
        subject=f"CareBridge AI – {phase_label}: {med_name} ({patient.full_name})",
        body=(
            f"Scheduled reminder processed for {patient.full_name} ({normalized_mobile}).\n"
            f"Patient email: {patient.email or 'MISSING — reminder email NOT sent'}\n"
            f"Medication: {med_name} ({event.scheduled_local_date} at {event.scheduled_local_time})\n\n"
            f"{delivery_summary}"
        ),
        event_id=event.id,
        dedupe_prefix=f"dispatched:{event.id}:{'f' if is_followup else 'i'}:{event.retry_count}",
        channels_override=["dashboard"],
    )

    # Start/restart DB-backed pending response monitor (15 min -> follow-up push -> 10 min -> UNCONFIRMED)
    # Survives server restarts and restarts cleanly whenever a deferred (I WILL TAKE) reminder re-fires!
    start_or_restart_monitor(event=event, patient=patient, triggered_at=now)

    db.session.commit()
    return event


def process_due_and_escalations() -> dict:
    """Single idempotent, restart-safe tick executed by APScheduler or dedicated worker."""
    now = datetime.now(timezone.utc)
    stats = {
        "generated": 0,
        "dispatched": 0,
        "followups": 0,
        "escalated": 0,
        "marked_unconfirmed": 0,
    }

    stats["generated"] = generate_upcoming_events(horizon_hours=24)

    # 1. Dispatch due scheduled or deferred (I WILL TAKE) events
    due_events = MedicationEvent.query.filter(
        db.or_(
            db.and_(
                MedicationEvent.status == "scheduled",
                MedicationEvent.scheduled_for_utc <= now,
                MedicationEvent.scheduled_for_utc >= now - timedelta(hours=2),
            ),
            db.and_(
                MedicationEvent.status == "deferred",
                MedicationEvent.deferred_until_utc <= now,
            ),
        )
    ).all()
    for ev in due_events:
        is_re = ev.status == "deferred"
        dispatch_event(ev, is_followup=is_re)
        stats["dispatched"] += 1

    # 2. Process DB-backed pending response monitors (15m follow-up push -> 10m UNCONFIRMED + guardian email)
    mon_stats = process_response_monitors(now=now)
    stats["followups"] += mon_stats["followup_pushes"]
    stats["marked_unconfirmed"] += mon_stats["marked_unconfirmed"]
    stats["escalated"] += mon_stats["marked_unconfirmed"]

    # 3. Legacy fallback ONLY for events that do not have a MedicationResponseMonitor record
    from app.models import MedicationResponseMonitor

    monitored_event_ids = {
        row[0] for row in db.session.query(MedicationResponseMonitor.event_id).all()
    }
    pending_events = MedicationEvent.query.filter(
        MedicationEvent.status.in_(["sent", "delivered"]),
        MedicationEvent.notification_sent_at.isnot(None),
    ).all()

    for ev in pending_events:
        if ev.id in monitored_event_ids:
            continue
        patient = ev.patient
        if not patient:
            continue
        wait1 = timedelta(minutes=patient.response_wait_minutes or 15)
        wait2 = timedelta(minutes=patient.followup_wait_minutes or 15)

        sent_at = ev.notification_sent_at
        if sent_at.tzinfo is None:
            sent_at = sent_at.replace(tzinfo=timezone.utc)

        if patient.send_followup_reminder and not ev.followup_sent_at and now >= sent_at + wait1:
            dispatch_event(ev, is_followup=True)
            stats["followups"] += 1
            continue

        baseline = ev.followup_sent_at or sent_at
        if baseline.tzinfo is None:
            baseline = baseline.replace(tzinfo=timezone.utc)

        escalation_threshold = baseline + (wait2 if ev.followup_sent_at else wait1)
        if now >= escalation_threshold and not ev.guardian_alerted_no_response:
            ev.status = "no_response"
            ev.guardian_alerted_no_response = True
            med_name = ev.medication.medicine_name if ev.medication else "Scheduled medication"
            subject = "CareBridge AI – Medication Reminder Alert"
            body = (
                "Your parent has not responded to the scheduled medication reminder.\n\n"
                f"Patient: {patient.full_name}\n"
                f"Scheduled reminder: {ev.slot_label.title()} medication ({med_name})\n"
                f"Scheduled time: {ev.scheduled_local_date} at {ev.scheduled_local_time}\n"
                "Status: No response received.\n\n"
                "Note: No response does NOT prove the medicine was skipped.\n"
                "Please contact your parent to check whether assistance is required."
            )
            notify_patient_guardians(
                patient=patient,
                alert_type="no_response",
                subject=subject,
                body=body,
                event_id=ev.id,
                dedupe_prefix=f"no_response:{ev.id}",
            )
            # Check for repeated no-response in last 24h
            recent_misses = MedicationEvent.query.filter(
                MedicationEvent.patient_id == patient.id,
                MedicationEvent.status == "no_response",
                MedicationEvent.scheduled_for_utc >= now - timedelta(hours=24),
            ).count()
            if recent_misses >= 2:
                notify_patient_guardians(
                    patient=patient,
                    alert_type="repeated_no_response",
                    subject="CareBridge AI – Repeated No-Response Alert",
                    body=(
                        f"{patient.full_name} has {recent_misses} medication reminders with no response "
                        "in the last 24 hours. Please reach out directly to confirm their wellbeing."
                    ),
                    event_id=ev.id,
                    dedupe_prefix=f"repeated_no_resp:{patient.id}:{now.strftime('%Y-%m-%d')}",
                )
            db.session.commit()
            stats["escalated"] += 1

    return stats
