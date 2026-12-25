from datetime import datetime, timezone
from flask import Blueprint, request, jsonify, send_file
from app.extensions import db
from app.models import Guardian, VoiceSample, VoiceConsent, VoiceModel, GeneratedAudio
from app.providers import get_storage, get_voice_provider
from app.i18n.translations import normalize_language
from app.i18n.reminder_generator import build_reminder_content
from app.services.security import (
    guardian_required,
    guardian_owns_patient,
    authorized_for_patient,
    validate_uploaded_file,
    get_guardian_patient_ids,
)
from app.services.audit import log_audit
from flask_jwt_extended import jwt_required

voices_bp = Blueprint("voices", __name__, url_prefix="/api/voices")


@voices_bp.route("/samples", methods=["GET"])
@guardian_required
def list_samples(guardian: Guardian):
    patient_id = request.args.get("patient_id")
    if patient_id:
        if not guardian_owns_patient(guardian, patient_id):
            return jsonify({"error": "Unauthorized for this patient."}), 403
        samples = VoiceSample.query.filter_by(patient_id=patient_id).order_by(VoiceSample.created_at.desc()).all()
    else:
        pids = get_guardian_patient_ids(guardian)
        samples = VoiceSample.query.filter(VoiceSample.patient_id.in_(pids)).order_by(VoiceSample.created_at.desc()).all() if pids else []
    return jsonify({"samples": [s.to_dict() for s in samples]}), 200


@voices_bp.route("/samples", methods=["POST"])
@guardian_required
def upload_sample(guardian: Guardian):
    patient_id = (request.form.get("patient_id") or "").strip()
    patient = guardian_owns_patient(guardian, patient_id)
    if not patient:
        return jsonify({"error": "Valid patient_id is required."}), 404

    speaker_name = (request.form.get("speaker_name") or "").strip()
    speaker_relationship = (request.form.get("speaker_relationship") or "Family Member").strip()
    speaker_contact = (request.form.get("speaker_contact") or "").strip() or None
    language = normalize_language(request.form.get("language") or patient.preferred_language)
    is_authorized = str(request.form.get("consent_authorized", "")).lower() in ("true", "1", "yes")
    consent_method = (request.form.get("consent_method") or "in_app_declaration").strip()
    auth_statement = (
        request.form.get("authorization_statement")
        or f"I confirm that {speaker_name} has explicitly authorized CareBridge AI to store this voice recording and synthesize medication reminders."
    ).strip()

    if not speaker_name:
        return jsonify({"error": "Original speaker's name is required."}), 400
    if not is_authorized:
        return jsonify({
            "error": "Explicit speaker authorization/consent is mandatory before uploading a voice sample for reminders or voice cloning."
        }), 400

    audio_file = request.files.get("audio")
    ok, data_or_err, mime = validate_uploaded_file(audio_file, "audio")
    if not ok:
        return jsonify({"error": data_or_err}), 400

    duration_raw = request.form.get("duration_seconds")
    duration = None
    if duration_raw:
        try:
            duration = float(duration_raw)
        except ValueError:
            duration = None

    consent = VoiceConsent(
        guardian_id=guardian.id,
        patient_id=patient.id,
        speaker_name=speaker_name,
        speaker_contact=speaker_contact,
        authorization_statement=auth_statement,
        consent_method=consent_method,
        is_authorized=True,
        status="active",
    )
    db.session.add(consent)
    db.session.flush()

    storage_key = get_storage().save_bytes("voice_samples", patient.id, audio_file.filename, data_or_err)
    sample = VoiceSample(
        guardian_id=guardian.id,
        patient_id=patient.id,
        speaker_name=speaker_name,
        speaker_relationship=speaker_relationship,
        language=language,
        original_filename=audio_file.filename,
        storage_key=storage_key,
        mime_type=mime,
        file_size_bytes=len(data_or_err),
        duration_seconds=duration,
        consent_id=consent.id,
        validation_status="valid",
    )
    db.session.add(sample)
    log_audit(
        action="voice_sample_uploaded",
        resource_type="voice_sample",
        resource_id=sample.id,
        patient_id=patient.id,
        actor_user_id=guardian.user_id,
        actor_role="guardian",
        metadata={"speaker_name": speaker_name, "language": language, "consent_id": consent.id},
    )
    db.session.commit()
    return jsonify({"sample": sample.to_dict(), "consent": consent.to_dict()}), 201


