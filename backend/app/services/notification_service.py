"""Caregiver & patient notification service with strict recipient separation.

Routing rules:
- Patient medication reminders  -> Patient's registered email (`patient.email`), SMS, IVR/voice.
  NEVER falls back to the guardian's login email. Logs a clear error if `patient.email` is missing.
- Missed medication alerts      -> Guardian's email (`guardian.user.email`), SMS, dashboard.
- Patient dose confirmations    -> Guardian's email (`guardian.user.email`), SMS, dashboard.
- Call failure / SOS alerts     -> Guardian's email (`guardian.user.email`), SMS, dashboard.
"""
from datetime import datetime, timezone
import logging
from app.extensions import db
from app.models import (
    GuardianPatientRelationship,
    Guardian,
    MedicationEvent,
    NotificationLog,
    Patient,
)
from app.providers import get_sms_provider, get_email_provider
from app.providers.sms import mask_phone_number
from app.services.security import normalize_e164_phone

logger = logging.getLogger("carebridge.notifications")


def _create_or_get_log(
    *,
    guardian_id: str | None,
    patient_id: str | None,
    event_id: str | None,
    alert_type: str,
    channel: str,
    recipient: str | None,
    subject: str,
    body: str,
    dedupe_key: str | None,
) -> tuple[NotificationLog, bool]:
    if dedupe_key:
        existing = NotificationLog.query.filter_by(dedupe_key=dedupe_key).first()
        if existing:
            return existing, False
    log = NotificationLog(
        guardian_id=guardian_id,
        patient_id=patient_id,
        event_id=event_id,
        alert_type=alert_type,
        channel=channel,
        recipient=recipient,
        subject=subject,
        body=body,
        dedupe_key=dedupe_key,
        status="queued",
    )
    db.session.add(log)
    db.session.flush()
    return log, True


def dispatch_single_notification(
    log: NotificationLog,
    dlt_variables: list[str] | str | None = None,
) -> NotificationLog:
    """Deliver an existing NotificationLog via its channel honestly."""
    if log.channel == "dashboard":
        log.status = "delivered"
        log.provider = "carebridge_internal"
        return log

    if log.channel == "sms":
        if not log.recipient:
            log.status = "failed"
            log.error_message = "No recipient phone number on file."
            return log
        res = get_sms_provider().send_sms(
            normalize_e164_phone(log.recipient),
            log.body,
            dlt_variables=dlt_variables,
        )
        log.provider = res.provider
        log.provider_message_id = res.external_id
        log.status = res.status  # sent | unconfigured | failed (NEVER faked delivered)
        log.error_message = None if res.ok else res.message
        logger.info(
            "SMS log updated: log_id=%s alert_type=%s to=%s provider=%s status=%s request_id=%s err=%s",
            log.id,
            log.alert_type,
            mask_phone_number(log.recipient),
            log.provider,
            log.status,
            log.provider_message_id,
            log.error_message,
        )
        return log

    if log.channel == "email":
        if not log.recipient:
            log.status = "failed"
            log.error_message = "No recipient email address on file."
            return log
        res = get_email_provider().send_email(log.recipient, log.subject, log.body)
        log.provider = res.provider
        log.provider_message_id = res.external_id
        log.status = res.status  # sent | unconfigured | failed
        log.error_message = None if res.ok else res.message
        return log

    log.status = "failed"
    log.error_message = f"Unsupported channel: {log.channel}"
    return log


def send_patient_reminder_email(
    *,
    patient: Patient,
    subject: str,
    body: str,
    event_id: str | None = None,
    dedupe_key: str | None = None,
) -> tuple[NotificationLog, bool]:
    """Send a medication reminder email strictly to the PATIENT's registered email address.

    NEVER uses or falls back to the guardian's email. If `patient.email` is missing,
    logs a clear error and records a failed NotificationLog entry.
    """
    patient_email = (patient.email or "").strip().lower()
    if not patient_email:
        err_msg = (
            f"Patient email address is missing for patient '{patient.full_name}' "
            f"(id={patient.id}). Reminder email was NOT sent (never sent to guardian)."
        )
        logger.error(err_msg)
        log, is_new = _create_or_get_log(
            guardian_id=None,
            patient_id=patient.id,
            event_id=event_id,
            alert_type="patient_reminder_email",
            channel="email",
            recipient=None,
            subject=subject,
            body=body,
            dedupe_key=dedupe_key,
        )
        if is_new:
            log.status = "failed"
            log.provider = "smtp"
            log.error_message = err_msg
        return log, False

    log, is_new = _create_or_get_log(
        guardian_id=None,
        patient_id=patient.id,
        event_id=event_id,
        alert_type="patient_reminder_email",
        channel="email",
        recipient=patient_email,
        subject=subject,
        body=body,
        dedupe_key=dedupe_key,
    )
    if is_new:
        dispatch_single_notification(log)
        logger.info(
            "Patient reminder email dispatched to %s (patient_id=%s, status=%s)",
            patient_email,
            patient.id,
            log.status,
        )
    return log, (log.status in ("sent", "delivered"))


