import re
from datetime import datetime, timezone
from flask import Blueprint, request, jsonify
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    jwt_required,
    get_jwt_identity,
    get_jwt,
)
from app.extensions import db, limiter
from app.models import User, Guardian, Patient, RevokedToken
from app.services.audit import log_audit
from app.services.security import validate_phone

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@auth_bp.route("/register/guardian", methods=["POST"])
@limiter.limit("15 per minute")
def register_guardian():
    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    phone = (data.get("phone") or "").strip()
    password = data.get("password") or ""
    confirm_password = data.get("confirm_password") or ""
    relationship = (data.get("relationship") or "Family Member").strip()
    terms_accepted = bool(data.get("terms_accepted"))

    if len(full_name) < 2:
        return jsonify({"error": "Full name is required (minimum 2 characters)."}), 400
    if not EMAIL_RE.match(email):
        return jsonify({"error": "A valid email address is required."}), 400
    if not validate_phone(phone):
        return jsonify({"error": "A valid phone number is required."}), 400
    if len(password) < 8:
        return jsonify({"error": "Password must be at least 8 characters long."}), 400
    if password != confirm_password:
        return jsonify({"error": "Passwords do not match."}), 400
    if not terms_accepted:
        return jsonify({"error": "You must accept the Terms and Privacy Policy to register."}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "An account with this email already exists."}), 409

    user = User(role="guardian", email=email, phone=phone)
    user.set_password(password)
    db.session.add(user)
    db.session.flush()

    guardian = Guardian(
        user_id=user.id,
        full_name=full_name,
        relationship_default=relationship,
        preferred_language=(data.get("preferred_language") or "en").strip().lower(),
        terms_accepted=True,
        terms_accepted_at=datetime.now(timezone.utc),
    )
    db.session.add(guardian)
    db.session.flush()

    log_audit(
        action="guardian_registered",
        resource_type="guardian",
        resource_id=guardian.id,
        actor_user_id=user.id,
        actor_role="guardian",
    )
    db.session.commit()

    access_token = create_access_token(
        identity=user.id, additional_claims={"role": "guardian", "guardian_id": guardian.id}
    )
    refresh_token = create_refresh_token(
        identity=user.id, additional_claims={"role": "guardian", "guardian_id": guardian.id}
    )
    return jsonify({
        "access_token": access_token,
        "refresh_token": refresh_token,
        "user": user.to_dict(),
        "guardian": guardian.to_dict(),
    }), 201


@auth_bp.route("/login", methods=["POST"])
@limiter.limit("20 per minute")
def login_guardian():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    user = User.query.filter_by(email=email, is_active=True).first()
    if not user or not user.check_password(password):
        return jsonify({"error": "Invalid email or password."}), 401

    user.last_login_at = datetime.now(timezone.utc)
    claims = {"role": user.role}
    profile = None
    if user.role == "guardian" and user.guardian_profile:
        claims["guardian_id"] = user.guardian_profile.id
        profile = user.guardian_profile.to_dict()
    elif user.role == "patient" and user.patient_profile:
        claims["patient_id"] = user.patient_profile.id
        profile = user.patient_profile.to_dict(include_sensitive=False)

    log_audit(
        action="user_login",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=user.id,
        actor_role=user.role,
    )
    db.session.commit()

    return jsonify({
        "access_token": create_access_token(identity=user.id, additional_claims=claims),
        "refresh_token": create_refresh_token(identity=user.id, additional_claims=claims),
        "user": user.to_dict(),
        "profile": profile,
    }), 200


@auth_bp.route("/login/patient", methods=["POST"])
@limiter.limit("20 per minute")
def login_patient():
    """No-email patient login using mobile number + guardian-issued 4-6 digit access PIN."""
    data = request.get_json(silent=True) or {}
    mobile = (data.get("mobile_number") or "").strip()
    pin = (data.get("access_pin") or "").strip()

    if not mobile or not pin:
        return jsonify({"error": "Mobile number and access PIN are required."}), 400

    digits = re.sub(r"\D", "", mobile)
    # Match either exact or trailing 10 digits for India/intl convenience
    candidates = Patient.query.filter_by(is_active=True).all()
    patient = None
    for p in candidates:
        p_digits = re.sub(r"\D", "", p.mobile_number or "")
        if p_digits == digits or (len(digits) >= 10 and p_digits.endswith(digits[-10:])):
            if p.check_access_pin(pin):
                patient = p
                break

    if not patient:
        return jsonify({"error": "Invalid mobile number or access PIN. Ask your family member for your PIN."}), 401

    if not patient.user_id:
        user = User(role="patient", email=None, phone=patient.mobile_number)
        user.set_password(pin + "_patient_internal_" + patient.id)
        db.session.add(user)
        db.session.flush()
        patient.user_id = user.id
    else:
        user = User.query.get(patient.user_id)

    user.last_login_at = datetime.now(timezone.utc)
    claims = {"role": "patient", "patient_id": patient.id}
    log_audit(
        action="patient_pin_login",
        resource_type="patient",
        resource_id=patient.id,
        patient_id=patient.id,
        actor_user_id=user.id,
        actor_role="patient",
    )
    db.session.commit()

    return jsonify({
        "access_token": create_access_token(identity=user.id, additional_claims=claims),
        "refresh_token": create_refresh_token(identity=user.id, additional_claims=claims),
        "user": user.to_dict(),
        "patient": patient.to_dict(include_sensitive=False),
    }), 200


@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    if not user or not user.is_active:
        return jsonify({"error": "Account not active."}), 401
    claims = {"role": user.role}
    if user.role == "guardian" and user.guardian_profile:
        claims["guardian_id"] = user.guardian_profile.id
    elif user.role == "patient" and user.patient_profile:
        claims["patient_id"] = user.patient_profile.id
    return jsonify({
        "access_token": create_access_token(identity=user.id, additional_claims=claims)
    }), 200


@auth_bp.route("/logout", methods=["POST"])
@jwt_required()
def logout():
    jti = get_jwt()["jti"]
    db.session.add(RevokedToken(jti=jti, token_type="access"))
    db.session.commit()
    return jsonify({"message": "Logged out successfully."}), 200


@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def me():
    user = User.query.get(get_jwt_identity())
    if not user:
        return jsonify({"error": "User not found."}), 404
    profile = None
    if user.role == "guardian" and user.guardian_profile:
        profile = user.guardian_profile.to_dict()
    elif user.role == "patient" and user.patient_profile:
        profile = user.patient_profile.to_dict(include_sensitive=False)
    return jsonify({"user": user.to_dict(), "profile": profile}), 200


@auth_bp.route("/account", methods=["DELETE"])
@jwt_required()
def delete_account():
    """Allow guardian to permanently delete their account and orphaned private media."""
    user = User.query.get(get_jwt_identity())
    if not user:
        return jsonify({"error": "User not found."}), 404
    if user.role != "guardian":
        return jsonify({"error": "Please ask your guardian to manage patient data deletion."}), 403
    data = request.get_json(silent=True) or {}
    if data.get("confirm") != "DELETE":
        return jsonify({"error": "Please send {\"confirm\": \"DELETE\"} to permanently delete your account."}), 400

    jti = get_jwt()["jti"]
    db.session.add(RevokedToken(jti=jti, token_type="access"))
    log_audit(
        action="guardian_account_deleted",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=user.id,
        actor_role="guardian",
    )
    db.session.delete(user)
    db.session.commit()
    return jsonify({"message": "Account and associated profile deleted permanently."}), 200
