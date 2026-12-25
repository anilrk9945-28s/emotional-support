"""Caregiver notification service with deduplication, multi-channel dispatch, and retry logs."""
from app.extensions import db
from app.models import (
    GuardianPatientRelationship,
    Guardian,
    NotificationLog,
    Patient,
)
from app.providers import get_sms_provider, get_email_provider
from app.services.security import normalize_e164_phone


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


def dispatch_single_notification(log: NotificationLog) -> NotificationLog:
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
        res = get_sms_provider().send_sms(normalize_e164_phone(log.recipient), log.body)
        log.provider = res.provider
        log.provider_message_id = res.external_id
        log.status = res.status  # sent | unconfigured | failed (NEVER faked delivered)
        log.error_message = None if res.ok else res.message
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


def notify_patient_guardians(
    *,
    patient: Patient,
    alert_type: str,
    subject: str,
    body: str,
    event_id: str | None = None,
    dedupe_prefix: str | None = None,
) -> list[NotificationLog]:
    """Send deduplicated alerts across enabled channels for all guardians linked to a patient."""
    links = GuardianPatientRelationship.query.filter_by(
        patient_id=patient.id, can_receive_alerts=True
    ).all()
    created_logs: list[NotificationLog] = []

    for link in links:
        guardian = Guardian.query.get(link.guardian_id)
        if not guardian or not guardian.user:
            continue

        channels = []
        if guardian.notify_dashboard:
            channels.append(("dashboard", guardian.user.id))
        if guardian.notify_sms and guardian.user.phone:
            channels.append(("sms", guardian.user.phone))
        if guardian.notify_email and guardian.user.email:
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
