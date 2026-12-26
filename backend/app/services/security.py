import base64
import hashlib
import hmac
import re
from functools import wraps
from flask import request, jsonify, current_app
from flask_jwt_extended import get_jwt_identity, get_jwt, verify_jwt_in_request
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from app.models import User, Guardian, Patient, GuardianPatientRelationship

ALLOWED_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".webm", ".aac", ".flac"}
ALLOWED_AUDIO_MIMES = {
    "audio/mpeg", "audio/mp3", "audio/wav", "audio/x-wav", "audio/wave",
    "audio/mp4", "audio/x-m4a", "audio/ogg", "audio/webm", "audio/aac", "audio/flac",
    "video/webm",  # MediaRecorder often tags webm audio blobs as video/webm
}
ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
ALLOWED_IMAGE_MIMES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
ALLOWED_VIDEO_EXTS = {".mp4", ".webm", ".mov"}
ALLOWED_VIDEO_MIMES = {"video/mp4", "video/webm", "video/quicktime"}

MAX_AUDIO_BYTES = 20 * 1024 * 1024
MAX_IMAGE_BYTES = 15 * 1024 * 1024
MAX_VIDEO_BYTES = 45 * 1024 * 1024

PHONE_RE = re.compile(r"^\+?[0-9\-\s()]{7,20}$")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def validate_phone(phone: str) -> bool:
    if not phone:
        return False
    digits = re.sub(r"\D", "", phone)
    return bool(PHONE_RE.match(phone.strip())) and 7 <= len(digits) <= 15


def normalize_e164_phone(phone: str, default_country_code: str = "+91") -> str:
    """Normalize 10-digit Indian numbers (e.g. 9538424599) to E.164 (+919538424599) for Twilio/MSG91."""
    raw = (phone or "").strip()
    if raw.startswith("+"):
        return "+" + re.sub(r"\D", "", raw)
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 10:
        return f"{default_country_code}{digits}"
    if len(digits) == 11 and digits.startswith("0"):
        return f"{default_country_code}{digits[1:]}"
    if len(digits) >= 11:
        return f"+{digits}"
    return raw


def validate_time_hhmm(value: str) -> bool:
    return bool(value and TIME_RE.match(value.strip()))


def validate_uploaded_file(file_storage, kind: str):
    """Validate uploaded file extension, MIME type, and size. Returns (ok, error_or_bytes, mime)."""
    if not file_storage or not file_storage.filename:
        return False, "No file selected.", None

    filename = file_storage.filename.strip()
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    mime = (file_storage.mimetype or "").lower().split(";")[0].strip()

    if kind == "audio":
        allowed_exts, allowed_mimes, max_bytes = ALLOWED_AUDIO_EXTS, ALLOWED_AUDIO_MIMES, MAX_AUDIO_BYTES
    elif kind == "image":
        allowed_exts, allowed_mimes, max_bytes = ALLOWED_IMAGE_EXTS, ALLOWED_IMAGE_MIMES, MAX_IMAGE_BYTES
    elif kind == "video":
        allowed_exts, allowed_mimes, max_bytes = ALLOWED_VIDEO_EXTS, ALLOWED_VIDEO_MIMES, MAX_VIDEO_BYTES
    else:
        return False, "Unsupported media kind.", None

    if ext not in allowed_exts:
        return False, f"File extension '{ext or 'none'}' is not allowed. Allowed: {', '.join(sorted(allowed_exts))}.", None
    if mime and mime not in allowed_mimes and mime != "application/octet-stream":
        return False, f"MIME type '{mime}' is not permitted for {kind} uploads.", None

    data = file_storage.read()
    if not data:
        return False, "Uploaded file is empty.", None
    if len(data) > max_bytes:
        return False, f"File exceeds maximum allowed size ({max_bytes // (1024 * 1024)} MB).", None

    return True, data, (mime or f"{kind}/octet-stream")


def get_current_user() -> User | None:
    user_id = get_jwt_identity()
    if not user_id:
        return None
    return User.query.get(user_id)


def get_current_guardian() -> Guardian | None:
    user = get_current_user()
    if not user or user.role != "guardian":
        return None
    return user.guardian_profile


def get_current_patient() -> Patient | None:
    user = get_current_user()
    if not user or user.role != "patient":
        return None
    return user.patient_profile