@voices_bp.route("/samples/<sample_id>/stream", methods=["GET"])
@jwt_required()
def stream_sample(sample_id: str):
    sample = VoiceSample.query.get(sample_id)
    if not sample:
        return jsonify({"error": "Voice sample not found."}), 404
    ok, _, _ = authorized_for_patient(sample.patient_id)
    if not ok:
        return jsonify({"error": "Unauthorized to access this private recording."}), 403
    path = get_storage().get_absolute_path(sample.storage_key)
    if not path:
        return jsonify({"error": "Recording file not found in private storage."}), 404
    return send_file(path, mimetype=sample.mime_type or "audio/mpeg", as_attachment=False)


@voices_bp.route("/samples/<sample_id>/reauthorize", methods=["POST"])
@guardian_required
def reauthorize_sample(guardian: Guardian, sample_id: str):
    sample = VoiceSample.query.get(sample_id)
    if not sample or not guardian_owns_patient(guardian, sample.patient_id):
        return jsonify({"error": "Voice sample not found or unauthorized."}), 404
    data = request.get_json(silent=True) or {}
    if not bool(data.get("consent_authorized", True)):
        return jsonify({"error": "Explicit authorization is required to re-activate this recording."}), 400
    if sample.consent:
        sample.consent.status = "active"
        sample.consent.is_authorized = True
        sample.consent.revoked_at = None
        sample.consent.revocation_reason = None
        sample.consent.granted_at = datetime.now(timezone.utc)
    else:
        consent = VoiceConsent(
            guardian_id=guardian.id,
            patient_id=sample.patient_id,
            speaker_name=sample.speaker_name,
            authorization_statement=f"Re-authorized by guardian for {sample.speaker_name}.",
            consent_method="in_app_declaration",
            is_authorized=True,
            status="active",
        )
        db.session.add(consent)
        db.session.flush()
        sample.consent_id = consent.id

    log_audit(
        action="voice_consent_reauthorized",
        resource_type="voice_sample",
        resource_id=sample.id,
        patient_id=sample.patient_id,
        actor_user_id=guardian.user_id,
        actor_role="guardian",
    )
    db.session.commit()
    return jsonify({"sample": sample.to_dict(), "message": "Speaker consent re-authorized! You can now attach or clone this voice."}), 200


@voices_bp.route("/samples/<sample_id>/set-default-note", methods=["POST"])
@guardian_required
def set_default_voice_note(guardian: Guardian, sample_id: str):
    """Attach a real recorded family voice sample directly to patient reminders (no paid cloning API required)."""
    from app.models import MedicationEvent

    sample = VoiceSample.query.get(sample_id)
    if not sample or not guardian_owns_patient(guardian, sample.patient_id):
        return jsonify({"error": "Voice sample not found or unauthorized."}), 404
    if not sample.consent or sample.consent.status != "active":
        return jsonify({"error": "Please re-authorize speaker consent before attaching this voice note."}), 403

    VoiceSample.query.filter_by(patient_id=sample.patient_id, is_default_note=True).update({"is_default_note": False})
    sample.is_default_note = True

    # Backfill onto upcoming/pending events so the patient hears this voice note immediately
    pending = MedicationEvent.query.filter(
        MedicationEvent.patient_id == sample.patient_id,
        MedicationEvent.status.in_(["scheduled", "sent", "delivered", "deferred"]),
    ).all()
    for ev in pending:
        ev.voice_sample_id = sample.id

    log_audit(
        action="voice_sample_set_default",
        resource_type="voice_sample",
        resource_id=sample.id,
        patient_id=sample.patient_id,
        actor_user_id=guardian.user_id,
        actor_role="guardian",
        metadata={"backfilled_events": len(pending)},
    )
    db.session.commit()
    return jsonify({
        "sample": sample.to_dict(),
        "backfilled_events": len(pending),
        "message": f"{sample.speaker_name}'s real voice note is now attached to {len(pending)} active/upcoming reminder(s) in the Patient Portal!",
    }), 200


@voices_bp.route("/samples/<sample_id>", methods=["DELETE"])
@guardian_required
def delete_sample(guardian: Guardian, sample_id: str):
    sample = VoiceSample.query.get(sample_id)
    if not sample or not guardian_owns_patient(guardian, sample.patient_id):
        return jsonify({"error": "Voice sample not found or unauthorized."}), 404
    get_storage().delete(sample.storage_key)
    pid = sample.patient_id
    db.session.delete(sample)
    log_audit(
        action="voice_sample_deleted",
        resource_type="voice_sample",
        resource_id=sample_id,
        patient_id=pid,
        actor_user_id=guardian.user_id,
        actor_role="guardian",
    )
    db.session.commit()
    return jsonify({"message": "Voice sample permanently deleted from private storage."}), 200