def send_patient_reminder_sms(
    *,
    patient: Patient,
    body: str,
    subject: str = "CareBridge AI – Medicine Reminder SMS",
    event_id: str | None = None,
    dedupe_key: str | None = None,
    alert_type: str = "patient_reminder_sms",
    dlt_variables: list[str] | str | None = None,
) -> tuple[NotificationLog, bool]:
    """Send a medication reminder SMS directly to the PATIENT with deduplicated NotificationLog & request_id tracking.

    NEVER claims status='delivered' on gateway acceptance; only Fast2SMS DLR API can promote to 'delivered'.
    """
    mobile = normalize_e164_phone(patient.mobile_number or "")
    if not mobile:
        err_msg = (
            f"Patient mobile number is missing for patient_id={patient.id}. "
            "Reminder SMS was NOT sent."
        )
        logger.error(err_msg)
        log, is_new = _create_or_get_log(
            guardian_id=None,
            patient_id=patient.id,
            event_id=event_id,
            alert_type=alert_type,
            channel="sms",
            recipient=None,
            subject=subject,
            body=body,
            dedupe_key=dedupe_key,
        )
        if is_new:
            log.status = "failed"
            log.provider = get_sms_provider().provider
            log.error_message = err_msg
        return log, False

    log, is_new = _create_or_get_log(
        guardian_id=None,
        patient_id=patient.id,
        event_id=event_id,
        alert_type=alert_type,
        channel="sms",
        recipient=mobile,
        subject=subject,
        body=body,
        dedupe_key=dedupe_key,
    )
    if is_new:
        dispatch_single_notification(log, dlt_variables=dlt_variables)
        logger.info(
            "Patient reminder SMS processed: patient_id=%s to=%s status=%s request_id=%s",
            patient.id,
            mask_phone_number(mobile),
            log.status,
            log.provider_message_id,
        )
    else:
        logger.info(
            "Duplicate patient SMS prevented: dedupe_key=%s existing_log_id=%s status=%s",
            dedupe_key,
            log.id,
            log.status,
        )
    return log, (log.status in ("sent", "delivered"))


def refresh_sms_delivery_status(log: NotificationLog) -> dict:
    """Poll Fast2SMS Delivery Report API for an SMS NotificationLog and persist real status."""
    if log.channel != "sms":
        return {"ok": False, "status": log.status, "message": "Delivery report is only available for SMS notifications."}
    if not log.provider_message_id:
        return {
            "ok": False,
            "status": log.status,
            "message": "No Fast2SMS request_id stored for this SMS (it may have failed or been unconfigured before submission).",
        }

    res = get_sms_provider().fetch_delivery_report(log.provider_message_id)
    if res.ok and res.status in ("queued", "sent", "delivered", "failed"):
        log.status = res.status
        failure_reason = (res.data or {}).get("failure_reason")
        if res.status == "failed":
            log.error_message = failure_reason or res.message
        elif res.status == "delivered":
            log.error_message = None
            if log.event_id:
                ev = db.session.get(MedicationEvent, log.event_id)
                if ev and not ev.delivered_at:
                    ev.delivered_at = datetime.now(timezone.utc)
                    if ev.status == "sent":
                        ev.status = "delivered"
        db.session.commit()
    return {
        "ok": res.ok,
        "status": log.status,
        "provider": res.provider,
        "request_id": log.provider_message_id,
        "message": res.message,
        "data": res.data,
        "notification": log.to_dict(),
    }


def notify_patient_guardians(
    *,
    patient: Patient,
    alert_type: str,
    subject: str,
    body: str,
    event_id: str | None = None,
    dedupe_prefix: str | None = None,
    channels_override: list[str] | None = None,
) -> list[NotificationLog]:
    """Send deduplicated alerts across enabled channels for all guardians linked to a patient."""
    links = GuardianPatientRelationship.query.filter_by(
        patient_id=patient.id, can_receive_alerts=True
    ).all()
    created_logs: list[NotificationLog] = []

    for link in links:
        guardian = db.session.get(Guardian, link.guardian_id)
        if not guardian or not guardian.user:
            continue

        allowed = set(channels_override) if channels_override is not None else None
        channels = []
        if guardian.notify_dashboard and (allowed is None or "dashboard" in allowed):
            channels.append(("dashboard", guardian.user.id))
        if guardian.notify_sms and guardian.user.phone and (allowed is None or "sms" in allowed):
            channels.append(("sms", guardian.user.phone))
        if guardian.notify_email and guardian.user.email and (allowed is None or "email" in allowed):
            channels.append(("email", guardian.user.email))

        for channel, recipient in channels:
            dedupe_key = f"{dedupe_prefix}:{guardian.id}:{channel}" if dedupe_prefix else None
            log, is_new = _create_or_get_log(
                guardian_id=guardian.id,
                patient_id=patient.id,
                event_id=event_id,
                alert_type=alert_type,
                channel=channel,
                recipient=recipient,
                subject=subject,
                body=body,
                dedupe_key=dedupe_key,
            )
            if is_new:
                dispatch_single_notification(log)
                created_logs.append(log)

    return created_logs
