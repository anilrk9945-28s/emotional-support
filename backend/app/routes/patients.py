import secrets
from datetime import datetime, timezone, date
from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models import (
    Guardian,
    Patient,
    GuardianPatientRelationship,
    EmergencyContact,
    VoiceSample,
    FamilyMemory,
    MemoryVideo,
)
from app.providers import get_storage
from app.i18n.translations import normalize_language, EMOTIONAL_TONES
from app.services.security import guardian_required, guardian_owns_patient, validate_phone
from app.services.audit import log_audit

patients_bp = Blueprint("patients", __name__, url_prefix="/api/patients")


def _parse_date(val):
    if not val:
        return None
    try:
        return date.fromisoformat(str(val)[:10])
    except ValueError:
        return None


@patients_bp.route("", methods=["GET"])
@guardian_required
def list_patients(guardian: Guardian):
    links = GuardianPatientRelationship.query.filter_by(guardian_id=guardian.id).all()
    patients = []
    for link in links:
        p = Patient.query.get(link.patient_id)
        if p:
            d = p.to_dict()
            d["active_medications_count"] = sum(1 for m in p.medications if m.status == "active")
            patients.append(d)
    return jsonify({"patients": patients}), 200


@patients_bp.route("", methods=["POST"])
@guardian_required
def create_patient(guardian: Guardian):
    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or "").strip()
    mobile_number = (data.get("mobile_number") or "").strip()
    if len(full_name) < 2:
        return jsonify({"error": "Patient full name is required."}), 400
    if not validate_phone(mobile_number):
        return jsonify({"error": "Valid patient mobile number is required."}), 400

    device_type = (data.get("device_type") or "keypad").strip().lower()
    if device_type not in ("smartphone", "keypad"):
        return jsonify({"error": "device_type must be 'smartphone' or 'keypad'."}), 400

    consent_status = (data.get("consent_status") or "pending").strip().lower()
    if consent_status not in ("granted", "pending", "revoked"):
        consent_status = "pending"

    tone = (data.get("emotional_tone") or "loving").strip().lower()
    if tone not in EMOTIONAL_TONES:
        tone = "loving"

    dob = _parse_date(data.get("date_of_birth"))
    age = data.get("age")
    if age is not None and age != "":
        try:
            age = int(age)
        except ValueError:
            return jsonify({"error": "Age must be a valid number."}), 400
    else:
        age = None

    patient = Patient(
        full_name=full_name,
        affectionate_name=(data.get("affectionate_name") or full_name.split()[0]).strip(),
        age=age,
        date_of_birth=dob,
        mobile_number=mobile_number,
        email=(data.get("email") or "").strip().lower() or None,
        preferred_language=normalize_language(data.get("preferred_language", "en")),
        device_type=device_type,
        relationship_with_guardian=(data.get("relationship_with_guardian") or "Parent").strip(),
        emergency_contact_name=(data.get("emergency_contact_name") or "").strip() or None,
        emergency_contact_number=(data.get("emergency_contact_number") or "").strip() or None,
        communication_preference=(data.get("communication_preference") or "voice_call").strip(),
        reminder_delivery_preference=(data.get("reminder_delivery_preference") or "ivr_and_sms").strip(),
        emotional_tone=tone,
        timezone=(data.get("timezone") or "Asia/Kolkata").strip(),
        accessibility_preferences=data.get("accessibility_preferences") or {"large_text": True, "high_contrast": True},
        consent_status=consent_status,
        consent_method=(data.get("consent_method") or "in_app").strip() if consent_status == "granted" else None,
        consent_recorded_at=datetime.now(timezone.utc) if consent_status == "granted" else None,
        consent_notes=(data.get("consent_notes") or "").strip() or None,
        response_wait_minutes=int(data.get("response_wait_minutes") or 15),
        followup_wait_minutes=int(data.get("followup_wait_minutes") or 15),
        send_followup_reminder=bool(data.get("send_followup_reminder", True)),
        max_retries=int(data.get("max_retries") or 2),
    )

    # Optional guardian-provided PIN for smartphone login (otherwise auto-generate a 6-digit PIN)
    raw_pin = (data.get("access_pin") or "").strip()
    issued_pin = None
    if raw_pin:
        if not raw_pin.isdigit() or not (4 <= len(raw_pin) <= 6):
            return jsonify({"error": "Access PIN must be 4 to 6 digits."}), 400
        patient.set_access_pin(raw_pin)
        issued_pin = raw_pin
    else:
        issued_pin = f"{secrets.randbelow(900000) + 100000}"
        patient.set_access_pin(issued_pin)

    db.session.add(patient)
    db.session.flush()

    link = GuardianPatientRelationship(
        guardian_id=guardian.id,
        patient_id=patient.id,
        relationship_label=patient.relationship_with_guardian or "Family Member",
        is_primary=True,
    )
    db.session.add(link)

    if patient.emergency_contact_name and patient.emergency_contact_number:
        db.session.add(
            EmergencyContact(
                patient_id=patient.id,
                name=patient.emergency_contact_name,
                relationship="Emergency Contact",
                phone_number=patient.emergency_contact_number,
                priority_order=1,
            )
        )

    log_audit(
        action="patient_created",
        resource_type="patient",
        resource_id=patient.id,
        patient_id=patient.id,
        actor_user_id=guardian.user_id,
        actor_role="guardian",
        metadata={"device_type": device_type, "consent_status": consent_status},
    )
    db.session.commit()

    return jsonify({
        "patient": patient.to_dict(),
        "issued_access_pin": issued_pin,
        "note": "Share this access PIN securely with the patient if they use the smartphone portal. No email is required.",
    }), 201


