from flask import Blueprint, request, jsonify, send_file
from flask_jwt_extended import jwt_required
from app.extensions import db
from app.models import Guardian, FamilyMemory, MemoryVideo
from app.providers import get_storage
from app.i18n.translations import normalize_language
from app.services.security import (
    guardian_required,
    guardian_owns_patient,
    authorized_for_patient,
    get_current_user,
    get_guardian_patient_ids,
    validate_uploaded_file,
)
from app.services.video_service import prepare_memory_video, record_video_played
from app.services.audit import log_audit
from app.i18n.scripted_video import build_scripted_memory_scenes
from app.models import Patient

memories_bp = Blueprint("memories", __name__, url_prefix="/api/memories")


@memories_bp.route("", methods=["GET"])
@jwt_required()
def list_memories():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    patient_id = request.args.get("patient_id")

    if user.role == "guardian" and user.guardian_profile:
        pids = get_guardian_patient_ids(user.guardian_profile)
        if patient_id:
            if patient_id not in pids:
                return jsonify({"error": "Unauthorized"}), 403
            items = FamilyMemory.query.filter_by(patient_id=patient_id).order_by(FamilyMemory.created_at.desc()).all()
        else:
            items = FamilyMemory.query.filter(FamilyMemory.patient_id.in_(pids)).order_by(FamilyMemory.created_at.desc()).all() if pids else []
    elif user.role == "patient" and user.patient_profile:
        items = (
            FamilyMemory.query.filter_by(patient_id=user.patient_profile.id, consent_confirmed=True)
            .order_by(FamilyMemory.created_at.desc())
            .all()
        )
    else:
        return jsonify({"error": "Unauthorized"}), 403

    return jsonify({"memories": [m.to_dict() for m in items]}), 200


@memories_bp.route("", methods=["POST"])
@guardian_required
def upload_memory(guardian: Guardian):
    if request.content_type and "multipart/form-data" in request.content_type:
        data = request.form
        uploaded = request.files.get("media")
    else:
        data = request.get_json(silent=True) or {}
        uploaded = None

    patient_id = (data.get("patient_id") or "").strip()
    patient = guardian_owns_patient(guardian, patient_id)
    if not patient:
        return jsonify({"error": "Valid patient_id required."}), 404

    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "Memory title is required."}), 400

    consent_confirmed = str(data.get("consent_confirmed", "")).lower() in ("true", "1", "yes")
    if not consent_confirmed:
        return jsonify({
            "error": "Please confirm family/subject authorization before uploading private photographs or videos."
        }), 400

    category = (data.get("category") or "family_photo").strip().lower()
    description = (data.get("description") or "").strip() or None
    emotional_message = (data.get("emotional_message") or "").strip() or None
    language = normalize_language(data.get("language") or patient.preferred_language)
    approved_for_video = str(data.get("approved_for_video", "true")).lower() in ("true", "1", "yes")

    storage_key = None
    filename = None
    mime = None
    size_bytes = None
    media_type = "text"

    if uploaded and uploaded.filename:
        raw_mime = (uploaded.mimetype or "").lower()
        kind = "video" if raw_mime.startswith("video/") or uploaded.filename.lower().endswith((".mp4", ".webm", ".mov")) else "image"
        ok, bytes_or_err, valid_mime = validate_uploaded_file(uploaded, kind)
        if not ok:
            return jsonify({"error": bytes_or_err}), 400
        storage_key = get_storage().save_bytes("memories", patient.id, uploaded.filename, bytes_or_err)
        filename = uploaded.filename
        mime = valid_mime
        size_bytes = len(bytes_or_err)
        media_type = kind
    elif not emotional_message and not description:
        return jsonify({"error": "Provide either a photo/video file or a written family message."}), 400

    mem = FamilyMemory(
        patient_id=patient.id,
        uploaded_by_guardian_id=guardian.id,
        title=title,
        description=description,
        category=category,
        media_type=media_type,
        storage_key=storage_key,
        original_filename=filename,
        mime_type=mime,
        file_size_bytes=size_bytes,
        emotional_message=emotional_message,
        language=language,
        consent_confirmed=True,
        approved_for_video=approved_for_video,
    )
    db.session.add(mem)
    log_audit(
        action="family_memory_created",
        resource_type="family_memory",
        resource_id=mem.id,
        patient_id=patient.id,
        actor_user_id=guardian.user_id,
        actor_role="guardian",
        metadata={"media_type": media_type, "category": category},
    )
    db.session.commit()
    return jsonify({"memory": mem.to_dict()}), 201