@voices_bp.route("/models", methods=["GET"])
@guardian_required
def list_models(guardian: Guardian):
    patient_id = request.args.get("patient_id")
    if patient_id:
        if not guardian_owns_patient(guardian, patient_id):
            return jsonify({"error": "Unauthorized for this patient."}), 403
        models = VoiceModel.query.filter_by(patient_id=patient_id).order_by(VoiceModel.created_at.desc()).all()
    else:
        pids = get_guardian_patient_ids(guardian)
        models = VoiceModel.query.filter(VoiceModel.patient_id.in_(pids)).order_by(VoiceModel.created_at.desc()).all() if pids else []
    return jsonify({"models": [m.to_dict() for m in models]}), 200


@voices_bp.route("/models/clone", methods=["POST"])
@guardian_required
def create_voice_model(guardian: Guardian):
    data = request.get_json(silent=True) or {}
    patient_id = data.get("patient_id")
    patient = guardian_owns_patient(guardian, patient_id)
    if not patient:
        return jsonify({"error": "Patient not found or unauthorized."}), 404

    sample_ids = data.get("sample_ids") or []
    if not sample_ids:
        return jsonify({"error": "Select at least one authorized voice sample to create a voice model."}), 400

    samples = VoiceSample.query.filter(
        VoiceSample.id.in_(sample_ids), VoiceSample.patient_id == patient.id
    ).all()
    if not samples:
        return jsonify({"error": "No valid voice samples found for this patient."}), 404

    # Enforce active consent on EVERY sample
    for s in samples:
        if not s.consent or s.consent.status != "active" or not s.consent.is_authorized:
            return jsonify({
                "error": f"Voice sample '{s.original_filename}' does not have active speaker authorization."
            }), 403

    storage = get_storage()
    audio_payload = []
    for s in samples:
        raw = storage.read_bytes(s.storage_key)
        if raw:
            audio_payload.append((s.original_filename, raw, s.mime_type))

    if not audio_payload:
        return jsonify({"error": "Could not read voice sample files from private storage."}), 500

    display_name = (data.get("display_name") or f"{samples[0].speaker_name}'s Voice").strip()
    language = normalize_language(data.get("language") or samples[0].language)
    voice_provider = get_voice_provider()

    res = voice_provider.clone_voice(
        name=display_name,
        description=f"CareBridge AI authorized family voice for {patient.full_name} ({language})",
        audio_files=audio_payload,
    )

    # Clear previous default only if requested and new model succeeded
    make_default = bool(data.get("is_default", True))
    if make_default and res.ok:
        VoiceModel.query.filter_by(patient_id=patient.id, is_default=True).update({"is_default": False})

    vm = VoiceModel(
        guardian_id=guardian.id,
        patient_id=patient.id,
        consent_id=samples[0].consent_id,
        display_name=display_name,
        provider=res.provider,
        provider_voice_id=res.external_id if res.ok else None,
        language=language,
        is_default=(make_default and res.ok),
        status=res.status,  # ready | unconfigured | failed
        status_message=res.message,
        is_ai_generated_disclosure=True,
    )
    db.session.add(vm)
    log_audit(
        action="voice_model_clone_attempted",
        resource_type="voice_model",
        resource_id=vm.id,
        patient_id=patient.id,
        actor_user_id=guardian.user_id,
        actor_role="guardian",
        metadata={"status": res.status, "provider": res.provider},
    )
    db.session.commit()
    return jsonify({"model": vm.to_dict()}), 201 if res.ok else 202


@voices_bp.route("/models/<model_id>/default", methods=["POST"])
@guardian_required
def set_default_voice(guardian: Guardian, model_id: str):
    vm = VoiceModel.query.get(model_id)
    if not vm or not guardian_owns_patient(guardian, vm.patient_id):
        return jsonify({"error": "Voice model not found or unauthorized."}), 404
    if vm.status == "revoked":
        return jsonify({"error": "Cannot set a revoked voice model as default."}), 400
    VoiceModel.query.filter_by(patient_id=vm.patient_id, is_default=True).update({"is_default": False})
    vm.is_default = True
    db.session.commit()
    return jsonify({"model": vm.to_dict()}), 200


