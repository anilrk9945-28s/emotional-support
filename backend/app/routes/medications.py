from datetime import date
from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models import Guardian, Medication, MedicationSchedule
from app.services.security import (
    guardian_required,
    guardian_owns_patient,
    get_guardian_patient_ids,
    validate_time_hhmm,
)
from app.services.scheduler_service import generate_upcoming_events
from app.services.audit import log_audit

medications_bp = Blueprint("medications", __name__, url_prefix="/api/medications")


def _parse_date(val):
    if not val:
        return None
    try:
        return date.fromisoformat(str(val)[:10])
    except ValueError:
        return None


@medications_bp.route("", methods=["GET"])
@guardian_required
def list_medications(guardian: Guardian):
    patient_id = request.args.get("patient_id")
    if patient_id:
        patient = guardian_owns_patient(guardian, patient_id)
        if not patient:
            return jsonify({"error": "Patient not found or unauthorized."}), 404
        meds = Medication.query.filter_by(patient_id=patient_id).order_by(Medication.created_at.desc()).all()
    else:
        pids = get_guardian_patient_ids(guardian)
        meds = (
            Medication.query.filter(Medication.patient_id.in_(pids)).order_by(Medication.created_at.desc()).all()
            if pids else []
        )
    return jsonify({"medications": [m.to_dict() for m in meds]}), 200


@medications_bp.route("", methods=["POST"])
@guardian_required
def create_medication(guardian: Guardian):
    data = request.get_json(silent=True) or {}
    patient_id = data.get("patient_id")
    patient = guardian_owns_patient(guardian, patient_id)
    if not patient:
        return jsonify({"error": "Valid patient_id belonging to your account is required."}), 404

    medicine_name = (data.get("medicine_name") or "").strip()
    dosage = (data.get("dosage") or "").strip()
    start_date = _parse_date(data.get("start_date"))
    end_date = _parse_date(data.get("end_date"))
    schedules_data = data.get("schedules") or []

    if not medicine_name or not dosage:
        return jsonify({"error": "Medicine name and prescribed dosage (as instructed by clinician) are required."}), 400
    if not start_date:
        return jsonify({"error": "Valid start_date (YYYY-MM-DD) is required."}), 400
    if end_date and end_date < start_date:
        return jsonify({"error": "end_date cannot be before start_date."}), 400
    if not schedules_data or not isinstance(schedules_data, list):
        return jsonify({"error": "At least one reminder schedule slot is required."}), 400

    # Validate & deduplicate schedules
    seen_slots = set()
    clean_schedules = []
    for s in schedules_data:
        slot = (s.get("slot_label") or "custom").strip().lower()
        if slot not in ("morning", "afternoon", "evening", "night", "custom"):
            slot = "custom"
        rtime = (s.get("reminder_time") or "").strip()
        if not validate_time_hhmm(rtime):
            return jsonify({"error": f"Invalid reminder_time '{rtime}'. Use HH:MM (24-hour)."}), 400
        key = (slot, rtime)
        if key in seen_slots:
            continue
        seen_slots.add(key)
        days = s.get("days_of_week")
        if not isinstance(days, list) or not days:
            days = [0, 1, 2, 3, 4, 5, 6]
        clean_schedules.append((slot, rtime, [int(d) for d in days if 0 <= int(d) <= 6]))

    med = Medication(
        patient_id=patient.id,
        created_by_guardian_id=guardian.id,
        medicine_name=medicine_name,
        dosage=dosage,
        instructions=(data.get("instructions") or "").strip() or None,
        start_date=start_date,
        end_date=end_date,
        frequency=(data.get("frequency") or "daily").strip().lower(),
        reminders_per_day=len(clean_schedules),
        notes=(data.get("notes") or "").strip() or None,
        clinician_name=(data.get("clinician_name") or "").strip() or None,
        clinician_contact=(data.get("clinician_contact") or "").strip() or None,
        status="active",
    )
    db.session.add(med)
    db.session.flush()

    for slot, rtime, days in clean_schedules:
        db.session.add(
            MedicationSchedule(
                medication_id=med.id,
                slot_label=slot,
                reminder_time=rtime,
                days_of_week=days,
                is_active=True,
            )
        )

    log_audit(
        action="medication_created",
        resource_type="medication",
        resource_id=med.id,
        patient_id=patient.id,
        actor_user_id=guardian.user_id,
        actor_role="guardian",
        metadata={"medicine_name": medicine_name, "schedules_count": len(clean_schedules)},
    )
    db.session.commit()

    # Generate upcoming events idempotently right away so dashboard reflects real schedule
    generate_upcoming_events(horizon_hours=24)

    return jsonify({
        "medication": med.to_dict(),
        "safety_note": "CareBridge AI records only guardian-entered medical schedules and never recommends dosages.",
    }), 201


