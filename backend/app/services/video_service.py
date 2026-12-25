"""AI Family Memory Video preparation & library selection service."""
from datetime import datetime, timezone
from app.extensions import db
from app.models import FamilyMemory, MemoryVideo, Patient, VoiceModel, GeneratedAudio
from app.i18n.reminder_generator import build_video_narration
from app.providers import get_video_provider, get_storage, get_voice_provider


def prepare_memory_video(
    *,
    patient: Patient,
    guardian_id: str | None = None,
    title: str | None = None,
    narration_text: str | None = None,
    language: str | None = None,
    memory_ids: list[str] | None = None,
    voice_model_id: str | None = None,
    background_music_license: str | None = None,
) -> MemoryVideo:
    lang = language or patient.preferred_language or "en"
    affectionate = patient.affectionate_name or patient.full_name.split()[0]
    narration = build_video_narration(affectionate, lang, narration_text)

    # Only use family-approved memories with consent confirmed
    q = FamilyMemory.query.filter_by(
        patient_id=patient.id, consent_confirmed=True, approved_for_video=True
    )
    if memory_ids:
        q = q.filter(FamilyMemory.id.in_(memory_ids))
    memories = q.order_by(FamilyMemory.created_at.desc()).limit(10).all()

    storage = get_storage()
    image_paths = []
    subtitles = []
    for idx, mem in enumerate(memories):
        caption = mem.emotional_message or mem.description or mem.title
        subtitles.append({
            "index": idx,
            "memory_id": mem.id,
            "text": caption,
            "start_seconds": idx * 5,
            "duration_seconds": 5,
        })
        if mem.media_type == "image" and mem.storage_key:
            abs_path = storage.get_absolute_path(mem.storage_key)
            if abs_path:
                image_paths.append(abs_path)

    if not subtitles:
        subtitles.append({
            "index": 0,
            "memory_id": None,
            "text": narration,
            "start_seconds": 0,
            "duration_seconds": 8,
        })

    # Optional authorized voice narration generation
    narration_audio_id = None
    narration_audio_path = None
    vm = None
    if voice_model_id:
        vm = VoiceModel.query.filter_by(id=voice_model_id, patient_id=patient.id).first()
    else:
        vm = VoiceModel.query.filter_by(
            patient_id=patient.id, is_default=True, status="ready"
        ).first()

    if vm and vm.consent and vm.consent.status == "active" and vm.provider_voice_id:
        tts_res = get_voice_provider().synthesize_speech(narration, vm.provider_voice_id, lang)
        if tts_res.ok and tts_res.raw_bytes:
            key = storage.save_bytes("audio", patient.id, "video_narration.mp3", tts_res.raw_bytes)
            audio = GeneratedAudio(
                patient_id=patient.id,
                voice_model_id=vm.id,
                language=lang,
                provider=tts_res.provider,
                storage_key=key,
                mime_type=tts_res.mime_type or "audio/mpeg",
                file_size_bytes=len(tts_res.raw_bytes),
                status="ready",
                status_message="AI-generated narration synthesized from authorized family voice.",
                is_ai_generated=True,
            )
            db.session.add(audio)
            db.session.flush()
            narration_audio_id = audio.id
            narration_audio_path = storage.get_absolute_path(key)

    video = MemoryVideo(
        patient_id=patient.id,
        created_by_guardian_id=guardian_id,
        title=title or f"Family Moments for {affectionate}",
        narration_text=narration,
        subtitles=subtitles,
        language=lang,
        memory_ids=[m.id for m in memories],
        voice_model_id=vm.id if vm else None,
        narration_audio_id=narration_audio_id,
        background_music_license=background_music_license or "None (optional royalty-free track)",
        status="generating",
        is_ai_generated=True,
    )
    db.session.add(video)
    db.session.flush()

    res = get_video_provider().render_memory_video(
        title=video.title,
        image_paths=image_paths,
        narration_audio_path=narration_audio_path,
        seconds_per_slide=5,
    )
    video.provider = res.provider
    video.status = res.status  # ready | storyboard_ready | unconfigured | failed
    video.status_message = res.message
    video.duration_seconds = res.data.get("duration_seconds", 8)

    if res.ok and res.raw_bytes:
        key = storage.save_bytes("videos", patient.id, f"memory_{video.id}.mp4", res.raw_bytes)
        video.storage_key = key
        video.mime_type = res.mime_type or "video/mp4"

    db.session.flush()
    return video


def select_ready_memory_video(patient: Patient) -> MemoryVideo | None:
    """Return a least-recently-played ready/storyboard memory video without making patient wait."""
    video = (
        MemoryVideo.query.filter(
            MemoryVideo.patient_id == patient.id,
            MemoryVideo.status.in_(["ready", "storyboard_ready"]),
        )
        .order_by(MemoryVideo.play_count.asc(), MemoryVideo.created_at.desc())
        .first()
    )
    return video


def record_video_played(video: MemoryVideo):
    video.play_count = (video.play_count or 0) + 1
    video.last_played_at = datetime.now(timezone.utc)
    db.session.commit()