@patients_bp.route("/<patient_id>", methods=["GET"])
@guardian_required
def get_patient(guardian: Guardian, patient_id: str):
    patient = guardian_owns_patient(guardian, patient_id)
    if not patient:
        return jsonify({"error": "Patient not found or unauthorized."}), 404
    return jsonify({"patient": patient.to_dict()}), 200


@patients_bp.route("/<patient_id>", methods=["PUT", "PATCH"])
@guardian_required
def update_patient(guardian: Guardian, patient_id: str):
    patient = guardian_owns_patient(guardian, patient_id)
    if not patient:
        return jsonify({"error": "Patient not found or unauthorized."}), 404
    data = request.get_json(silent=True) or {}

    for field in (
        "full_name", "affectionate_name", "relationship_with_guardian",
        "emergency_contact_name", "emergency_contact_number",
        "communication_preference", "reminder_delivery_preference",
        "timezone", "consent_notes",
    ):
        if field in data:
            setattr(patient, field, (data[field] or "").strip() or None)

    if "mobile_number" in data:
        if not validate_phone(data["mobile_number"]):
            return jsonify({"error": "Invalid mobile number."}), 400
        patient.mobile_number = data["mobile_number"].strip()
    if "email" in data:
        patient.email = (data["email"] or "").strip().lower() or None
    if "preferred_language" in data:
        patient.preferred_language = normalize_language(data["preferred_language"])
    if "device_type" in data and data["device_type"] in ("smartphone", "keypad"):
        patient.device_type = data["device_type"]
    if "emotional_tone" in data and data["emotional_tone"] in EMOTIONAL_TONES:
        patient.emotional_tone = data["emotional_tone"]
    if "age" in data:
        patient.age = int(data["age"]) if data["age"] not in (None, "") else None
    if "date_of_birth" in data:
        patient.date_of_birth = _parse_date(data["date_of_birth"])
    if "accessibility_preferences" in data and isinstance(data["accessibility_preferences"], dict):
        patient.accessibility_preferences = data["accessibility_preferences"]
    if "consent_status" in data and data["consent_status"] in ("granted", "pending", "revoked"):
        patient.consent_status = data["consent_status"]
        if data["consent_status"] == "granted":
            patient.consent_recorded_at = datetime.now(timezone.utc)
            if data.get("consent_method"):
                patient.consent_method = data["consent_method"]
    if "response_wait_minutes" in data:
        patient.response_wait_minutes = max(5, min(int(data["response_wait_minutes"]), 120))
    if "followup_wait_minutes" in data:
        patient.followup_wait_minutes = max(5, min(int(data["followup_wait_minutes"]), 120))
    if "send_followup_reminder" in data:
        patient.send_followup_reminder = bool(data["send_followup_reminder"])
    if "max_retries" in data:
        patient.max_retries = max(0, min(int(data["max_retries"]), 5))

    log_audit(
        action="patient_updated",
        resource_type="patient",
        resource_id=patient.id,
        patient_id=patient.id,
        actor_user_id=guardian.user_id,
        actor_role="guardian",
    )
    db.session.commit()
    return jsonify({"patient": patient.to_dict()}), 200


