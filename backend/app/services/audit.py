from flask import request
from app.extensions import db
from app.models import AuditLog


def log_audit(
    *,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    patient_id: str | None = None,
    actor_user_id: str | None = None,
    actor_role: str | None = None,
    metadata: dict | None = None,
):
    ip = None
    try:
        ip = request.headers.get("X-Forwarded-For", request.remote_addr)
        if ip and "," in ip:
            ip = ip.split(",")[0].strip()
    except RuntimeError:
        ip = "system"

    entry = AuditLog(
        actor_user_id=actor_user_id,
        actor_role=actor_role or "system",
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        patient_id=patient_id,
        ip_address=ip,
        metadata_json=metadata or {},
    )
    db.session.add(entry)
    return entry