@memories_bp.route("/<memory_id>/media", methods=["GET"])
@jwt_required()
def stream_memory_media(memory_id: str):
    mem = FamilyMemory.query.get(memory_id)
    if not mem or not mem.storage_key:
        return jsonify({"error": "Memory media not found."}), 404
    ok, _, _ = authorized_for_patient(mem.patient_id)
    if not ok:
        return jsonify({"error": "Unauthorized to access private family media."}), 403
    path = get_storage().get_absolute_path(mem.storage_key)
    if not path:
        return jsonify({"error": "File not found in private storage."}), 404
    return send_file(path, mimetype=mem.mime_type or "application/octet-stream", as_attachment=False)


@memories_bp.route("/<memory_id>", methods=["DELETE"])
@guardian_required
def delete_memory(guardian: Guardian, memory_id: str):
    mem = FamilyMemory.query.get(memory_id)
    if not mem or not guardian_owns_patient(guardian, mem.patient_id):
        return jsonify({"error": "Memory not found or unauthorized."}), 404
    if mem.storage_key:
        get_storage().delete(mem.storage_key)
    pid = mem.patient_id
    db.session.delete(mem)
    log_audit(
        action="family_memory_deleted",
        resource_type="family_memory",
        resource_id=memory_id,
        patient_id=pid,
        actor_user_id=guardian.user_id,
        actor_role="guardian",
    )
    db.session.commit()
    return jsonify({"message": "Family memory deleted permanently."}), 200


# --- AI-Generated Family Memory Videos ---
@memories_bp.route("/videos", methods=["GET"])
@jwt_required()
def list_videos():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    patient_id = request.args.get("patient_id")

    if user.role == "guardian" and user.guardian_profile:
        pids = get_guardian_patient_ids(user.guardian_profile)
        if patient_id:
            if patient_id not in pids:
                return jsonify({"error": "Unauthorized"}), 403
            vids = MemoryVideo.query.filter_by(patient_id=patient_id).order_by(MemoryVideo.created_at.desc()).all()
        else:
            vids = MemoryVideo.query.filter(MemoryVideo.patient_id.in_(pids)).order_by(MemoryVideo.created_at.desc()).all() if pids else []
    elif user.role == "patient" and user.patient_profile:
        vids = MemoryVideo.query.filter_by(patient_id=user.patient_profile.id).order_by(MemoryVideo.created_at.desc()).all()
    else:
        return jsonify({"error": "Unauthorized"}), 403

    return jsonify({"videos": [v.to_dict() for v in vids]}), 200


@memories_bp.route("/videos/generate-scripted", methods=["POST"])
@guardian_required
def generate_scripted_video(guardian: Guardian):
    """Turn a 2-line family moment into a warm 5-scene scripted memory video storyboard."""
    data = request.get_json(silent=True) or {}
    patient_id = data.get("patient_id")
    patient = guardian_owns_patient(guardian, patient_id)
    if not patient:
        return jsonify({"error": "Valid patient_id required."}), 404

    line1 = (data.get("line1") or "").strip()
    line2 = (data.get("line2") or "").strip()
    if len(line1) < 5:
        return jsonify({"error": "Please describe your moment in at least a short first line (5+ characters)."}), 400

    language = normalize_language(data.get("language") or patient.preferred_language)
    emotional_tone = (data.get("emotional_tone") or "loving").strip().lower()
    requested_mem_ids = data.get("memory_ids") or []

    # Attach any family-approved image memories if selected or available
    if requested_mem_ids:
        photo_mems = FamilyMemory.query.filter(
            FamilyMemory.patient_id == patient.id,
            FamilyMemory.id.in_(requested_mem_ids),
            FamilyMemory.consent_confirmed.is_(True),
        ).all()
    else:
        photo_mems = FamilyMemory.query.filter_by(
            patient_id=patient.id,
            consent_confirmed=True,
            approved_for_video=True,
            media_type="image",
        ).order_by(FamilyMemory.created_at.desc()).limit(4).all()

    affectionate = patient.affectionate_name or patient.full_name.split()[0]
    script = build_scripted_memory_scenes(
        patient_name=affectionate,
        line1=line1,
        line2=line2,
        language=language,
        emotional_tone=emotional_tone,
        photo_memory_ids=[m.id for m in photo_mems if m.media_type == "image"],
    )

    video = MemoryVideo(
        patient_id=patient.id,
        created_by_guardian_id=guardian.id,
        title=script["title"],
        narration_text=script["full_narration"],
        subtitles=script["scenes"],
        language=script["language"],
        memory_ids=[m.id for m in photo_mems],
        provider="carebridge_scripted_canvas",
        status="storyboard_ready",
        status_message=(
            "Scripted 5-scene memory video generated from your exact 2-line moment! "
            "Play it right now or download it as a WebM video file."
        ),
        duration_seconds=script["duration_seconds"],
        background_music_license="Built-in optional gentle ambient chime (Web Audio)",
        is_ai_generated=True,
    )
    db.session.add(video)
    log_audit(
        action="scripted_memory_video_generated",
        resource_type="memory_video",
        resource_id=video.id,
        patient_id=patient.id,
        actor_user_id=guardian.user_id,
        actor_role="guardian",
        metadata={"theme": script["theme"], "scenes": len(script["scenes"])},
    )
    db.session.commit()
    return jsonify({"video": video.to_dict(), "script": script}), 201


