import csv
import io
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from flask import Blueprint, request, jsonify, Response
from app.models import (
    Guardian,
    Patient,
    Medication,
    MedicationEvent,
    NotificationLog,
)
from app.providers import get_integrations_status
from app.services.security import guardian_required, guardian_owns_patient, get_guardian_patient_ids

reports_bp = Blueprint("reports", __name__, url_prefix="/api/reports")


@reports_bp.route("/dashboard", methods=["GET"])
@guardian_required
def dashboard_summary(guardian: Guardian):
    """100% live database metrics — zero hardcoded statistics."""
    patient_id = request.args.get("patient_id")
    if patient_id:
        patient = guardian_owns_patient(guardian, patient_id)
        if not patient:
            return jsonify({"error": "Patient not found or unauthorized."}), 404
        pids = [patient.id]
    else:
        pids = get_guardian_patient_ids(guardian)

    now = datetime.now(timezone.utc)

    if not pids:
        return jsonify({
            "stats": {
                "total_patients": 0,
                "active_medications": 0,
                "todays_scheduled_reminders": 0,
                "confirmed_acknowledgments": 0,
                "no_response_events": 0,
                "reported_not_taken_events": 0,
                "failed_deliveries": 0,
                "unread_notifications": 0,
            },
            "recent_notifications": [],
            "upcoming_events": [],
            "patient_statuses": [],
            "integrations": get_integrations_status(),
            "disclaimer": "All confirmations are patient-reported acknowledgments, not medically verified ingestion.",
        }), 200

    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    patients_list = Patient.query.filter(Patient.id.in_(pids)).all()
    today_dates = set()
    for p in patients_list:
        try:
            tz = ZoneInfo(p.timezone or "Asia/Kolkata")
        except (ZoneInfoNotFoundError, KeyError, ValueError):
            tz = ZoneInfo("Asia/Kolkata")
        today_dates.add(now.astimezone(tz).strftime("%Y-%m-%d"))
    if not today_dates:
        today_dates.add(now.strftime("%Y-%m-%d"))

    total_patients = Patient.query.filter(Patient.id.in_(pids), Patient.is_active.is_(True)).count()
    active_medications = Medication.query.filter(
        Medication.patient_id.in_(pids), Medication.status == "active"
    ).count()
    todays_events = MedicationEvent.query.filter(
        MedicationEvent.patient_id.in_(pids),
        MedicationEvent.scheduled_local_date.in_(list(today_dates)),
    ).all()

    confirmed_ack = MedicationEvent.query.filter(
        MedicationEvent.patient_id.in_(pids),
        MedicationEvent.status == "acknowledged_taken",
    ).count()
    no_response = MedicationEvent.query.filter(
        MedicationEvent.patient_id.in_(pids),
        MedicationEvent.status == "no_response",
    ).count()
    not_taken = MedicationEvent.query.filter(
        MedicationEvent.patient_id.in_(pids),
        MedicationEvent.status == "reported_not_taken",
    ).count()
    failed = MedicationEvent.query.filter(
        MedicationEvent.patient_id.in_(pids),
        MedicationEvent.status == "failed_delivery",
    ).count()

    unread = NotificationLog.query.filter_by(guardian_id=guardian.id, is_read=False).count()
    recent_notifications = (
        NotificationLog.query.filter_by(guardian_id=guardian.id)
        .order_by(NotificationLog.created_at.desc())
        .limit(8)
        .all()
    )

    upcoming_events = (
        MedicationEvent.query.filter(
            MedicationEvent.patient_id.in_(pids),
            MedicationEvent.status.in_(["scheduled", "sent", "delivered", "deferred"]),
        )
        .order_by(MedicationEvent.scheduled_for_utc.asc())
        .limit(12)
        .all()
    )

    patient_statuses = []
    for p in patients_list:
        last_ev = (
            MedicationEvent.query.filter_by(patient_id=p.id)
            .order_by(MedicationEvent.scheduled_for_utc.desc())
            .first()
        )
        patient_statuses.append({
            "patient_id": p.id,
            "full_name": p.full_name,
            "device_type": p.device_type,
            "preferred_language": p.preferred_language,
            "communication_preference": p.communication_preference,
            "consent_status": p.consent_status,
            "active_medications": Medication.query.filter_by(patient_id=p.id, status="active").count(),
            "last_event_status": last_ev.status if last_ev else None,
            "last_response_at": last_ev.response_received_at.isoformat() if (last_ev and last_ev.response_received_at) else None,
        })

    return jsonify({
        "stats": {
            "total_patients": total_patients,
            "active_medications": active_medications,
            "todays_scheduled_reminders": len(todays_events),
            "confirmed_acknowledgments": confirmed_ack,
            "no_response_events": no_response,
            "reported_not_taken_events": not_taken,
            "failed_deliveries": failed,
            "unread_notifications": unread,
        },
        "recent_notifications": [n.to_dict() for n in recent_notifications],
        "upcoming_events": [e.to_dict() for e in upcoming_events],
        "patient_statuses": patient_statuses,
        "integrations": get_integrations_status(),
        "disclaimer": "All confirmations are patient-reported acknowledgments, not medically verified ingestion.",
    }), 200