@voices_bp.route("/models/<model_id>/revoke", methods=["POST"])
@guardian_required
def revoke_voice_consent_and_delete(guardian: Guardian, model_id: str):
    vm = VoiceModel.query.get(model_id)
    if not vm or not guardian_owns_patient(guardian, vm.patient_id):
        return jsonify({"error": "Voice model not found or unauthorized."}), 404
    data = request.get_json(silent=True) or {}
    reason = (data.get("reason") or "Consent revoked by guardian/speaker").strip()

    if vm.provider_voice_id:
        get_voice_provider().delete_voice(vm.provider_voice_id)

    if vm.consent:
        vm.consent.status = "revoked"
        vm.consent.is_authorized = False
        vm.consent.revoked_at = datetime.now(timezone.utc)
        vm.consent.revocation_reason = reason

    vm.provider_voice_id = None
    vm.is_default = False
    vm.status = "revoked"
    vm.status_message = f"Consent revoked ({reason}). Provider voice model deleted."

    log_audit(
        action="voice_consent_revoked",
        resource_type="voice_model",
        resource_id=vm.id,
        patient_id=vm.patient_id,
        actor_user_id=guardian.user_id,
        actor_role="guardian",
        metadata={"reason": reason},
    )
    db.session.commit()
    return jsonify({"model": vm.to_dict()}), 200


@voices_bp.route("/test-synthesize", methods=["POST"])
@guardian_required
def generate_test_message(guardian: Guardian):
    data = request.get_json(silent=True) or {}
    patient_id = data.get("patient_id")
    patient = guardian_owns_patient(guardian, patient_id)
    if not patient:
        return jsonify({"error": "Patient not found or unauthorized."}), 404

    vm_id = data.get("voice_model_id")
    vm = VoiceModel.query.filter_by(id=vm_id, patient_id=patient.id).first() if vm_id else (
        VoiceModel.query.filter_by(patient_id=patient.id, is_default=True).first()
    )
    language = normalize_language(data.get("language") or patient.preferred_language)
    slot_label = data.get("slot_label") or "morning"
    emotional_tone = (data.get("emotional_tone") or patient.emotional_tone or "loving").strip().lower()
    custom_note = (data.get("custom_note") or "").strip() or None
    custom_text = (data.get("text") or "").strip()
    medicine_name = (data.get("medicine_name") or "daily tablets").strip()

    if custom_text:
        message_text = custom_text
    else:
        content = build_reminder_content(
            patient_name=patient.affectionate_name or patient.full_name.split()[0],
            medicine_name=medicine_name,
            slot_label=slot_label,
            language=language,
            emotional_tone=emotional_tone,
            custom_note=custom_note,
        )
        message_text = content["message_text"]

    if vm and vm.consent and vm.consent.status != "active":
        return jsonify({"error": "Voice consent has been revoked. Cannot synthesize audio."}), 403

    res = get_voice_provider().synthesize_speech(
        message_text,
        provider_voice_id=vm.provider_voice_id if vm else None,
        language=language,
    )

    storage_key = None
    size_bytes = None
    if res.ok and res.raw_bytes:
        storage_key = get_storage().save_bytes("audio", patient.id, "test_preview.mp3", res.raw_bytes)
        size_bytes = len(res.raw_bytes)

    audio = GeneratedAudio(
        patient_id=patient.id,
        voice_model_id=vm.id if vm else None,
        language=language,
        provider=res.provider,
        storage_key=storage_key,
        mime_type=res.mime_type or "audio/mpeg",
        file_size_bytes=size_bytes,
        status=res.status,
        status_message=res.message,
        is_test_preview=True,
        is_ai_generated=True,
    )
    db.session.add(audio)
    db.session.commit()

    return jsonify({
        "audio": audio.to_dict(),
        "text": message_text,
        "disclosure": "AI-generated voice preview based on authorized family recording.",
    }), 200 if res.ok else 202


@voices_bp.route("/consents", methods=["GET"])
@guardian_required
def list_consents(guardian: Guardian):
    pids = get_guardian_patient_ids(guardian)
    consents = (
        VoiceConsent.query.filter(VoiceConsent.patient_id.in_(pids))
        .order_by(VoiceConsent.granted_at.desc())
        .all()
        if pids else []
    )
    return jsonify({"consents": [c.to_dict() for c in consents]}), 200