def guardian_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        claims = get_jwt()
        if claims.get("role") != "guardian":
            return jsonify({"error": "Guardian access required."}), 403
        guardian = get_current_guardian()
        if not guardian:
            return jsonify({"error": "Guardian profile not found."}), 403
        return fn(guardian, *args, **kwargs)

    return wrapper


def patient_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        claims = get_jwt()
        if claims.get("role") != "patient":
            return jsonify({"error": "Patient access required."}), 403
        patient = get_current_patient()
        if not patient:
            return jsonify({"error": "Patient profile not found."}), 403
        return fn(patient, *args, **kwargs)

    return wrapper


def authorized_for_patient(patient_id: str) -> tuple[bool, Patient | None, User | None]:
    """Check whether the current JWT user owns (guardian) or is (patient) the given patient_id."""
    user = get_current_user()
    if not user:
        return False, None, None
    patient = Patient.query.get(patient_id)
    if not patient:
        return False, None, user

    if user.role == "guardian" and user.guardian_profile:
        link = GuardianPatientRelationship.query.filter_by(
            guardian_id=user.guardian_profile.id, patient_id=patient.id
        ).first()
        return (link is not None), patient, user

    if user.role == "patient" and user.patient_profile:
        return (user.patient_profile.id == patient.id), patient, user

    return False, patient, user


def guardian_owns_patient(guardian: Guardian, patient_id: str) -> Patient | None:
    link = GuardianPatientRelationship.query.filter_by(
        guardian_id=guardian.id, patient_id=patient_id
    ).first()
    if not link:
        return None
    return Patient.query.get(patient_id)


def get_guardian_patient_ids(guardian: Guardian) -> list[str]:
    links = GuardianPatientRelationship.query.filter_by(guardian_id=guardian.id).all()
    return [l.patient_id for l in links]


# --- Signed short-lived media URLs (for IVR Twilio <Play> only) ---
def create_signed_media_token(resource_type: str, resource_id: str) -> str:
    s = URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="carebridge-media")
    return s.dumps({"t": resource_type, "id": resource_id})


def verify_signed_media_token(token: str, max_age_seconds: int = 300) -> dict | None:
    s = URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="carebridge-media")
    try:
        return s.loads(token, max_age=max_age_seconds)
    except (BadSignature, SignatureExpired):
        return None


# --- Signed action tokens for interactive Web Push buttons (strictly bound to event_id + patient_id) ---
def create_push_action_token(event_id: str, patient_id: str) -> str:
    s = URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="carebridge-push-action")
    return s.dumps({"event_id": event_id, "patient_id": patient_id})


def verify_push_action_token(token: str, max_age_seconds: int = 86400) -> dict | None:
    s = URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="carebridge-push-action")
    try:
        payload = s.loads(token, max_age=max_age_seconds)
        if not payload.get("event_id") or not payload.get("patient_id"):
            return None
        return payload
    except (BadSignature, SignatureExpired):
        return None


# --- Webhook signature verification ---
def verify_webhook_signature() -> bool:
    """Verify incoming telephony/SMS webhook signature.

    Accepts either:
    1. CareBridge generic HMAC-SHA256 header: X-CareBridge-Signature
       computed as hex(HMAC_SHA256(WEBHOOK_SIGNING_SECRET, raw_body))
    2. Twilio signature header: X-Twilio-Signature
       computed with TELEPHONY_WEBHOOK_AUTH_TOKEN per Twilio's spec.

    Always fails closed when secrets are configured; returns False if missing/invalid.
    """
    cb_secret = (current_app.config.get("WEBHOOK_SIGNING_SECRET") or "").strip()
    tw_token = (current_app.config.get("TELEPHONY_WEBHOOK_AUTH_TOKEN") or "").strip()

    cb_sig = request.headers.get("X-CareBridge-Signature", "").strip()
    if cb_secret and cb_sig:
        expected = hmac.new(
            cb_secret.encode("utf-8"),
            request.get_data(cache=True),
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, cb_sig)

    tw_sig = request.headers.get("X-Twilio-Signature", "").strip()
    if tw_token and tw_sig:
        url = request.url
        params = sorted(request.form.items())
        payload = url + "".join(f"{k}{v}" for k, v in params)
        digest = hmac.new(
            tw_token.encode("utf-8"), payload.encode("utf-8"), hashlib.sha1
        ).digest()
        expected = base64.b64encode(digest).decode("utf-8")
        return hmac.compare_digest(expected, tw_sig)

    # Reject if neither valid signature matched
    return False