@reports_bp.route("/trends", methods=["GET"])
@guardian_required
def acknowledgment_trends(guardian: Guardian):
    period = (request.args.get("period") or "weekly").lower()
    days = 30 if period == "monthly" else 7
    patient_id = request.args.get("patient_id")

    if patient_id:
        patient = guardian_owns_patient(guardian, patient_id)
        if not patient:
            return jsonify({"error": "Unauthorized"}), 403
        pids = [patient.id]
    else:
        pids = get_guardian_patient_ids(guardian)

    now = datetime.now(timezone.utc)
    start_date = (now - timedelta(days=days - 1)).date()

    series_map = {}
    for i in range(days):
        d = (start_date + timedelta(days=i)).isoformat()
        series_map[d] = {
            "date": d,
            "acknowledged_taken": 0,
            "reported_not_taken": 0,
            "no_response": 0,
            "deferred": 0,
            "pending": 0,
            "failed_delivery": 0,
            "total": 0,
        }

    if pids:
        events = MedicationEvent.query.filter(
            MedicationEvent.patient_id.in_(pids),
            MedicationEvent.scheduled_local_date >= start_date.isoformat(),
        ).all()
        for ev in events:
            bucket = series_map.get(ev.scheduled_local_date)
            if not bucket:
                continue
            bucket["total"] += 1
            if ev.status == "acknowledged_taken":
                bucket["acknowledged_taken"] += 1
            elif ev.status == "reported_not_taken":
                bucket["reported_not_taken"] += 1
            elif ev.status == "no_response":
                bucket["no_response"] += 1
            elif ev.status == "deferred":
                bucket["deferred"] += 1
            elif ev.status == "failed_delivery":
                bucket["failed_delivery"] += 1
            else:
                bucket["pending"] += 1

    totals = defaultdict(int)
    for b in series_map.values():
        for k, v in b.items():
            if k != "date":
                totals[k] += v

    total_events = totals["total"]
    ack_rate = round((totals["acknowledged_taken"] / total_events) * 100, 1) if total_events > 0 else None

    return jsonify({
        "period": period,
        "days": days,
        "series": list(series_map.values()),
        "totals": dict(totals),
        "acknowledgment_rate_pct": ack_rate,
        "disclaimer": "Rates reflect patient-reported acknowledgments, not verified ingestion.",
    }), 200


@reports_bp.route("/export-csv", methods=["GET"])
@guardian_required
def export_csv(guardian: Guardian):
    patient_id = request.args.get("patient_id")
    if patient_id:
        if not guardian_owns_patient(guardian, patient_id):
            return jsonify({"error": "Unauthorized"}), 403
        pids = [patient_id]
    else:
        pids = get_guardian_patient_ids(guardian)

    events = (
        MedicationEvent.query.filter(MedicationEvent.patient_id.in_(pids))
        .order_by(MedicationEvent.scheduled_for_utc.desc())
        .all()
        if pids else []
    )
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Event ID", "Patient", "Medicine", "Dosage", "Local Date", "Local Time",
        "Slot", "Status", "Response Channel", "Response Time (UTC)", "Retries", "Note"
    ])
    for ev in events:
        writer.writerow([
            ev.id,
            ev.patient.full_name if ev.patient else "",
            ev.medication.medicine_name if ev.medication else "",
            ev.medication.dosage if ev.medication else "",
            ev.scheduled_local_date,
            ev.scheduled_local_time,
            ev.slot_label,
            ev.status,
            ev.response_channel or "",
            ev.response_received_at.isoformat() if ev.response_received_at else "",
            ev.retry_count,
            "Patient-reported acknowledgment only",
        ])
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=carebridge_medication_report.csv"},
    )
