"""Dynamic, context-aware reminder message generator.

Rotates through culturally appropriate natural templates to avoid repeating identical
messages back-to-back while NEVER inventing dosage changes or clinical advice.
"""
import hashlib
from app.extensions import db
from app.models import ReminderMessage
from app.i18n.translations import (
    REMINDER_TEMPLATES,
    TONE_ADDONS,
    SMS_TEMPLATES,
    IVR_PROMPTS,
    SLOT_LABELS,
    VIDEO_NARRATION_TEMPLATES,
    SUPPORTED_LANGUAGES,
    normalize_language,
)


def _pick_template_index(patient_id: str, slot: str, lang: str, num_templates: int) -> int:
    if num_templates <= 1:
        return 0
    recent = (
        ReminderMessage.query.filter_by(patient_id=patient_id, slot_label=slot, language=lang)
        .order_by(ReminderMessage.created_at.desc())
        .first()
    )
    if recent and recent.template_key:
        try:
            last_idx = int(recent.template_key.rsplit(":", 1)[-1])
            return (last_idx + 1) % num_templates
        except (ValueError, IndexError):
            pass
    seed = int(hashlib.sha256(f"{patient_id}:{slot}:{lang}".encode("utf-8")).hexdigest(), 16)
    return seed % num_templates


def build_reminder_content(
    *,
    patient_name: str,
    medicine_name: str,
    slot_label: str,
    language: str,
    emotional_tone: str = "loving",
    template_index: int = 0,
    custom_note: str | None = None,
):
    lang = normalize_language(language)
    slot = slot_label if slot_label in ("morning", "afternoon", "evening", "night", "custom") else "custom"
    tone = emotional_tone if emotional_tone in TONE_ADDONS[lang] else "loving"
    display_name = (patient_name or "").strip() or SUPPORTED_LANGUAGES[lang]["default_name"]

    templates = REMINDER_TEMPLATES[lang][slot]
    idx = template_index % len(templates)
    base_msg = templates[idx].format(name=display_name, medicine=medicine_name)
    addon = TONE_ADDONS[lang][tone]
    full_message = f"{base_msg} {addon}"
    if custom_note and custom_note.strip():
        full_message = f"{full_message} {custom_note.strip()}"

    localized_slot = SLOT_LABELS[lang].get(slot, slot)
    sms_text = SMS_TEMPLATES[lang].format(
        name=display_name, slot=localized_slot, medicine=medicine_name
    )
    ivr_menu = IVR_PROMPTS[lang]["menu"]
    ivr_script = f"{full_message} {ivr_menu}"

    return {
        "language": lang,
        "slot_label": slot,
        "emotional_tone": tone,
        "template_key": f"{lang}:{slot}:{idx}",
        "message_text": full_message,
        "sms_text": sms_text,
        "ivr_script": ivr_script,
    }


def generate_and_store_reminder_message(
    *,
    patient,
    medication,
    slot_label: str,
    custom_note: str | None = None,
) -> ReminderMessage:
    lang = normalize_language(patient.preferred_language)
    templates = REMINDER_TEMPLATES[lang].get(slot_label, REMINDER_TEMPLATES[lang]["custom"])
    idx = _pick_template_index(patient.id, slot_label, lang, len(templates))
    content = build_reminder_content(
        patient_name=patient.affectionate_name or patient.full_name.split()[0],
        medicine_name=medication.medicine_name,
        slot_label=slot_label,
        language=lang,
        emotional_tone=patient.emotional_tone or "loving",
        template_index=idx,
        custom_note=custom_note,
    )
    msg = ReminderMessage(
        patient_id=patient.id,
        medication_id=medication.id,
        language=content["language"],
        slot_label=content["slot_label"],
        emotional_tone=content["emotional_tone"],
        template_key=content["template_key"],
        message_text=content["message_text"],
        sms_text=content["sms_text"],
        ivr_script=content["ivr_script"],
    )
    db.session.add(msg)
    db.session.flush()
    return msg


def build_video_narration(patient_name: str, language: str, guardian_message: str | None = None) -> str:
    lang = normalize_language(language)
    if guardian_message and guardian_message.strip():
        return guardian_message.strip()
    display_name = (patient_name or "").strip() or SUPPORTED_LANGUAGES[lang]["default_name"]
    return VIDEO_NARRATION_TEMPLATES[lang].format(name=display_name)
