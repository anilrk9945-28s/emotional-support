"""Web Push Notification delivery service using pywebpush + VAPID keys.

Strict privacy & routing guarantees:
- Subscriptions belong ONLY to authenticated patient accounts (`PushSubscription.patient_id`).
- Never uses a guardian's subscription for patient medication reminders.
- Never exposes VAPID_PRIVATE_KEY to the frontend.
- Supports multiple active devices per patient.
- Automatically deactivates expired/unsubscribed endpoints (HTTP 404 / 410).
"""
import json
import logging
from datetime import datetime, timezone
from flask import current_app
from app.extensions import db
from app.models import Patient, PushSubscription, NotificationLog
from app.services.security import create_push_action_token

logger = logging.getLogger("carebridge.webpush")


def is_push_configured() -> bool:
    return bool(
        (current_app.config.get("VAPID_PUBLIC_KEY") or "").strip()
        and (current_app.config.get("VAPID_PRIVATE_KEY") or "").strip()
    )


def send_web_push_to_patient(
    *,
    patient: Patient,
    title: str,
    body: str,
    url: str = "/patient",
    tag: str | None = None,
    event_id: str | None = None,
) -> dict:
    """Send a Web Push notification to all active registered devices for this patient."""
    result = {"configured": is_push_configured(), "total_devices": 0, "sent": 0, "expired": 0, "failed": 0, "errors": []}

    if not result["configured"]:
        msg = "Web Push VAPID keys are not configured (set VAPID_PUBLIC_KEY and VAPID_PRIVATE_KEY in backend .env)."
        logger.warning(msg)
        result["errors"].append(msg)
        return result

    subs = PushSubscription.query.filter_by(patient_id=patient.id, is_active=True).all()
    result["total_devices"] = len(subs)
    if not subs:
        logger.info("No active push subscriptions for patient_id=%s (%s); skipping Web Push.", patient.id, patient.full_name)
        return result

    try:
        from pywebpush import webpush, WebPushException
    except ImportError:
        msg = "pywebpush library is not installed on the server."
        logger.error(msg)
        result["errors"].append(msg)
        return result

    private_key = current_app.config["VAPID_PRIVATE_KEY"].strip()
    sub_claim = (current_app.config.get("VAPID_CLAIMS_SUB") or "mailto:admin@carebridge.local").strip()

    action_token = create_push_action_token(event_id, patient.id) if event_id else None
    actions = (
        [
            {"action": "taken", "title": "TAKEN"},
            {"action": "i_will_take", "title": "I WILL TAKE"},
            {"action": "not_taken", "title": "NOT TAKEN"},
        ]
        if event_id
        else []
    )

    payload_json = json.dumps({
        "title": title,
        "body": body,
        "url": f"{url}?event={event_id}" if event_id else url,
        "tag": tag or (f"med-{event_id}" if event_id else "carebridge-reminder"),
        "icon": "/icons/pwa-192x192.png",
        "badge": "/icons/pwa-192x192.png",
        "requireInteraction": True,
        "event_id": event_id,
        "action_token": action_token,
        "actions": actions,
    })

    now = datetime.now(timezone.utc)
    for sub in subs:
        try:
            webpush(
                subscription_info=sub.to_subscription_info(),
                data=payload_json,
                vapid_private_key=private_key,
                vapid_claims={"sub": sub_claim},
                ttl=3600,
            )
            sub.last_success_at = now
            sub.last_error = None
            result["sent"] += 1
            logger.info("Web Push sent to patient_id=%s device=%s", patient.id, sub.id)
        except WebPushException as exc:
            status_code = exc.response.status_code if exc.response is not None else None
            err_detail = str(exc)
            sub.last_error = err_detail[:500]
            if status_code in (404, 410):
                sub.is_active = False
                result["expired"] += 1
                logger.warning(
                    "Expired push subscription deactivated (HTTP %s) patient_id=%s device=%s",
                    status_code,
                    patient.id,
                    sub.id,
                )
            else:
                result["failed"] += 1
                result["errors"].append(f"Device {sub.id[:8]}: HTTP {status_code or 'err'} - {err_detail[:180]}")
                logger.error(
                    "Web Push failed (HTTP %s) patient_id=%s device=%s: %s",
                    status_code,
                    patient.id,
                    sub.id,
                    err_detail,
                )
        except Exception as exc:
            sub.last_error = str(exc)[:500]
            result["failed"] += 1
            result["errors"].append(f"Device {sub.id[:8]}: {exc}")
            logger.exception("Unexpected Web Push error patient_id=%s device=%s", patient.id, sub.id)

    # Record honest NotificationLog entry for patient push attempt (guardian_id=None!)
    log_status = "sent" if result["sent"] > 0 else ("failed" if (result["failed"] > 0 or result["expired"] > 0) else "queued")
    db.session.add(
        NotificationLog(
            guardian_id=None,
            patient_id=patient.id,
            event_id=event_id,
            alert_type="patient_web_push",
            channel="web_push",
            recipient=f"{result['sent']}/{result['total_devices']} device(s)",
            subject=title,
            body=body,
            status=log_status,
            provider="pywebpush",
            error_message="; ".join(result["errors"])[:500] if result["errors"] else None,
        )
    )
    db.session.commit()
    return result