@medications_bp.route("/<medication_id>", methods=["PUT", "PATCH"])
@guardian_required
def update_medication(guardian: Guardian, medication_id: str):
    med = Medication.query.get(medication_id)
    if not med or not guardian_owns_patient(guardian, med.patient_id):
        return jsonify({"error": "Medication not found or unauthorized."}), 404
    data = request.get_json(silent=True) or {}

    for field in ("medicine_name", "dosage", "instructions", "notes", "clinician_name", "clinician_contact", "frequency"):
        if field in data:
            val = (data[field] or "").strip()
            if field in ("medicine_name", "dosage") and not val:
                return jsonify({"error": f"{field} cannot be empty."}), 400
            setattr(med, field, val or None)

    if "start_date" in data:
        sd = _parse_date(data["start_date"])
        if sd:
            med.start_date = sd
    if "end_date" in data:
        med.end_date = _parse_date(data["end_date"])
    if "status" in data and data["status"] in ("active", "paused", "deactivated"):
        med.status = data["status"]

    if "schedules" in data and isinstance(data["schedules"], list):
        MedicationSchedule.query.filter_by(medication_id=med.id).delete()
        seen = set()
        for s in data["schedules"]:
            slot = (s.get("slot_label") or "custom").strip().lower()
            rtime = (s.get("reminder_time") or "").strip()
            if not validate_time_hhmm(rtime):
                return jsonify({"error": f"Invalid reminder_time '{rtime}'."}), 400
            if (slot, rtime) in seen:
                continue
            seen.add((slot, rtime))
            days = s.get("days_of_week") or [0, 1, 2, 3, 4, 5, 6]
            db.session.add(
                MedicationSchedule(
                    medication_id=med.id,
                    slot_label=slot,
                    reminder_time=rtime,
                    days_of_week=days,
                    is_active=True,
                )
            )
        med.reminders_per_day = len(seen)

    log_audit(
        action="medication_updated",
        resource_type="medication",
        resource_id=med.id,
        patient_id=med.patient_id,
        actor_user_id=guardian.user_id,
        actor_role="guardian",
        metadata={"status": med.status},
    )
    db.session.commit()
    if med.status == "active":
        generate_upcoming_events(horizon_hours=24)
    return jsonify({"medication": med.to_dict()}), 200


@medications_bp.route("/<medication_id>/status", methods=["POST"])
@guardian_required
def set_medication_status(guardian: Guardian, medication_id: str):
    med = Medication.query.get(medication_id)
    if not med or not guardian_owns_patient(guardian, med.patient_id):
        return jsonify({"error": "Medication not found or unauthorized."}), 404
    data = request.get_json(silent=True) or {}
    new_status = (data.get("status") or "").strip().lower()
    if new_status not in ("active", "paused", "deactivated"):
        return jsonify({"error": "Status must be active, paused, or deactivated."}), 400
    med.status = new_status
    for s in med.schedules:
        s.is_active = (new_status == "active")
    log_audit(
        action=f"medication_{new_status}",
        resource_type="medication",
        resource_id=med.id,
        patient_id=med.patient_id,
        actor_user_id=guardian.user_id,
        actor_role="guardian",
    )
    db.session.commit()
    return jsonify({"medication": med.to_dict()}), 200


@medications_bp.route("/<medication_id>", methods=["DELETE"])
@guardian_required
def delete_medication(guardian: Guardian, medication_id: str):
    med = Medication.query.get(medication_id)
    if not med or not guardian_owns_patient(guardian, med.patient_id):
        return jsonify({"error": "Medication not found or unauthorized."}), 404
    pid = med.patient_id
    db.session.delete(med)
    log_audit(
        action="medication_deleted",
        resource_type="medication",
        resource_id=medication_id,
        patient_id=pid,
        actor_user_id=guardian.user_id,
        actor_role="guardian",
    )
    db.session.commit()
    return jsonify({"message": "Medication deleted."}), 200
