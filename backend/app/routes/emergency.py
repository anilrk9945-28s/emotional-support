from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from app.extensions import db
from app.models import Guardian, EmergencyContact, Patient
from app.services.security import (
    guardian_required,
    guardian_owns_patient,
    authorized_for_patient,
    get_current_user,
    get_guardian_patient_ids,
    validate_phone,
)
from app.services.notification_service import notify_patient_guardians
from app.services.audit import log_audit

emergency_bp = Blueprint("emergency", __name__, url_prefix="/api/emergency")


@emergency_bp.route("/contacts", methods=["GET"])
@jwt_required()
def list_contacts():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    patient_id = request.args.get("patient_id")

    if user.role == "guardian" and user.guardian_profile:
        pids = get_guardian_patient_ids(user.guardian_profile)
        if patient_id:
            if patient_id not in pids:
                return jsonify({"error": "Unauthorized"}), 403
            contacts = EmergencyContact.query.filter_by(patient_id=patient_id).order_by(EmergencyContact.priority_order.asc()).all()
        else:
            contacts = EmergencyContact.query.filter(EmergencyContact.patient_id.in_(pids)).order_by(EmergencyContact.priority_order.asc()).all() if pids else []
    elif user.role == "patient" and user.patient_profile:
        contacts = EmergencyContact.query.filter_by(patient_id=user.patient_profile.id).order_by(EmergencyContact.priority_order.asc()).all()
    else:
        return jsonify({"error": "Unauthorized"}), 403

    return jsonify({"contacts": [c.to_dict() for c in contacts]}), 200


@emergency_bp.route("/contacts", methods=["POST"])
@guardian_required
def create_contact(guardian: Guardian):
    data = request.get_json(silent=True) or {}
    patient = guardian_owns_patient(guardian, data.get("patient_id"))
    if not patient:
        return jsonify({"error": "Valid patient_id required."}), 404
    name = (data.get("name") or "").strip()
    phone = (data.get("phone_number") or "").strip()
    if not name or not validate_phone(phone):
        return jsonify({"error": "Contact name and valid phone number are required."}), 400

    contact = EmergencyContact(
        patient_id=patient.id,
        name=name,
        relationship=(data.get("relationship") or "Family").strip(),
        phone_number=phone,
        email=(data.get("email") or "").strip().lower() or None,
        priority_order=int(data.get("priority_order") or 1),
        notes=(data.get("notes") or "").strip() or None,
    )
    db.session.add(contact)
    log_audit(
        action="emergency_contact_added",
        resource_type="emergency_contact",
        resource_id=contact.id,
        patient_id=patient.id,
        actor_user_id=guardian.user_id,
        actor_role="guardian",
    )
    db.session.commit()
    return jsonify({"contact": contact.to_dict()}), 201


@emergency_bp.route("/contacts/<contact_id>", methods=["PUT", "PATCH"])
@guardian_required
def update_contact(guardian: Guardian, contact_id: str):
    c = EmergencyContact.query.get(contact_id)
    if not c or not guardian_owns_patient(guardian, c.patient_id):
        return jsonify({"error": "Contact not found or unauthorized."}), 404
    data = request.get_json(silent=True) or {}
    if "name" in data and data["name"].strip():
        c.name = data["name"].strip()
    if "phone_number" in data:
        if not validate_phone(data["phone_number"]):
            return jsonify({"error": "Invalid phone number."}), 400
        c.phone_number = data["phone_number"].strip()
    for field in ("relationship", "email", "notes"):
        if field in data:
            setattr(c, field, (data[field] or "").strip() or None)
    if "priority_order" in data:
        c.priority_order = int(data["priority_order"])
    db.session.commit()
    return jsonify({"contact": c.to_dict()}), 200


@emergency_bp.route("/contacts/<contact_id>", methods=["DELETE"])
@guardian_required
def delete_contact(guardian: Guardian, contact_id: str):
    c = EmergencyContact.query.get(contact_id)
    if not c or not guardian_owns_patient(guardian, c.patient_id):
        return jsonify({"error": "Contact not found or unauthorized."}), 404
    db.session.delete(c)
    db.session.commit()
    return jsonify({"message": "Emergency contact removed."}), 200


@emergency_bp.route("/sos", methods=["POST"])
@jwt_required()
def trigger_sos():
    data = request.get_json(silent=True) or {}
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401

    patient_id = data.get("patient_id") or (user.patient_profile.id if user.patient_profile else None)
    if not patient_id:
        return jsonify({"error": "patient_id required."}), 400
    ok, patient, _ = authorized_for_patient(patient_id)
    if not ok or not patient:
        return jsonify({"error": "Unauthorized"}), 403

    note = (data.get("message") or "Patient pressed the SOS assistance button in CareBridge AI.").strip()
    logs = notify_patient_guardians(
        patient=patient,
        alert_type="sos_alert",
        subject=f"URGENT: CareBridge AI SOS Alert – {patient.full_name}",
        body=(
            f"URGENT ASSISTANCE REQUEST\n\n"
            f"Patient: {patient.full_name}\n"
            f"Phone: {patient.mobile_number}\n"
            f"Message: {note}\n\n"
            "Please call your family member immediately or contact local emergency services (112 / 108 in India)."
        ),
    )
    log_audit(
        action="sos_triggered",
        resource_type="patient",
        resource_id=patient.id,
        patient_id=patient.id,
        actor_user_id=user.id,
        actor_role=user.role,
        metadata={"note": note, "alerts_created": len(logs)},
    )
    db.session.commit()

    return jsonify({
        "ok": True,
        "message": "SOS alert recorded and sent through all configured guardian channels.",
        "alerts": [l.to_dict() for l in logs],
        "emergency_numbers_india": {"national_emergency": "112", "ambulance": "108"},
        "contacts": [c.to_dict() for c in EmergencyContact.query.filter_by(patient_id=patient.id).order_by(EmergencyContact.priority_order.asc()).all()],
    }), 200