@patients_bp.route("/<patient_id>/reset-pin", methods=["POST"])
@guardian_required
def reset_patient_pin(guardian: Guardian, patient_id: str):
    patient = guardian_owns_patient(guardian, patient_id)
    if not patient:
        return jsonify({"error": "Patient not found or unauthorized."}), 404
    data = request.get_json(silent=True) or {}
    custom_pin = (data.get("access_pin") or "").strip()
    if custom_pin:
        if not custom_pin.isdigit() or not (4 <= len(custom_pin) <= 6):
            return jsonify({"error": "Access PIN must be 4 to 6 digits."}), 400
        pin = custom_pin
    else:
        pin = f"{secrets.randbelow(900000) + 100000}"

    patient.set_access_pin(pin)
    log_audit(
        action="patient_pin_reset",
        resource_type="patient",
        resource_id=patient.id,
        patient_id=patient.id,
        actor_user_id=guardian.user_id,
        actor_role="guardian",
    )
    db.session.commit()
    return jsonify({"issued_access_pin": pin, "patient_id": patient.id}), 200


@patients_bp.route("/<patient_id>/export", methods=["GET"])
@guardian_required
def export_patient_data(guardian: Guardian, patient_id: str):
    patient = guardian_owns_patient(guardian, patient_id)
    if not patient:
        return jsonify({"error": "Patient not found or unauthorized."}), 404
    return jsonify({
        "patient": patient.to_dict(),
        "medications": [m.to_dict() for m in patient.medications],
        "events": [e.to_dict() for e in patient.events],
        "emergency_contacts": [c.to_dict() for c in patient.emergency_contacts],
        "voice_samples": [v.to_dict() for v in patient.voice_samples],
        "voice_models": [m.to_dict() for m in patient.voice_models],
        "memories": [m.to_dict() for m in patient.memories],
        "memory_videos": [v.to_dict() for v in patient.memory_videos],
        "exported_at": datetime.now(timezone.utc).isoformat(),
    }), 200


@patients_bp.route("/<patient_id>", methods=["DELETE"])
@guardian_required
def delete_patient(guardian: Guardian, patient_id: str):
    """Permanently delete a patient, all records, and all private media files."""
    patient = guardian_owns_patient(guardian, patient_id)
    if not patient:
        return jsonify({"error": "Patient not found or unauthorized."}), 404

    storage = get_storage()
    for vs in VoiceSample.query.filter_by(patient_id=patient.id).all():
        storage.delete(vs.storage_key)
    for mem in FamilyMemory.query.filter_by(patient_id=patient.id).all():
        if mem.storage_key:
            storage.delete(mem.storage_key)
    for vid in MemoryVideo.query.filter_by(patient_id=patient.id).all():
        if vid.storage_key:
            storage.delete(vid.storage_key)

    log_audit(
        action="patient_data_deleted",
        resource_type="patient",
        resource_id=patient.id,
        patient_id=patient.id,
        actor_user_id=guardian.user_id,
        actor_role="guardian",
    )
    db.session.delete(patient)
    db.session.commit()
    return jsonify({"message": "Patient profile, medication records, voice samples, and memories deleted permanently."}), 200
