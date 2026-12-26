import uuid
from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


def new_uuid():
    return str(uuid.uuid4())


class TimestampMixin:
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


# 1. users
class User(TimestampMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    role = db.Column(db.String(20), nullable=False, index=True)  # guardian | patient | admin
    email = db.Column(db.String(255), unique=True, nullable=True, index=True)  # null allowed for patients
    phone = db.Column(db.String(32), nullable=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    last_login_at = db.Column(db.DateTime(timezone=True), nullable=True)

    guardian_profile = db.relationship(
        "Guardian", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    patient_profile = db.relationship(
        "Patient", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )

    def set_password(self, raw_password: str):
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    def to_dict(self):
        return {
            "id": self.id,
            "role": self.role,
            "email": self.email,
            "phone": self.phone,
            "is_active": self.is_active,
            "last_login_at": self.last_login_at.isoformat() if self.last_login_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# Token revocation blocklist for JWT logout / rotation
class RevokedToken(db.Model):
    __tablename__ = "revoked_tokens"

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    jti = db.Column(db.String(64), unique=True, nullable=False, index=True)
    token_type = db.Column(db.String(16), nullable=False, default="access")
    revoked_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)


# 2. guardians
class Guardian(TimestampMixin, db.Model):
    __tablename__ = "guardians"

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    user_id = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    full_name = db.Column(db.String(160), nullable=False)
    relationship_default = db.Column(db.String(60), nullable=True)
    preferred_language = db.Column(db.String(10), default="en", nullable=False)
    notify_sms = db.Column(db.Boolean, default=True, nullable=False)
    notify_email = db.Column(db.Boolean, default=True, nullable=False)
    notify_dashboard = db.Column(db.Boolean, default=True, nullable=False)
    terms_accepted = db.Column(db.Boolean, default=False, nullable=False)
    terms_accepted_at = db.Column(db.DateTime(timezone=True), nullable=True)

    user = db.relationship("User", back_populates="guardian_profile")
    patient_links = db.relationship(
        "GuardianPatientRelationship", back_populates="guardian", cascade="all, delete-orphan"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "full_name": self.full_name,
            "email": self.user.email if self.user else None,
            "phone": self.user.phone if self.user else None,
            "relationship_default": self.relationship_default,
            "preferred_language": self.preferred_language,
            "notify_sms": self.notify_sms,
            "notify_email": self.notify_email,
            "notify_dashboard": self.notify_dashboard,
            "terms_accepted": self.terms_accepted,
            "terms_accepted_at": self.terms_accepted_at.isoformat() if self.terms_accepted_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# 3. patients
class Patient(TimestampMixin, db.Model):
    __tablename__ = "patients"

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    user_id = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True)
    full_name = db.Column(db.String(160), nullable=False)
    affectionate_name = db.Column(db.String(80), nullable=True)  # e.g., Amma, Appa, Ajji, Dadaji
    age = db.Column(db.Integer, nullable=True)
    date_of_birth = db.Column(db.Date, nullable=True)
    mobile_number = db.Column(db.String(32), nullable=False, index=True)
    email = db.Column(db.String(255), nullable=True)  # optional
    preferred_language = db.Column(db.String(10), default="en", nullable=False)  # kn, en, hi, ta, te
    device_type = db.Column(db.String(20), default="keypad", nullable=False)  # smartphone | keypad
    relationship_with_guardian = db.Column(db.String(60), nullable=True)
    emergency_contact_name = db.Column(db.String(160), nullable=True)
    emergency_contact_number = db.Column(db.String(32), nullable=True)
    communication_preference = db.Column(db.String(40), default="voice_call", nullable=False)  # voice_call | sms | app | both
    reminder_delivery_preference = db.Column(db.String(40), default="ivr_and_sms", nullable=False)
    emotional_tone = db.Column(db.String(20), default="loving", nullable=False)  # loving | caring | encouraging | calm | cheerful
    timezone = db.Column(db.String(64), default="Asia/Kolkata", nullable=False)
    accessibility_preferences = db.Column(db.JSON, default=dict, nullable=False)
    consent_status = db.Column(db.String(30), default="pending", nullable=False)  # granted | pending | revoked
    consent_method = db.Column(db.String(60), nullable=True)  # written | verbal_recorded | in_app | sms_otp
    consent_recorded_at = db.Column(db.DateTime(timezone=True), nullable=True)
    consent_notes = db.Column(db.Text, nullable=True)
    # Escalation rules
    response_wait_minutes = db.Column(db.Integer, default=15, nullable=False)
    followup_wait_minutes = db.Column(db.Integer, default=15, nullable=False)
    send_followup_reminder = db.Column(db.Boolean, default=True, nullable=False)
    max_retries = db.Column(db.Integer, default=2, nullable=False)
    # Optional simple 4-6 digit PIN for smartphone patient portal login (no email needed!)
    access_pin_hash = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    user = db.relationship("User", back_populates="patient_profile")
    guardian_links = db.relationship(
        "GuardianPatientRelationship", back_populates="patient", cascade="all, delete-orphan"
    )
    medications = db.relationship("Medication", back_populates="patient", cascade="all, delete-orphan")
    events = db.relationship("MedicationEvent", back_populates="patient", cascade="all, delete-orphan")
    emergency_contacts = db.relationship("EmergencyContact", back_populates="patient", cascade="all, delete-orphan")
    memories = db.relationship("FamilyMemory", back_populates="patient", cascade="all, delete-orphan")
    memory_videos = db.relationship("MemoryVideo", back_populates="patient", cascade="all, delete-orphan")
    voice_models = db.relationship("VoiceModel", back_populates="patient", cascade="all, delete-orphan")
    voice_samples = db.relationship("VoiceSample", back_populates="patient", cascade="all, delete-orphan")
    push_subscriptions = db.relationship("PushSubscription", back_populates="patient", cascade="all, delete-orphan")

    def set_access_pin(self, pin: str):
        self.access_pin_hash = generate_password_hash(pin)

    def check_access_pin(self, pin: str) -> bool:
        if not self.access_pin_hash:
            return False
        return check_password_hash(self.access_pin_hash, pin)

    def to_dict(self, include_sensitive=True):
        data = {
            "id": self.id,
            "user_id": self.user_id,
            "full_name": self.full_name,
            "affectionate_name": self.affectionate_name or self.full_name.split()[0],
            "age": self.age,
            "date_of_birth": self.date_of_birth.isoformat() if self.date_of_birth else None,
            "mobile_number": self.mobile_number,
            "email": self.email,
            "preferred_language": self.preferred_language,
            "device_type": self.device_type,
            "relationship_with_guardian": self.relationship_with_guardian,
            "emergency_contact_name": self.emergency_contact_name,
            "emergency_contact_number": self.emergency_contact_number,
            "communication_preference": self.communication_preference,
            "reminder_delivery_preference": self.reminder_delivery_preference,
            "emotional_tone": self.emotional_tone,
            "timezone": self.timezone,
            "accessibility_preferences": self.accessibility_preferences or {},
            "consent_status": self.consent_status,
            "consent_method": self.consent_method,
            "consent_recorded_at": self.consent_recorded_at.isoformat() if self.consent_recorded_at else None,
            "consent_notes": self.consent_notes,
            "response_wait_minutes": self.response_wait_minutes,
            "followup_wait_minutes": self.followup_wait_minutes,
            "send_followup_reminder": self.send_followup_reminder,
            "max_retries": self.max_retries,
            "has_access_pin": bool(self.access_pin_hash),
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if not include_sensitive:
            data.pop("consent_notes", None)
        return data


# 4. guardian_patient_relationships
class GuardianPatientRelationship(TimestampMixin, db.Model):
    __tablename__ = "guardian_patient_relationships"
    __table_args__ = (
        db.UniqueConstraint("guardian_id", "patient_id", name="uq_guardian_patient"),
    )

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    guardian_id = db.Column(db.String(36), db.ForeignKey("guardians.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id = db.Column(db.String(36), db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    relationship_label = db.Column(db.String(60), nullable=False, default="Family Member")
    is_primary = db.Column(db.Boolean, default=True, nullable=False)
    can_edit_medications = db.Column(db.Boolean, default=True, nullable=False)
    can_manage_voice = db.Column(db.Boolean, default=True, nullable=False)
    can_receive_alerts = db.Column(db.Boolean, default=True, nullable=False)

    guardian = db.relationship("Guardian", back_populates="patient_links")
    patient = db.relationship("Patient", back_populates="guardian_links")


# 5. medications
class Medication(TimestampMixin, db.Model):
    __tablename__ = "medications"

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    patient_id = db.Column(db.String(36), db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by_guardian_id = db.Column(db.String(36), db.ForeignKey("guardians.id", ondelete="SET NULL"), nullable=True)
    medicine_name = db.Column(db.String(160), nullable=False)
    dosage = db.Column(db.String(100), nullable=False)
    instructions = db.Column(db.Text, nullable=True)  # entered by guardian only
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=True)
    frequency = db.Column(db.String(40), default="daily", nullable=False)  # daily | weekdays | alternate_days | weekly | custom
    reminders_per_day = db.Column(db.Integer, default=1, nullable=False)
    notes = db.Column(db.Text, nullable=True)
    clinician_name = db.Column(db.String(160), nullable=True)
    clinician_contact = db.Column(db.String(100), nullable=True)
    status = db.Column(db.String(20), default="active", nullable=False, index=True)  # active | paused | deactivated

    patient = db.relationship("Patient", back_populates="medications")
    schedules = db.relationship("MedicationSchedule", back_populates="medication", cascade="all, delete-orphan")
    events = db.relationship("MedicationEvent", back_populates="medication", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "patient_id": self.patient_id,
            "patient_name": self.patient.full_name if self.patient else None,
            "medicine_name": self.medicine_name,
            "dosage": self.dosage,
            "instructions": self.instructions,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "end_date": self.end_date.isoformat() if self.end_date else None,
            "frequency": self.frequency,
            "reminders_per_day": self.reminders_per_day,
            "notes": self.notes,
            "clinician_name": self.clinician_name,
            "clinician_contact": self.clinician_contact,
            "status": self.status,
            "schedules": [s.to_dict() for s in self.schedules],
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# 6. medication_schedules
class MedicationSchedule(TimestampMixin, db.Model):
    __tablename__ = "medication_schedules"
    __table_args__ = (
        db.UniqueConstraint("medication_id", "reminder_time", "slot_label", name="uq_med_time_slot"),
    )

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    medication_id = db.Column(db.String(36), db.ForeignKey("medications.id", ondelete="CASCADE"), nullable=False, index=True)
    slot_label = db.Column(db.String(30), default="morning", nullable=False)  # morning | afternoon | evening | night | custom
    reminder_time = db.Column(db.String(5), nullable=False)  # "HH:MM" in patient's local timezone
    days_of_week = db.Column(db.JSON, default=lambda: [0, 1, 2, 3, 4, 5, 6], nullable=False)  # 0=Mon..6=Sun
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    medication = db.relationship("Medication", back_populates="schedules")
    events = db.relationship("MedicationEvent", back_populates="schedule", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "medication_id": self.medication_id,
            "slot_label": self.slot_label,
            "reminder_time": self.reminder_time,
            "days_of_week": self.days_of_week,
            "is_active": self.is_active,
        }


# 7. medication_events
class MedicationEvent(TimestampMixin, db.Model):
    __tablename__ = "medication_events"
    __table_args__ = (
        # Prevents duplicate reminder events for the same schedule & timestamp
        db.UniqueConstraint("schedule_id", "scheduled_for_utc", name="uq_event_schedule_time"),
        db.Index("ix_events_patient_scheduled", "patient_id", "scheduled_for_utc"),
    )

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    patient_id = db.Column(db.String(36), db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    medication_id = db.Column(db.String(36), db.ForeignKey("medications.id", ondelete="CASCADE"), nullable=False, index=True)
    schedule_id = db.Column(db.String(36), db.ForeignKey("medication_schedules.id", ondelete="CASCADE"), nullable=False, index=True)
    slot_label = db.Column(db.String(30), nullable=False, default="custom")
    scheduled_for_utc = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    scheduled_local_date = db.Column(db.String(10), nullable=False, index=True)  # YYYY-MM-DD
    scheduled_local_time = db.Column(db.String(5), nullable=False)  # HH:MM
    notification_sent_at = db.Column(db.DateTime(timezone=True), nullable=True)
    followup_sent_at = db.Column(db.DateTime(timezone=True), nullable=True)
    delivered_at = db.Column(db.DateTime(timezone=True), nullable=True)
    response_received_at = db.Column(db.DateTime(timezone=True), nullable=True)
    response_channel = db.Column(db.String(30), nullable=True)  # smartphone_web | ivr_dtmf | sms | guardian_manual
    # Status values:
    # scheduled | sent | delivered | acknowledged_taken | reported_not_taken | deferred | no_response | failed_delivery
    status = db.Column(db.String(30), default="scheduled", nullable=False, index=True)
    retry_count = db.Column(db.Integer, default=0, nullable=False)
    deferred_until_utc = db.Column(db.DateTime(timezone=True), nullable=True)
    reminder_message_id = db.Column(db.String(36), db.ForeignKey("reminder_messages.id", ondelete="SET NULL"), nullable=True)
    generated_audio_id = db.Column(db.String(36), db.ForeignKey("generated_audio.id", ondelete="SET NULL"), nullable=True)
    voice_sample_id = db.Column(db.String(36), db.ForeignKey("voice_samples.id", ondelete="SET NULL"), nullable=True)
    delivery_detail = db.Column(db.Text, nullable=True)  # honest provider error / dev-mode note
    guardian_alerted_no_response = db.Column(db.Boolean, default=False, nullable=False)
    guardian_alerted_not_taken = db.Column(db.Boolean, default=False, nullable=False)
    memory_video_id = db.Column(db.String(36), db.ForeignKey("memory_videos.id", ondelete="SET NULL"), nullable=True)

    patient = db.relationship("Patient", back_populates="events")
    medication = db.relationship("Medication", back_populates="events")
    schedule = db.relationship("MedicationSchedule", back_populates="events")
    responses = db.relationship("PatientResponse", back_populates="event", cascade="all, delete-orphan")
    reminder_message = db.relationship("ReminderMessage", foreign_keys=[reminder_message_id])
    generated_audio = db.relationship("GeneratedAudio", foreign_keys=[generated_audio_id])
    voice_sample = db.relationship("VoiceSample", foreign_keys=[voice_sample_id])

    def to_dict(self):
        return {
            "id": self.id,
            "patient_id": self.patient_id,
            "patient_name": self.patient.full_name if self.patient else None,
            "medication_id": self.medication_id,
            "medicine_name": self.medication.medicine_name if self.medication else None,
            "dosage": self.medication.dosage if self.medication else None,
            "instructions": self.medication.instructions if self.medication else None,
            "schedule_id": self.schedule_id,
            "slot_label": self.slot_label,
            "scheduled_for_utc": self.scheduled_for_utc.isoformat() if self.scheduled_for_utc else None,
            "scheduled_local_date": self.scheduled_local_date,
            "scheduled_local_time": self.scheduled_local_time,
            "notification_sent_at": self.notification_sent_at.isoformat() if self.notification_sent_at else None,
            "followup_sent_at": self.followup_sent_at.isoformat() if self.followup_sent_at else None,
            "delivered_at": self.delivered_at.isoformat() if self.delivered_at else None,
            "response_received_at": self.response_received_at.isoformat() if self.response_received_at else None,
            "response_channel": self.response_channel,
            "status": self.status,
            "retry_count": self.retry_count,
            "deferred_until_utc": self.deferred_until_utc.isoformat() if self.deferred_until_utc else None,
            "reminder_text": self.reminder_message.message_text if self.reminder_message else None,
            "reminder_language": self.reminder_message.language if self.reminder_message else None,
            "generated_audio_id": self.generated_audio_id,
            "audio_available": bool(self.generated_audio and self.generated_audio.status == "ready"),
            "voice_sample_id": self.voice_sample_id,
            "voice_sample_available": bool(
                self.voice_sample
                and self.voice_sample.consent
                and self.voice_sample.consent.status == "active"
            ),
            "voice_sample_speaker": self.voice_sample.speaker_name if self.voice_sample else None,
            "delivery_detail": self.delivery_detail,
            "memory_video_id": self.memory_video_id,
            "is_patient_reported": True,
        }


# 8. voice_samples
class VoiceSample(TimestampMixin, db.Model):
    __tablename__ = "voice_samples"

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    guardian_id = db.Column(db.String(36), db.ForeignKey("guardians.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id = db.Column(db.String(36), db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    speaker_name = db.Column(db.String(160), nullable=False)
    speaker_relationship = db.Column(db.String(60), nullable=False)
    language = db.Column(db.String(10), default="en", nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    storage_key = db.Column(db.String(512), nullable=False)
    mime_type = db.Column(db.String(80), nullable=False)
    file_size_bytes = db.Column(db.Integer, nullable=False)
    duration_seconds = db.Column(db.Float, nullable=True)
    consent_id = db.Column(db.String(36), db.ForeignKey("voice_consents.id", ondelete="SET NULL"), nullable=True)
    validation_status = db.Column(db.String(20), default="valid", nullable=False)  # valid | rejected
    is_default_note = db.Column(db.Boolean, default=False, nullable=False)

    patient = db.relationship("Patient", back_populates="voice_samples")
    consent = db.relationship("VoiceConsent", foreign_keys=[consent_id])

    def to_dict(self):
        return {
            "id": self.id,
            "guardian_id": self.guardian_id,
            "patient_id": self.patient_id,
            "speaker_name": self.speaker_name,
            "speaker_relationship": self.speaker_relationship,
            "language": self.language,
            "original_filename": self.original_filename,
            "mime_type": self.mime_type,
            "file_size_bytes": self.file_size_bytes,
            "duration_seconds": self.duration_seconds,
            "consent_id": self.consent_id,
            "consent_status": self.consent.status if self.consent else "missing",
            "validation_status": self.validation_status,
            "is_default_note": bool(self.is_default_note),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# 9. voice_consents
class VoiceConsent(TimestampMixin, db.Model):
    __tablename__ = "voice_consents"

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    guardian_id = db.Column(db.String(36), db.ForeignKey("guardians.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id = db.Column(db.String(36), db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    speaker_name = db.Column(db.String(160), nullable=False)
    speaker_contact = db.Column(db.String(100), nullable=True)
    authorization_statement = db.Column(db.Text, nullable=False)
    consent_method = db.Column(db.String(40), nullable=False, default="in_app_declaration")
    is_authorized = db.Column(db.Boolean, default=True, nullable=False)
    status = db.Column(db.String(20), default="active", nullable=False, index=True)  # active | revoked
    granted_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    revoked_at = db.Column(db.DateTime(timezone=True), nullable=True)
    revocation_reason = db.Column(db.Text, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "guardian_id": self.guardian_id,
            "patient_id": self.patient_id,
            "speaker_name": self.speaker_name,
            "speaker_contact": self.speaker_contact,
            "authorization_statement": self.authorization_statement,
            "consent_method": self.consent_method,
            "is_authorized": self.is_authorized,
            "status": self.status,
            "granted_at": self.granted_at.isoformat() if self.granted_at else None,
            "revoked_at": self.revoked_at.isoformat() if self.revoked_at else None,
            "revocation_reason": self.revocation_reason,
        }


# 10. voice_models
class VoiceModel(TimestampMixin, db.Model):
    __tablename__ = "voice_models"

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    guardian_id = db.Column(db.String(36), db.ForeignKey("guardians.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id = db.Column(db.String(36), db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    consent_id = db.Column(db.String(36), db.ForeignKey("voice_consents.id", ondelete="SET NULL"), nullable=True)
    display_name = db.Column(db.String(160), nullable=False)
    provider = db.Column(db.String(40), nullable=False)
    provider_voice_id = db.Column(db.String(255), nullable=True)
    language = db.Column(db.String(10), default="en", nullable=False)
    is_default = db.Column(db.Boolean, default=False, nullable=False)
    # pending | ready | unconfigured | failed | revoked
    status = db.Column(db.String(30), default="pending", nullable=False)
    status_message = db.Column(db.Text, nullable=True)
    is_ai_generated_disclosure = db.Column(db.Boolean, default=True, nullable=False)

    patient = db.relationship("Patient", back_populates="voice_models")
    consent = db.relationship("VoiceConsent", foreign_keys=[consent_id])

    def to_dict(self):
        return {
            "id": self.id,
            "guardian_id": self.guardian_id,
            "patient_id": self.patient_id,
            "consent_id": self.consent_id,
            "consent_status": self.consent.status if self.consent else "missing",
            "display_name": self.display_name,
            "provider": self.provider,
            "has_provider_voice_id": bool(self.provider_voice_id),
            "language": self.language,
            "is_default": self.is_default,
            "status": self.status,
            "status_message": self.status_message,
            "is_ai_generated": True,
            "disclosure": "AI-generated synthesized voice based on authorized family recording. Not guaranteed 100% identical.",
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# 11. reminder_messages
class ReminderMessage(TimestampMixin, db.Model):
    __tablename__ = "reminder_messages"

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    patient_id = db.Column(db.String(36), db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    medication_id = db.Column(db.String(36), db.ForeignKey("medications.id", ondelete="SET NULL"), nullable=True)
    language = db.Column(db.String(10), nullable=False)
    slot_label = db.Column(db.String(30), nullable=False)
    emotional_tone = db.Column(db.String(20), nullable=False)
    template_key = db.Column(db.String(80), nullable=False)
    message_text = db.Column(db.Text, nullable=False)
    sms_text = db.Column(db.Text, nullable=True)
    ivr_script = db.Column(db.Text, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "patient_id": self.patient_id,
            "language": self.language,
            "slot_label": self.slot_label,
            "emotional_tone": self.emotional_tone,
            "template_key": self.template_key,
            "message_text": self.message_text,
            "sms_text": self.sms_text,
            "ivr_script": self.ivr_script,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# 12. generated_audio
class GeneratedAudio(TimestampMixin, db.Model):
    __tablename__ = "generated_audio"

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    patient_id = db.Column(db.String(36), db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    voice_model_id = db.Column(db.String(36), db.ForeignKey("voice_models.id", ondelete="SET NULL"), nullable=True)
    reminder_message_id = db.Column(db.String(36), db.ForeignKey("reminder_messages.id", ondelete="SET NULL"), nullable=True)
    language = db.Column(db.String(10), nullable=False)
    provider = db.Column(db.String(40), nullable=False)
    storage_key = db.Column(db.String(512), nullable=True)
    mime_type = db.Column(db.String(80), default="audio/mpeg", nullable=False)
    file_size_bytes = db.Column(db.Integer, nullable=True)
    # ready | unconfigured | failed
    status = db.Column(db.String(30), default="unconfigured", nullable=False)
    status_message = db.Column(db.Text, nullable=True)
    is_test_preview = db.Column(db.Boolean, default=False, nullable=False)
    is_ai_generated = db.Column(db.Boolean, default=True, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "patient_id": self.patient_id,
            "voice_model_id": self.voice_model_id,
            "reminder_message_id": self.reminder_message_id,
            "language": self.language,
            "provider": self.provider,
            "mime_type": self.mime_type,
            "file_size_bytes": self.file_size_bytes,
            "status": self.status,
            "status_message": self.status_message,
            "is_test_preview": self.is_test_preview,
            "is_ai_generated": True,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# 13. notification_logs
class NotificationLog(TimestampMixin, db.Model):
    __tablename__ = "notification_logs"

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    guardian_id = db.Column(db.String(36), db.ForeignKey("guardians.id", ondelete="CASCADE"), nullable=True, index=True)
    patient_id = db.Column(db.String(36), db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=True, index=True)
    event_id = db.Column(db.String(36), db.ForeignKey("medication_events.id", ondelete="SET NULL"), nullable=True, index=True)
    alert_type = db.Column(db.String(50), nullable=False)  # no_response | reported_not_taken | repeated_no_response | call_failure | sos_alert | reminder_sms | system
    channel = db.Column(db.String(20), nullable=False)  # dashboard | sms | email | ivr
    recipient = db.Column(db.String(255), nullable=True)
    subject = db.Column(db.String(255), nullable=False)
    body = db.Column(db.Text, nullable=False)
    dedupe_key = db.Column(db.String(160), unique=True, nullable=True, index=True)
    # queued | sent | delivered | failed | unconfigured
    status = db.Column(db.String(30), default="queued", nullable=False, index=True)
    provider = db.Column(db.String(40), nullable=True)
    provider_message_id = db.Column(db.String(255), nullable=True)
    error_message = db.Column(db.Text, nullable=True)
    retry_count = db.Column(db.Integer, default=0, nullable=False)
    is_read = db.Column(db.Boolean, default=False, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "guardian_id": self.guardian_id,
            "patient_id": self.patient_id,
            "event_id": self.event_id,
            "alert_type": self.alert_type,
            "channel": self.channel,
            "recipient": self.recipient,
            "subject": self.subject,
            "body": self.body,
            "status": self.status,
            "provider": self.provider,
            "provider_message_id": self.provider_message_id,
            "error_message": self.error_message,
            "retry_count": self.retry_count,
            "is_read": self.is_read,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# 14. telephony_call_logs
class TelephonyCallLog(TimestampMixin, db.Model):
    __tablename__ = "telephony_call_logs"

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    patient_id = db.Column(db.String(36), db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    event_id = db.Column(db.String(36), db.ForeignKey("medication_events.id", ondelete="SET NULL"), nullable=True, index=True)
    direction = db.Column(db.String(16), default="outbound", nullable=False)
    to_number = db.Column(db.String(32), nullable=False)
    from_number = db.Column(db.String(32), nullable=True)
    provider = db.Column(db.String(40), nullable=False)
    provider_call_sid = db.Column(db.String(160), nullable=True, unique=True, index=True)
    # unconfigured | initiated | ringing | answered | completed | no-answer | busy | failed
    status = db.Column(db.String(30), default="unconfigured", nullable=False)
    dtmf_digit = db.Column(db.String(10), nullable=True)
    duration_seconds = db.Column(db.Integer, nullable=True)
    error_message = db.Column(db.Text, nullable=True)
    raw_callback_summary = db.Column(db.JSON, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "patient_id": self.patient_id,
            "event_id": self.event_id,
            "direction": self.direction,
            "to_number": self.to_number,
            "from_number": self.from_number,
            "provider": self.provider,
            "provider_call_sid": self.provider_call_sid,
            "status": self.status,
            "dtmf_digit": self.dtmf_digit,
            "duration_seconds": self.duration_seconds,
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# 15. patient_responses
class PatientResponse(TimestampMixin, db.Model):
    __tablename__ = "patient_responses"

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    event_id = db.Column(db.String(36), db.ForeignKey("medication_events.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id = db.Column(db.String(36), db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    response_type = db.Column(db.String(30), nullable=False)  # taken | not_taken | remind_later
    channel = db.Column(db.String(30), nullable=False)  # smartphone_web | ivr_dtmf | sms | guardian_manual
    raw_input = db.Column(db.String(80), nullable=True)  # e.g., DTMF "1", SMS "TAKEN"
    defer_minutes = db.Column(db.Integer, nullable=True)
    notes = db.Column(db.Text, nullable=True)

    event = db.relationship("MedicationEvent", back_populates="responses")

    def to_dict(self):
        return {
            "id": self.id,
            "event_id": self.event_id,
            "patient_id": self.patient_id,
            "response_type": self.response_type,
            "channel": self.channel,
            "raw_input": self.raw_input,
            "defer_minutes": self.defer_minutes,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# 16. family_memories
class FamilyMemory(TimestampMixin, db.Model):
    __tablename__ = "family_memories"

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    patient_id = db.Column(db.String(36), db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    uploaded_by_guardian_id = db.Column(db.String(36), db.ForeignKey("guardians.id", ondelete="SET NULL"), nullable=True)
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=True)
    category = db.Column(db.String(40), default="family_photo", nullable=False)  # childhood | family_photo | celebration | old_video | message | special_occasion
    media_type = db.Column(db.String(20), nullable=False)  # image | video | text
    storage_key = db.Column(db.String(512), nullable=True)
    original_filename = db.Column(db.String(255), nullable=True)
    mime_type = db.Column(db.String(80), nullable=True)
    file_size_bytes = db.Column(db.Integer, nullable=True)
    emotional_message = db.Column(db.Text, nullable=True)
    language = db.Column(db.String(10), default="en", nullable=False)
    consent_confirmed = db.Column(db.Boolean, default=False, nullable=False)
    approved_for_video = db.Column(db.Boolean, default=True, nullable=False)

    patient = db.relationship("Patient", back_populates="memories")

    def to_dict(self):
        return {
            "id": self.id,
            "patient_id": self.patient_id,
            "title": self.title,
            "description": self.description,
            "category": self.category,
            "media_type": self.media_type,
            "has_media": bool(self.storage_key),
            "original_filename": self.original_filename,
            "mime_type": self.mime_type,
            "file_size_bytes": self.file_size_bytes,
            "emotional_message": self.emotional_message,
            "language": self.language,
            "consent_confirmed": self.consent_confirmed,
            "approved_for_video": self.approved_for_video,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# 17. memory_videos
class MemoryVideo(TimestampMixin, db.Model):
    __tablename__ = "memory_videos"

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    patient_id = db.Column(db.String(36), db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by_guardian_id = db.Column(db.String(36), db.ForeignKey("guardians.id", ondelete="SET NULL"), nullable=True)
    title = db.Column(db.String(160), nullable=False)
    narration_text = db.Column(db.Text, nullable=False)
    subtitles = db.Column(db.JSON, default=list, nullable=False)
    language = db.Column(db.String(10), default="en", nullable=False)
    memory_ids = db.Column(db.JSON, default=list, nullable=False)  # approved family memory IDs
    voice_model_id = db.Column(db.String(36), db.ForeignKey("voice_models.id", ondelete="SET NULL"), nullable=True)
    narration_audio_id = db.Column(db.String(36), db.ForeignKey("generated_audio.id", ondelete="SET NULL"), nullable=True)
    provider = db.Column(db.String(40), default="local_slideshow", nullable=False)
    # queued | generating | ready | storyboard_ready | failed | unconfigured
    status = db.Column(db.String(30), default="queued", nullable=False, index=True)
    status_message = db.Column(db.Text, nullable=True)
    storage_key = db.Column(db.String(512), nullable=True)
    mime_type = db.Column(db.String(80), nullable=True)
    duration_seconds = db.Column(db.Float, nullable=True)
    background_music_license = db.Column(db.String(160), default="None (silent / royalty-free optional)", nullable=True)
    play_count = db.Column(db.Integer, default=0, nullable=False)
    last_played_at = db.Column(db.DateTime(timezone=True), nullable=True)
    is_ai_generated = db.Column(db.Boolean, default=True, nullable=False)

    patient = db.relationship("Patient", back_populates="memory_videos")

    def to_dict(self):
        return {
            "id": self.id,
            "patient_id": self.patient_id,
            "title": self.title,
            "narration_text": self.narration_text,
            "subtitles": self.subtitles or [],
            "language": self.language,
            "memory_ids": self.memory_ids or [],
            "voice_model_id": self.voice_model_id,
            "narration_audio_id": self.narration_audio_id,
            "provider": self.provider,
            "status": self.status,
            "status_message": self.status_message,
            "has_video_file": bool(self.storage_key),
            "mime_type": self.mime_type,
            "duration_seconds": self.duration_seconds,
            "background_music_license": self.background_music_license,
            "play_count": self.play_count,
            "last_played_at": self.last_played_at.isoformat() if self.last_played_at else None,
            "is_ai_generated": True,
            "disclosure": "AI-generated memory compilation built exclusively from family-approved media and messages.",
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# 18. emergency_contacts
class EmergencyContact(TimestampMixin, db.Model):
    __tablename__ = "emergency_contacts"

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    patient_id = db.Column(db.String(36), db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(160), nullable=False)
    relationship = db.Column(db.String(60), nullable=False)
    phone_number = db.Column(db.String(32), nullable=False)
    email = db.Column(db.String(255), nullable=True)
    priority_order = db.Column(db.Integer, default=1, nullable=False)
    notes = db.Column(db.Text, nullable=True)

    patient = db.relationship("Patient", back_populates="emergency_contacts")

    def to_dict(self):
        return {
            "id": self.id,
            "patient_id": self.patient_id,
            "name": self.name,
            "relationship": self.relationship,
            "phone_number": self.phone_number,
            "email": self.email,
            "priority_order": self.priority_order,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# 20. push_subscriptions (strictly bound to patient accounts, supports multiple devices per patient)
class PushSubscription(TimestampMixin, db.Model):
    __tablename__ = "push_subscriptions"

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    patient_id = db.Column(db.String(36), db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    endpoint = db.Column(db.Text, nullable=False, unique=True)
    p256dh = db.Column(db.String(255), nullable=False)
    auth = db.Column(db.String(255), nullable=False)
    user_agent = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False, index=True)
    last_success_at = db.Column(db.DateTime(timezone=True), nullable=True)
    last_error = db.Column(db.Text, nullable=True)

    patient = db.relationship("Patient", back_populates="push_subscriptions")

    def to_subscription_info(self) -> dict:
        return {
            "endpoint": self.endpoint,
            "keys": {"p256dh": self.p256dh, "auth": self.auth},
        }

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "patient_id": self.patient_id,
            "user_agent": self.user_agent,
            "is_active": self.is_active,
            "last_success_at": self.last_success_at.isoformat() if self.last_success_at else None,
            "last_error": self.last_error,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# 21. medication_response_monitors (DB-backed restart-safe 15m -> push -> 10m -> UNCONFIRMED workflow)
class MedicationResponseMonitor(TimestampMixin, db.Model):
    __tablename__ = "medication_response_monitors"

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    event_id = db.Column(
        db.String(36),
        db.ForeignKey("medication_events.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    patient_id = db.Column(
        db.String(36),
        db.ForeignKey("patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # awaiting_initial | awaiting_followup | paused_deferred | cancelled_responded | expired_unconfirmed
    state = db.Column(db.String(32), default="awaiting_initial", nullable=False, index=True)
    cycle_number = db.Column(db.Integer, default=1, nullable=False)
    reminder_triggered_at = db.Column(db.DateTime(timezone=True), nullable=False)
    initial_deadline_utc = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    followup_sent_at = db.Column(db.DateTime(timezone=True), nullable=True)
    followup_deadline_utc = db.Column(db.DateTime(timezone=True), nullable=True, index=True)
    resolved_at = db.Column(db.DateTime(timezone=True), nullable=True)
    guardian_notified_unconfirmed = db.Column(db.Boolean, default=False, nullable=False)
    last_note = db.Column(db.Text, nullable=True)

    event = db.relationship("MedicationEvent", backref=db.backref("response_monitor", uselist=False, cascade="all, delete-orphan"))

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "event_id": self.event_id,
            "patient_id": self.patient_id,
            "state": self.state,
            "cycle_number": self.cycle_number,
            "reminder_triggered_at": self.reminder_triggered_at.isoformat() if self.reminder_triggered_at else None,
            "initial_deadline_utc": self.initial_deadline_utc.isoformat() if self.initial_deadline_utc else None,
            "followup_sent_at": self.followup_sent_at.isoformat() if self.followup_sent_at else None,
            "followup_deadline_utc": self.followup_deadline_utc.isoformat() if self.followup_deadline_utc else None,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "guardian_notified_unconfirmed": self.guardian_notified_unconfirmed,
            "last_note": self.last_note,
        }


# 19. audit_logs
class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    actor_user_id = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    actor_role = db.Column(db.String(20), nullable=True)
    action = db.Column(db.String(100), nullable=False, index=True)
    resource_type = db.Column(db.String(60), nullable=False)
    resource_id = db.Column(db.String(36), nullable=True)
    patient_id = db.Column(db.String(36), nullable=True, index=True)
    ip_address = db.Column(db.String(64), nullable=True)
    metadata_json = db.Column(db.JSON, default=dict, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    def to_dict(self):
        return {
            "id": self.id,
            "actor_user_id": self.actor_user_id,
            "actor_role": self.actor_role,
            "action": self.action,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "patient_id": self.patient_id,
            "ip_address": self.ip_address,
            "metadata": self.metadata_json or {},
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
