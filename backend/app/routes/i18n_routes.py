from flask import Blueprint, request, jsonify
from app.i18n.translations import (
    SUPPORTED_LANGUAGES,
    EMOTIONAL_TONES,
    PATIENT_UI_STRINGS,
    VIDEO_NARRATION_TEMPLATES,
    normalize_language,
)
from app.i18n.reminder_generator import build_reminder_content

i18n_bp = Blueprint("i18n", __name__, url_prefix="/api/i18n")


@i18n_bp.route("/languages", methods=["GET"])
def list_languages():
    return jsonify({
        "languages": list(SUPPORTED_LANGUAGES.values()),
        "emotional_tones": EMOTIONAL_TONES,
    }), 200


@i18n_bp.route("/patient-strings/<lang>", methods=["GET"])
def get_patient_strings(lang: str):
    code = normalize_language(lang)
    return jsonify({
        "language": SUPPORTED_LANGUAGES[code],
        "strings": PATIENT_UI_STRINGS[code],
    }), 200


@i18n_bp.route("/preview", methods=["GET", "POST"])
def preview_language():
    data = request.get_json(silent=True) or request.args.to_dict() or {}
    lang = normalize_language(data.get("language") or "en")
    slot = data.get("slot_label") or "morning"
    tone = data.get("emotional_tone") or "loving"
    name = data.get("patient_name") or SUPPORTED_LANGUAGES[lang]["default_name"]
    medicine = data.get("medicine_name") or "Morning Medicine"
    content = build_reminder_content(
        patient_name=name,
        medicine_name=medicine,
        slot_label=slot,
        language=lang,
        emotional_tone=tone,
    )
    content["video_narration"] = VIDEO_NARRATION_TEMPLATES[lang].format(name=name)
    content["patient_ui"] = PATIENT_UI_STRINGS[lang]
    return jsonify({"preview": content}), 200