@memories_bp.route("/videos/prepare", methods=["POST"])
@guardian_required
def create_memory_video(guardian: Guardian):
    data = request.get_json(silent=True) or {}
    patient_id = data.get("patient_id")
    patient = guardian_owns_patient(guardian, patient_id)
    if not patient:
        return jsonify({"error": "Valid patient_id required."}), 404

    video = prepare_memory_video(
        patient=patient,
        guardian_id=guardian.id,
        title=(data.get("title") or "").strip() or None,
        narration_text=(data.get("narration_text") or "").strip() or None,
        language=data.get("language") or patient.preferred_language,
        memory_ids=data.get("memory_ids") or None,
        voice_model_id=data.get("voice_model_id") or None,
        background_music_license=data.get("background_music_license") or None,
    )
    log_audit(
        action="memory_video_prepared",
        resource_type="memory_video",
        resource_id=video.id,
        patient_id=patient.id,
        actor_user_id=guardian.user_id,
        actor_role="guardian",
        metadata={"status": video.status, "provider": video.provider},
    )
    db.session.commit()
    return jsonify({"video": video.to_dict()}), 201


@memories_bp.route("/videos/<video_id>/stream", methods=["GET"])
@jwt_required()
def stream_video(video_id: str):
    vid = MemoryVideo.query.get(video_id)
    if not vid or not vid.storage_key:
        return jsonify({"error": "Rendered MP4 video not available; use interactive storyboard playback."}), 404
    ok, _, _ = authorized_for_patient(vid.patient_id)
    if not ok:
        return jsonify({"error": "Unauthorized to view this video."}), 403
    path = get_storage().get_absolute_path(vid.storage_key)
    if not path:
        return jsonify({"error": "Video file missing."}), 404
    return send_file(path, mimetype=vid.mime_type or "video/mp4", as_attachment=False)


@memories_bp.route("/videos/<video_id>/played", methods=["POST"])
@jwt_required()
def mark_video_played(video_id: str):
    vid = MemoryVideo.query.get(video_id)
    if not vid:
        return jsonify({"error": "Video not found."}), 404
    ok, _, _ = authorized_for_patient(vid.patient_id)
    if not ok:
        return jsonify({"error": "Unauthorized."}), 403
    record_video_played(vid)
    return jsonify({"video": vid.to_dict()}), 200


@memories_bp.route("/videos/<video_id>", methods=["DELETE"])
@guardian_required
def delete_video(guardian: Guardian, video_id: str):
    vid = MemoryVideo.query.get(video_id)
    if not vid or not guardian_owns_patient(guardian, vid.patient_id):
        return jsonify({"error": "Video not found or unauthorized."}), 404
    if vid.storage_key:
        get_storage().delete(vid.storage_key)
    db.session.delete(vid)
    db.session.commit()
    return jsonify({"message": "Memory video deleted."}), 200
