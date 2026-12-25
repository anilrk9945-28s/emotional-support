"""2-Line Family Moment -> Multi-Scene Scripted Video Generator.

Strictly expands ONLY the family-provided 2 lines into a warm, poetic 5-scene
scripted storyboard (never fabricates historical events, dates, or names).
"""
from app.i18n.translations import SUPPORTED_LANGUAGES, normalize_language

_OPENERS = {
    "en": "Dear {name}, here is a small moment from our heart.",
    "kn": "ಪ್ರೀತಿಯ {name}, ನಮ್ಮ ಹೃದಯಕ್ಕೆ ಹತ್ತಿರವಾದ ಒಂದು ಸುಂದರ ನೆನಪು.",
    "hi": "प्यारे {name}, हमारे दिल से जुड़ी एक बहुत खूबसूरत याद।",
    "ta": "அன்பான {name}, எங்கள் மனதுக்கு நெருக்கమైన ஓர் அழகான நினைவு.",
    "te": "ప్రియమైన {name}, మా హృదయానికి దగ్గరైన ఒక అందమైన జ్ఞాపకం.",
}

_REFLECTIONS = {
    "en": {
        "loving": "Moments like this remind us how blessed we are to share life with you.",
        "nostalgic": "Even when we are miles apart, this memory keeps us sitting right beside you.",
        "joyful": "Just thinking of this brings the biggest smile back to our faces!",
        "grateful": "Thank you for filling our family home with warmth, kindness, and love.",
        "caring": "Whenever you miss us, remember how brightly that moment lives inside us.",
    },
    "kn": {
        "loving": "ಇಂತಹ ಕ್ಷಣಗಳು ನಿಮ್ಮೊಂದಿಗೆ ಇರುವುದೇ ನಮ್ಮ ದೊಡ್ಡ ಭಾಗ್ಯ ಎಂದು ನೆನಪಿಸುತ್ತವೆ.",
        "nostalgic": "ನಾವು ದೂರದಲ್ಲಿದ್ದರೂ ಈ ನೆನಪು ನಿಮ್ಮ ಪಕ್ಕದಲ್ಲೇ ಕುಳಿತಂತೆ ಭಾಸವಾಗುತ್ತದೆ.",
        "joyful": "ಈ ಕ್ಷಣ ನೆನೆದಾಗಲೆಲ್ಲಾ ನಮ್ಮ ಮುಖದಲ್ಲಿ ಸುಂದರವಾದ ನಗು ಮೂಡುತ್ತದೆ!",
        "grateful": "ನಮ್ಮ ಮನೆಯನ್ನು ಪ್ರೀತಿ ಮತ್ತು ಬೆಳಕಿನಿಂದ ತುಂಬಿಸಿದ್ದಕ್ಕಾಗಿ ಧನ್ಯವಾದಗಳು.",
        "caring": "ನಮ್ಮನ್ನು ನೆನೆದಾಗೆಲ್ಲಾ ಈ ಸುಂದರ ಕ್ಷಣ ನಮ್ಮ ಹೃದಯದಲ್ಲಿ ಜೀವಂತವಾಗಿದೆ ಎಂದು ತಿಳಿಯಿರಿ.",
    },
    "hi": {
        "loving": "ऐसे पल हमें याद दिलाते हैं कि आपका साथ हमारी सबसे बड़ी खुशी है।",
        "nostalgic": "चाहे हम दूर हों, यह याद हमें हमेशा आपके पास बैठा हुआ महसूस कराती है।",
        "joyful": "इस पल को याद करते ही हमारे चेहरे पर फिर से प्यारी मुस्कान आ जाती है!",
        "grateful": "हमारे घर को प्यार और खुशियों से भरने के लिए आपका दिल से धन्यवाद।",
        "caring": "जब भी हमारी याद आए, बस इतना याद रखिए कि यह पल हमारे दिल में हमेशा जिंदा है।",
    },
    "ta": {
        "loving": "இப்படிப்பட்ட தருணங்கள் உங்கள் அன்பு எவ்வளவு விலைமதிப்பற்றது என்பதை நினைவூட்டுகின்றன.",
        "nostalgic": "நாம் தூரத்தில் இருந்தாலும் இந்த நினைவு எப்போதும் உங்கள் அருகிலேயே இருப்பது போல் உணர்த்துகிறது.",
        "joyful": "இதை நினைத்தாலே எங்கள் முகத்தில் மீண்டும் அழகிய புன்னகை மலர்கிறது!",
        "grateful": "எங்கள் வீட்டை அன்பாலும் மகிழ்ச்சியாலும் நிரப்பியதற்கு நன்றி.",
        "caring": "எங்களை நினைக்கும் போதெல்லாம் இந்த இனிய தருணம் எங்கள் மனதில் வாழ்கிறது என்பதை நினைத்துக் கொள்ளுங்கள்.",
    },
    "te": {
        "loving": "ఇలాంటి క్షణాలు మీ ప్రేమ మాకు ఎంత అమూల్యమైనదో గుర్తుచేస్తాయి.",
        "nostalgic": "మనం దూరంగా ఉన్నా ఈ జ్ఞాపకం ఎప్పుడూ మీ పక్కనే ఉన్నట్లుగా అనిపిస్తుంది.",
        "joyful": "ఈ క్షణాన్ని తలచుకోగానే మా ముఖాల్లో మళ్ళీ పెద్ద చిరునవ్వు విరుస్తుంది!",
        "grateful": "మా ఇంటిని ప్రేమతో, ఆనందంతో నింపినందుకు హృదయపూర్వక ధన్యవాదాలు.",
        "caring": "మమ్మల్ని తలచుకున్నప్పుడల్లా ఈ అందమైన జ్ఞాపకం మా గుండెల్లో సజీవంగా ఉందని గుర్తుంచుకోండి.",
    },
}

