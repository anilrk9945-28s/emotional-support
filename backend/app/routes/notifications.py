from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models import Guardian, NotificationLog, TelephonyCallLog
from app.services.security import guardian_required, get_guardian_patient_ids
from app.services.notification_service import dispatch_single_notification, refresh_sms_delivery_status

notifications_bp = Blueprint("notifications", __name__, url_prefix="/api/notifications")


def _guardian_can_access_log(guardian: Guardian, log: NotificationLog) -> bool:
    if log.guardian_id == guardian.id:
        return True
    if log.patient_id and log.patient_id in get_guardian_patient_ids(guardian):
        return True
    return False


@notifications_bp.route("", methods=["GET"])
@guardian_required
def list_notifications(guardian: Guardian):
    channel = request.args.get("channel")
    status = request.args.get("status")
    pids = get_guardian_patient_ids(guardian)

    # Include guardian alerts AND patient-level SMS/email reminder logs for this guardian's patients
    # so request_id, QUEUED/SENT/DELIVERED/FAILED status, and failure reasons are fully visible.
    if pids:
        q = NotificationLog.query.filter(
            db.or_(
                NotificationLog.guardian_id == guardian.id,
                db.and_(
                    NotificationLog.guardian_id.is_(None),
                    NotificationLog.patient_id.in_(pids),
                ),
            )
        )
    else:
        q = NotificationLog.query.filter_by(guardian_id=guardian.id)

    if channel:
        q = q.filter_by(channel=channel)
    if status:
        q = q.filter_by(status=status)
    logs = q.order_by(NotificationLog.created_at.desc()).limit(150).all()
    unread = NotificationLog.query.filter_by(guardian_id=guardian.id, is_read=False).count()
    return jsonify({"notifications": [l.to_dict() for l in logs], "unread_count": unread}), 200


@notifications_bp.route("/<notification_id>/read", methods=["POST"])
@guardian_required
def mark_read(guardian: Guardian, notification_id: str):
    log = NotificationLog.query.get(notification_id)
    if not log or not _guardian_can_access_log(guardian, log):
        return jsonify({"error": "Notification not found."}), 404
    log.is_read = True
    db.session.commit()
    return jsonify({"notification": log.to_dict()}), 200


@notifications_bp.route("/read-all", methods=["POST"])
@guardian_required
def mark_all_read(guardian: Guardian):
    NotificationLog.query.filter_by(guardian_id=guardian.id, is_read=False).update({"is_read": True})
    db.session.commit()
    return jsonify({"ok": True}), 200


@notifications_bp.route("/<notification_id>/retry", methods=["POST"])
@guardian_required
def retry_notification(guardian: Guardian, notification_id: str):
    log = NotificationLog.query.get(notification_id)
    if not log or not _guardian_can_access_log(guardian, log):
        return jsonify({"error": "Notification not found."}), 404
    log.retry_count = (log.retry_count or 0) + 1
    dispatch_single_notification(log)
    db.session.commit()
    return jsonify({"notification": log.to_dict()}), 200


@notifications_bp.route("/<notification_id>/check-delivery", methods=["POST"])
@guardian_required
def check_sms_delivery(guardian: Guardian, notification_id: str):
    """Query Fast2SMS Delivery Report API for this SMS log and update its real status."""
    log = NotificationLog.query.get(notification_id)
    if not log or not _guardian_can_access_log(guardian, log):
        return jsonify({"error": "Notification not found."}), 404
    result = refresh_sms_delivery_status(log)
    return jsonify(result), (200 if result.get("ok") else 400)


@notifications_bp.route("/calls", methods=["GET"])
@guardian_required
def list_call_logs(guardian: Guardian):
    pids = get_guardian_patient_ids(guardian)
    calls = (
        TelephonyCallLog.query.filter(TelephonyCallLog.patient_id.in_(pids))
        .order_by(TelephonyCallLog.created_at.desc())
        .limit(100)
        .all()
        if pids else []
    )
    return jsonify({"call_logs": [c.to_dict() for c in calls]}), 200