_CLOSINGS = {
    "en": "Keep smiling and take gentle care of yourself, {name}. We love you always!",
    "kn": "ಯಾವಾಗಲೂ ನಗುತ್ತಾ ಆರೋಗ್ಯವಾಗಿರಿ {name}. ನಾವೆಲ್ಲರೂ ನಿಮ್ಮನ್ನು ತುಂಬಾ ಪ್ರೀತಿಸುತ್ತೇವೆ!",
    "hi": "हमेशा मुस्कुराते रहिए और अपना प्यार से ख्याल रखिए, {name}। हम आपसे बहुत प्यार करते हैं!",
    "ta": "எப்போதும் சிரித்தபடி நலமாக இருங்கள், {name}. நாங்கள் உங்களை மிகவும் நேசிக்கிறோம்!",
    "te": "ఎల్లప్పుడూ నవ్వుతూ ఆరోగ్యంగా ఉండండి, {name}. మేము మిమ్మల్ని ఎంతో ప్రేమిస్తున్నాము!",
}

_FESTIVE_WORDS = ("diwali", "deepavali", "lamp", "diya", "rangoli", "light", "festival", "holi", "pongal", "ugadi", "onam", "christmas", "birthday", "wedding", "celebrat", "sweet", "decorat")
_NATURE_WORDS = ("garden", "park", "beach", "rain", "tree", "flower", "walk", "morning", "sunrise", "sunset", "hill", "lake")
_HOME_WORDS = ("home", "house", "kitchen", "dinner", "lunch", "coffee", "tea", "cook", "mom", "amma", "appa", "family", "laugh", "talk", "story")


def _detect_theme(text: str) -> str:
    low = (text or "").lower()
    if any(w in low for w in _FESTIVE_WORDS):
        return "festive_glow"
    if any(w in low for w in _NATURE_WORDS):
        return "nature_serenity"
    if any(w in low for w in _HOME_WORDS):
        return "warm_home"
    return "golden_memory"


def build_scripted_memory_scenes(
    *,
    patient_name: str,
    line1: str,
    line2: str = "",
    language: str = "en",
    emotional_tone: str = "loving",
    photo_memory_ids: list[str] | None = None,
) -> dict:
    lang = normalize_language(language)
    name = (patient_name or "").strip() or SUPPORTED_LANGUAGES[lang]["default_name"]
    clean_l1 = (line1 or "").strip()
    clean_l2 = (line2 or "").strip()
    tone = emotional_tone if emotional_tone in _REFLECTIONS[lang] else "loving"
    theme = _detect_theme(f"{clean_l1} {clean_l2}")
    photos = photo_memory_ids or []

    opener = _OPENERS[lang].format(name=name)
    reflection = _REFLECTIONS[lang][tone]
    closing = _CLOSINGS[lang].format(name=name)

    scenes = [
        {
            "index": 0,
            "memory_id": photos[0] if len(photos) > 0 else None,
            "scene_label": "Opening",
            "visual_theme": theme,
            "text": opener,
            "narration": opener,
            "start_seconds": 0,
            "duration_seconds": 5,
        },
        {
            "index": 1,
            "memory_id": photos[1] if len(photos) > 1 else (photos[0] if photos else None),
            "scene_label": "The Moment",
            "visual_theme": theme,
            "text": clean_l1,
            "narration": clean_l1,
            "start_seconds": 5,
            "duration_seconds": 6,
        },
    ]

    cursor = 11
    if clean_l2:
        scenes.append({
            "index": 2,
            "memory_id": photos[2] if len(photos) > 2 else (photos[0] if photos else None),
            "scene_label": "Cherished Detail",
            "visual_theme": "warm_home" if theme != "festive_glow" else "festive_glow",
            "text": clean_l2,
            "narration": clean_l2,
            "start_seconds": cursor,
            "duration_seconds": 6,
        })
        cursor += 6

    scenes.append({
        "index": len(scenes),
        "memory_id": photos[3] if len(photos) > 3 else None,
        "scene_label": "From Our Heart",
        "visual_theme": "golden_memory",
        "text": reflection,
        "narration": reflection,
        "start_seconds": cursor,
        "duration_seconds": 6,
    })
    cursor += 6

    scenes.append({
        "index": len(scenes),
        "memory_id": None,
        "scene_label": "With Love",
        "visual_theme": "starlight_calm",
        "text": closing,
        "narration": closing,
        "start_seconds": cursor,
        "duration_seconds": 5,
    })
    cursor += 5

    full_narration = " ".join(s["narration"] for s in scenes)
    title_snippet = clean_l1[:48].rstrip(" .,!")
    return {
        "title": title_snippet or f"A Memory for {name}",
        "theme": theme,
        "scenes": scenes,
        "full_narration": full_narration,
        "duration_seconds": cursor,
        "language": lang,
    }
