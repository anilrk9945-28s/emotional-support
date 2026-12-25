"""Natural, culturally respectful multilingual content for CareBridge AI.

Supports:
- en (English)
- kn (Kannada - ಕನ್ನಡ)
- hi (Hindi - हिन्दी)
- ta (Tamil - தமிழ்)
- te (Telugu - తెలుగు)

Phrasing is written naturally and warmly in each language (not word-for-word translation).
Never includes manipulative, frightening, or guilt-inducing messages.
"""

SUPPORTED_LANGUAGES = {
    "en": {"code": "en", "name": "English", "native_name": "English", "tts_code": "en-IN", "default_name": "Amma"},
    "kn": {"code": "kn", "name": "Kannada", "native_name": "ಕನ್ನಡ", "tts_code": "kn-IN", "default_name": "ಅಮ್ಮಾ"},
    "hi": {"code": "hi", "name": "Hindi", "native_name": "हिन्दी", "tts_code": "hi-IN", "default_name": "माँ"},
    "ta": {"code": "ta", "name": "Tamil", "native_name": "தமிழ்", "tts_code": "ta-IN", "default_name": "அம்மா"},
    "te": {"code": "te", "name": "Telugu", "native_name": "తెలుగు", "tts_code": "te-IN", "default_name": "అమ్మా"},
}

EMOTIONAL_TONES = [
    "loving",
    "caring",
    "encouraging",
    "calm",
    "cheerful",
    "warm_respectful",
    "gentle_reassuring",
    "playful_joyful",
]

# Multiple natural variations per language + time slot to avoid repetitive messages.
REMINDER_TEMPLATES = {
    "en": {
        "morning": [
            "Good morning, {name}! It is time for your morning medicine ({medicine}). Please take it according to your doctor's instructions. Wishing you a peaceful, healthy day. We love you!",
            "Warm morning wishes, {name}. Just a gentle reminder for your morning medicine ({medicine}). Have some water, follow your prescribed schedule, and smile today.",
            "Hello {name}, hope you slept well! Please remember your morning dose of {medicine} as guided by your doctor. Thinking of you with lots of love.",
        ],
        "afternoon": [
            "Good afternoon, {name}! Have you had your lunch? Please remember your scheduled afternoon medicine ({medicine}). Take care of yourself!",
            "Hope you are having a restful afternoon, {name}. It is time for your {medicine}, just as your doctor advised. We are always rooting for your health.",
            "Hello {name}, sending a warm afternoon hug. Whenever you are comfortable after your meal, please take your {medicine} as prescribed.",
        ],
        "evening": [
            "Good evening, {name}! Your evening medicine ({medicine}) is due now. Please follow your prescribed schedule. We are always thinking of you.",
            "Hope your evening is calm and pleasant, {name}. Here is a gentle reminder to take your {medicine} as instructed by your doctor.",
            "Warm evening greetings, {name}. Please take a quiet moment for your evening medicine ({medicine}). Sending love from our home to yours.",
        ],
        "night": [
            "Good night, {name}! Before you rest, please remember your scheduled night medicine ({medicine}). Sleep comfortably and take care. We love you!",
            "Time to wind down gently, {name}. Please follow your doctor's instructions for your night medicine ({medicine}). Wishing you sweet dreams.",
            "Peaceful evening, {name}. Just checking in to remind you about your night medicine ({medicine}). Rest well tonight.",
        ],
        "custom": [
            "Hello {name}, this is a gentle family reminder for your scheduled medicine ({medicine}). Please take it as instructed by your doctor. We care about you deeply.",
            "Warm hello, {name}. Whenever you are ready, please remember your {medicine} according to your prescribed schedule. Sending you love today.",
        ],
    },
    "kn": {
        "morning": [
            "ಶುಭೋದಯ {name}! ನಿಮ್ಮ ಬೆಳಗಿನ ಮಾತ್ರೆ ({medicine}) ತೆಗೆದುಕೊಳ್ಳುವ ಸಮಯವಾಗಿದೆ. ವೈದ್ಯರು ಹೇಳಿದಂತೆ ತೆಗೆದುಕೊಳ್ಳಿ. ಇಂದಿನ ದಿನ ನಿಮಗೆ ಆರೋಗ್ಯಕರವಾಗಿರಲಿ. ನಾವೆಲ್ಲರೂ ನಿಮ್ಮನ್ನು ತುಂಬಾ ಪ್ರೀತಿಸುತ್ತೇವೆ!",
            "ಚೆನ್ನಾಗಿ ನಿದ್ದೆ ಮಾಡಿದ್ರಾ {name}? ಬೆಳಗಿನ ತಿಂಡಿಯ ಜೊತೆ ನಿಮ್ಮ {medicine} ತೆಗೆದುಕೊಳ್ಳಲು ಮರೆಯಬೇಡಿ. ನಿಮ್ಮ ಆರೋಗ್ಯವೇ ನಮಗೆ ಮುಖ್ಯ. ಶುಭ ದಿನ!",
            "ನಮಸ್ಕಾರ {name}, ಪ್ರೀತಿಯ ಶುಭೋದಯ. ವೈದ್ಯರ ಸಲಹೆಯಂತೆ ಈಗ ನಿಮ್ಮ ಬೆಳಗಿನ ಮಾತ್ರೆ ({medicine}) ತೆಗೆದುಕೊಳ್ಳಿ. ಯಾವಾಗಲೂ ನಗುತ್ತಾ ಇರಿ.",
        ],
        "afternoon": [
            "ಶುಭ ಮಧ್ಯಾಹ್ನ {name}! ಊಟ ಆಯ್ತಾ? ಮಧ್ಯಾಹ್ನದ ಮಾತ್ರೆ ({medicine}) ತೆಗೆದುಕೊಳ್ಳುವ ಸಮಯವಾಗಿದೆ. ಚೆನ್ನಾಗಿ ವಿಶ್ರಾಂತಿ ತೆಗೆದುಕೊಳ್ಳಿ.",
            "{name}, ಮಧ್ಯಾಹ್ನದ ಪ್ರೀತಿಯ ನಮಸ್ಕಾರ. ವೈದ್ಯರು ಸೂಚಿಸಿದಂತೆ ನಿಮ್ಮ {medicine} ತೆಗೆದುಕೊಳ್ಳಿ. ನಿಮ್ಮ ಬಗ್ಗೆ ಯಾವಾಗಲೂ ಯೋಚಿಸುತ್ತಿರುತ್ತೇವೆ.",
            "ನಮಸ್ಕಾರ {name}, ಊಟದ ನಂತರ ಆರಾಮವಾಗಿ ನಿಮ್ಮ ಮಧ್ಯಾಹ್ನದ ಮಾತ್ರೆ ({medicine}) ತೆಗೆದುಕೊಳ್ಳಲು ನೆನಪಿಸುತ್ತಿದ್ದೇವೆ. ಜಾಗ್ರತೆಯಿಂದ ಇರಿ.",
        ],
        "evening": [
            "ಶುಭ ಸಂಜೆ {name}! ಸಂಜೆಯ ಮಾತ್ರೆ ({medicine}) ತೆಗೆದುಕೊಳ್ಳುವ ಸಮಯವಾಗಿದೆ. ವೈದ್ಯರ ಸೂಚನೆಯಂತೆ ತೆಗೆದುಕೊಳ್ಳಿ. ನಾವೆಲ್ಲರೂ ನಿಮ್ಮೊಂದಿಗಿದ್ದೇವೆ.",
            "{name}, ಸಂಜೆಯ ಕಾಫಿ ಆಯ್ತಾ? ನಿಮ್ಮ ಸಂಜೆಯ {medicine} ತೆಗೆದುಕೊಳ್ಳಲು ಮರೆಯಬೇಡಿ. ಶಾಂತಿಯುತ ಸಂಜೆ ನಿಮದಾಗಲಿ.",
            "ಪ್ರೀತಿಯ {name}, ನಿಮ್ಮ ಆರೋಗ್ಯ ಚೆನ್ನಾಗಿರಲಿ ಎಂದು ಆಶಿಸುತ್ತಾ ಸಂಜೆಯ ಮಾತ್ರೆ ({medicine}) ನೆನಪಿಸುತ್ತಿದ್ದೇವೆ. ತುಂಬಾ ಪ್ರೀತಿ!",
        ],
        "night": [
            "ಶುಭ ರಾತ್ರಿ {name}! ಮಲಗುವ ಮೊದಲು ನಿಮ್ಮ ರಾತ್ರಿಯ ಮಾತ್ರೆ ({medicine}) ತೆಗೆದುಕೊಳ್ಳಿ. ನೆಮ್ಮದಿಯಿಂದ ನಿದ್ದೆ ಮಾಡಿ. ನಾವೆಲ್ಲರೂ ನಿಮ್ಮನ್ನು ಪ್ರೀತಿಸುತ್ತೇವೆ.",
            "{name}, ವಿಶ್ರಾಂತಿ ಪಡೆಯುವ ಸಮಯವಾಗಿದೆ. ವೈದ್ಯರ ಸಲಹೆಯಂತೆ ನಿಮ್ಮ ರಾತ್ರಿಯ {medicine} ತೆಗೆದುಕೊಂಡು ಆರಾಮವಾಗಿ ಮಲಗಿ. ಶುಭ ರಾತ್ರಿ!",
            "ನಮಸ್ಕಾರ {name}, ರಾತ್ರಿಯ ಮಾತ್ರೆ ({medicine}) ನೆನಪಿಸುತ್ತಿದ್ದೇವೆ. ಚೆನ್ನಾಗಿ ನಿದ್ದೆ ಮಾಡಿ, ನಾಳೆ ಮತ್ತೆ ಮಾತನಾಡೋಣ.",
        ],
        "custom": [
            "ನಮಸ್ಕಾರ {name}, ನಿಮ್ಮ ನಿಗದಿತ ಮಾತ್ರೆ ({medicine}) ತೆಗೆದುಕೊಳ್ಳುವ ಸಮಯವಾಗಿದೆ. ವೈದ್ಯರ ಸಲಹೆಯಂತೆ ತೆಗೆದುಕೊಳ್ಳಿ. ನಿಮ್ಮ ಬಗ್ಗೆ ನಮಗೆ ತುಂಬಾ ಕಾಳಜಿ ಇದೆ.",
            "ಪ್ರೀತಿಯ {name}, ನಿಮ್ಮ {medicine} ತೆಗೆದುಕೊಳ್ಳಲು ಇದೊಂದು ಪ್ರೀತಿಯ ನೆನಪು. ಆರೋಗ್ಯವಾಗಿರಿ, ಖುಷಿಯಾಗಿರಿ.",
        ],
    },
    "hi": {
        "morning": [
            "सुप्रभात {name}! अब आपकी सुबह की दवाई ({medicine}) लेने का समय हो गया है। कृपया डॉक्टर की सलाह के अनुसार ले लीजिए। आपका दिन शुभ और स्वस्थ हो। हम आपसे बहुत प्यार करते हैं!",
            "नमस्ते {name}, आशा है आपकी नींद अच्छी रही होगी। नाश्ते के बाद अपनी सुबह की दवाई ({medicine}) लेना न भूलिएगा। अपना ख्याल रखिए।",
            "प्यारी सुबह {name}! आपकी सेहत हमारे लिए सबसे प्यारी है। कृपया अपनी {medicine} समय पर ले लें। मुस्कुराते रहिए!",
        ],
        "afternoon": [
            "नमस्ते {name}! क्या आपने दोपहर का खाना खा लिया? अब आपकी दोपहर की दवाई ({medicine}) का समय है। कृपया अपना पूरा ध्यान रखिए।",
            "दोपहर का स्नेहभरा प्रणाम {name}। डॉक्टर के निर्देशानुसार अपनी {medicine} ले लीजिए और थोड़ा आराम भी कर लीजिए।",
            "{name}, हम सब आपको याद कर रहे हैं। खाने के बाद कृपया अपनी दोपहर की दवाई ({medicine}) लेना मत भूलिएगा।",
        ],
        "evening": [
            "शुभ संध्या {name}! आपकी शाम की दवाई ({medicine}) लेने का समय हो गया है। कृपया अपने निर्धारित समय के अनुसार इसे ले लें। हम हमेशा आपके साथ हैं।",
            "नमस्ते {name}, आशा है आपकी शाम सुखद है। यह बस एक प्यारी याद है कि अपनी शाम की {medicine} ले लीजिए।",
            "प्यारे {name}, चाय के समय के साथ अपनी शाम की दवाई ({medicine}) का ध्यान रखिएगा। ढेर सारा प्यार!",
        ],
        "night": [
            "शुभ रात्रि {name}! सोने से पहले अपनी रात की दवाई ({medicine}) लेना न भूलिए। आराम से सोइए और अपना ध्यान रखिए। हम आपसे बहुत प्यार करते हैं!",
            "नमस्ते {name}, अब आराम करने का समय है। डॉक्टर के कहे अनुसार अपनी रात की {medicine} लेकर चैन की नींद लीजिए।",
            "{name}, रात की प्यार भरी याद—कृपया अपनी {medicine} ले लें। मीठी नींद आए, कल फिर बात करेंगे।",
        ],
        "custom": [
            "नमस्ते {name}, यह आपकी निर्धारित दवाई ({medicine}) के लिए एक स्नेहपूर्ण याद है। कृपया डॉक्टर की सलाह के अनुसार ले लें।",
            "प्यारे {name}, जब आप सहज हों तो कृपया अपनी {medicine} ले लीजिएगा। हम हमेशा आपकी भलाई की कामना करते हैं।",
        ],
    },
    "ta": {
        "morning": [
            "காலை வணக்கம் {name}! உங்கள் காலை மருந்து ({medicine}) எடுத்துக்கொள்ளும் நேரம் வந்துவிட்டது. மருத்துவர் சொன்னபடி எடுத்துக்கொள்ளுங்கள். இன்று இனிய, ஆரோக்கியமான நாளாக அமையட்டும். அன்புடன் நாங்கள்!",
            "வணக்கம் {name}, நன்றாகத் தூங்கினீர்களா? காலை உணவிற்குப் பிறகு உங்கள் {medicine} மருந்தை மறக்காமல் எடுத்துக்கொள்ளுங்கள். உங்களை எப்போதும் நினைத்துக் கொண்டிருக்கிறோம்.",
            "இனிய காலை {name}! மருத்துவரின் அறிவுரைப்படி இப்போது உங்கள் காலை மருந்து ({medicine}) எடுத்துக்கொள்ளுங்கள். மகிழ்ச்சியாக இருங்கள்!",
        ],
        "afternoon": [
            "மதிய வணக்கம் {name}! மதிய உணவு சாப்பிட்டீர்களா? உங்கள் மதிய மருந்து ({medicine}) எடுத்துக்கொள்ளும் நேரம் இது. உடலை நன்றாகப் பார்த்துக்கொள்ளுங்கள்!",
            "அன்பான {name}, சாப்பிட்ட பிறகு மருத்துவர் கூறியபடி உங்கள் மதிய மருந்து ({medicine}) எடுத்துக்கொள்ளுங்கள். சிறிது ஓய்வெடுங்கள்.",
            "வணக்கம் {name}, உங்கள் நலன் எங்களுக்கு மிகவும் முக்கியம். மதிய மருந்து ({medicine}) எடுத்துக்கொள்ள மறக்காதீர்கள்.",
        ],
        "evening": [
            "மாலை வணக்கம் {name}! உங்கள் மாலை மருந்து ({medicine}) எடுத்துக்கொள்ளும் நேரம் வந்துவிட்டது. மருத்துவர் சொன்னபடி எடுத்துக்கொள்ளுங்கள். நாங்கள் எப்போதும் உங்கள் நினைவில் இருக்கிறோம்.",
            "{name}, அமைதியான மாலைப் பொழுதாக இருக்கட்டும். உங்கள் மாலை மருந்து ({medicine}) எடுத்துக்கொள்ள ஒரு அன்பான நினைவூட்டல்.",
            "அன்புள்ள {name}, மாலை தேநீருடன் உங்கள் {medicine} மருந்தையும் எடுத்துக்கொள்ளுங்கள். நிறைய அன்புடன்!",
        ],
        "night": [
            "இனிய இரவு {name}! தூங்கச் செல்லும் முன் உங்கள் இரவு மருந்து ({medicine}) எடுத்துக்கொள்ளுங்கள். நிம்மதியாகத் தூங்குங்கள். நாங்கள் உங்களை மிகவும் நேசிக்கிறோம்!",
            "வணக்கம் {name}, ஓய்வெடுக்கும் நேரம் இது. மருத்துவர் அறிவுரைப்படி இரவு மருந்து ({medicine}) எடுத்துக்கொண்டு நன்றாகத் தூங்குங்கள்.",
            "{name}, இரவின் அன்பான நினைவூட்டல். உங்கள் {medicine} மருந்தை எடுத்துக்கொண்டு இனிமையாகத் தூங்குங்கள்.",
        ],
        "custom": [
            "வணக்கம் {name}, உங்கள் மருந்து ({medicine}) எடுத்துக்கொள்ள இது ஒரு அன்பான குடும்ப நினைவூட்டல். மருத்துவர் சொன்னபடி எடுத்துக்கொள்ளுங்கள்.",
            "அன்புள்ள {name}, தயாரானதும் உங்கள் {medicine} மருந்தை எடுத்துக்கொள்ளுங்கள். உங்கள் ஆரோக்கியத்திற்காக எப்போதும் வேண்டிக்கொள்கிறோம்.",
        ],
    },
    "te": {
        "morning": [
            "శుభోదయం {name}! మీ ఉదయం మందు ({medicine}) వేసుకునే సమయం అయింది. దయచేసి డాక్టర్ చెప్పిన విధంగా వేసుకోండి. ఈ రోజు మీకు ఆరోగ్యంగా, సంతోషంగా ఉండాలి. మేము మిమ్మల్ని ఎంతో ప్రేమిస్తున్నాము!",
            "నమస్కారం {name}, బాగా నిద్రపోయారా? ఉదయం టిఫిన్ తర్వాత మీ {medicine} వేసుకోవడం మర్చిపోకండి. మీ ఆరోగ్యమే మాకు ముఖ్యం.",
            "ప్రేమపూర్వక శుభోదయం {name}! వైద్యుల సూచన ప్రకారం మీ ఉదయం మందు ({medicine}) వేసుకోండి. ఎల్లప్పుడూ నవ్వుతూ ఉండండి!",
        ],
        "afternoon": [
            "శుభ మధ్యాహ్నం {name}! భోజనం చేశారా? మీ మధ్యాహ్నం మందు ({medicine}) వేసుకునే సమయం అయింది. మీ ఆరోగ్యం జాగ్రత్తగా చూసుకోండి!",
            "{name}, భోజనం తర్వాత డాక్టర్ చెప్పిన విధంగా మీ మధ్యాహ్నం మందు ({medicine}) వేసుకోండి. కాసేపు విశ్రాంతి తీసుకోండి.",
            "నమస్కారం {name}, మేమంతా మిమ్మల్ని గుర్తుచేసుకుంటున్నాము. మీ {medicine} వేసుకోవడానికి ఇదొక ప్రేమపూర్వక జ్ఞాపిక.",
        ],
        "evening": [
            "శుభ సాయంత్రం {name}! మీ సాయంత్రం మందు ({medicine}) వేసుకునే సమయం అయింది. దయచేసి డాక్టర్ సూచించినట్లు వేసుకోండి. మేము ఎల్లప్పుడూ మీ గురించే ఆలోచిస్తుంటాము.",
            "{name}, ప్రశాంతమైన సాయంత్రం మీకు. మీ సాయంత్రం {medicine} వేసుకోవడం మర్చిపోవద్దు. ప్రేమతో మీ కుటుంబం.",
            "ప్రియమైన {name}, మీ ఆరోగ్యం బాగుండాలని కోరుకుంటూ సాయంత్రం మందు ({medicine}) గుర్తుచేస్తున్నాము.",
        ],
        "night": [
            "శుభ రాత్రి {name}! నిద్రపోయే ముందు మీ రాత్రి మందు ({medicine}) వేసుకోండి. హాయిగా నిద్రపోండి, జాగ్రత్తగా ఉండండి. మేము మిమ్మల్ని ఎంతో ప్రేమిస్తున్నాము!",
            "{name}, విశ్రాంతి తీసుకునే సమయం అయింది. డాక్టర్ సలహా ప్రకారం రాత్రి మందు ({medicine}) వేసుకొని సుఖంగా నిద్రపోండి.",
            "నమస్కారం {name}, రాత్రి మందు ({medicine}) గుర్తుచేస్తున్నాము. బాగా నిద్రపోండి, రేపు మళ్ళీ మాట్లాడుకుందాం.",
        ],
        "custom": [
            "నమస్కారం {name}, మీ సమయానికి వేసుకోవాల్సిన మందు ({medicine}) గుర్తుచేస్తున్నాము. డాక్టర్ సూచించినట్లు వేసుకోండి.",
            "ప్రియమైన {name}, మీకు అనుకూలంగా ఉన్నప్పుడు మీ {medicine} వేసుకోండి. మీపై మాకు ఎంతో ప్రేమ ఉంది.",
        ],
    },
}

TONE_ADDONS = {
    "en": {
        "loving": "Sending you all our love and warm wishes.",
        "caring": "Please take a glass of clean water and stay comfortable.",
        "encouraging": "You are doing wonderfully with your daily routine!",
        "calm": "Take your time, relax, and breathe easy.",
        "cheerful": "Hope something brings a big smile to your face today!",
        "warm_respectful": "Thank you for always inspiring our family with your strength and grace.",
        "gentle_reassuring": "There is no rush at all—we are right here thinking of you always.",
        "playful_joyful": "Take your tablets like a champion—and save your brightest smile for our next call!",
    },
    "kn": {
        "loving": "ನಮ್ಮೆಲ್ಲರ ಪ್ರೀತಿ ಮತ್ತು ಆಶೀರ್ವಾದ ಯಾವಾಗಲೂ ನಿಮ್ಮೊಂದಿಗಿದೆ.",
        "caring": "ದಯವಿಟ್ಟು ಕುಡಿಯುವ ನೀರು ತೆಗೆದುಕೊಂಡು ಆರಾಮವಾಗಿರಿ.",
        "encouraging": "ನೀವು ನಿಮ್ಮ ಆರೋಗ್ಯದ ಕಡೆ ತುಂಬಾ ಚೆನ್ನಾಗಿ ಗಮನ ಕೊಡುತ್ತಿದ್ದೀರಿ!",
        "calm": "ಆತಂಕಪಡಬೇಡಿ, ನಿಧಾನವಾಗಿ ಮತ್ತು ಶಾಂತಿಯಿಂದ ತೆಗೆದುಕೊಳ್ಳಿ.",
        "cheerful": "ಇಂದಿನ ದಿನ ನಿಮ್ಮ ಮುಖದಲ್ಲಿ ಸುಂದರವಾದ ನಗು ತರಲಿ!",
        "warm_respectful": "ನಿಮ್ಮ ಪ್ರೀತಿ ಮತ್ತು ಮಾರ್ಗದರ್ಶನ ನಮ್ಮ ಕುಟುಂಬಕ್ಕೆ ಯಾವಾಗಲೂ ಶಕ್ತಿ.",
        "gentle_reassuring": "ಯಾವುದೇ ಆತುರ ಬೇಡ, ನಾವು ಯಾವಾಗಲೂ ನಿಮ್ಮೊಂದಿಗಿದ್ದೇವೆ.",
        "playful_joyful": "ನಗುಮುಖದಿಂದ ಮಾತ್ರೆ ತೆಗೆದುಕೊಳ್ಳಿ, ಮುಂದಿನ ಕರೆಯಲ್ಲಿ ಖುಷಿಯಿಂದ ಮಾತನಾಡೋಣ!",
    },
    "hi": {
        "loving": "हम सबका ढेर सारा प्यार और आशीर्वाद आपके साथ है।",
        "caring": "कृपया साफ पानी के साथ आराम से ले लीजिए।",
        "encouraging": "आप अपनी सेहत का बहुत अच्छे से ध्यान रख रहे हैं!",
        "calm": "कोई जल्दी नहीं है, शांत मन से आराम से ले लें।",
        "cheerful": "आशा है आज कोई छोटी-सी बात आपको खूब खुश करे!",
        "warm_respectful": "आपका स्नेह और आशीर्वाद हमारे पूरे परिवार की सबसे बड़ी ताकत है।",
        "gentle_reassuring": "बिल्कुल जल्दी मत कीजिए, हम हर पल आपको प्यार से याद करते हैं।",
        "playful_joyful": "मुस्कुराते हुए अपनी दवाई ले लीजिए, फिर अगली कॉल पर ढेर सारी बातें करेंगे!",
    },
    "ta": {
        "loving": "எங்கள் அனைவரின் அன்பும் எப்போதும் உங்களுடன் இருக்கும்.",
        "caring": "தண்ணீருடன் நிதானமாக எடுத்துக்கொள்ளுங்கள்.",
        "encouraging": "நீங்கள் உங்கள் ஆரோக்கியத்தை மிகச் சிறப்பாகக் கவனித்து வருகிறீர்கள்!",
        "calm": "அவசரப்படாமல் அமைதியாக எடுத்துக்கொள்ளுங்கள்.",
        "cheerful": "இன்று உங்களுக்கு மகிழ்ச்சியான தருணங்கள் அமையட்டும்!",
        "warm_respectful": "உங்கள் அன்பும் ஆசீர்வாதமும் எப்போதும் எங்கள் குடும்பத்திற்கு பலம்.",
        "gentle_reassuring": "அவசரம் ஏதுமில்லை, நாங்கள் எப்போதும் உங்கள் நலனை நினைத்துக் கொண்டிருக்கிறோம்.",
        "playful_joyful": "சிரித்த முகத்துடன் மாத்திரை எடுத்துக்கொள்ளுங்கள், அடுத்த அழைப்பில் மகிழ்ச்சியாகப் பேசுவோம்!",
    },
    "te": {
        "loving": "మా అందరి ప్రేమ మరియు ఆశీస్సులు ఎల్లప్పుడూ మీతోనే ఉంటాయి.",
        "caring": "మంచి నీటితో సౌకర్యంగా వేసుకోండి.",
        "encouraging": "మీరు మీ ఆరోగ్యంపై చాలా చక్కగా శ్రద్ధ తీసుకుంటున్నారు!",
        "calm": "తొందర ఏమీ లేదు, ప్రశాంతంగా వేసుకోండి.",
        "cheerful": "ఈ రోజు మీకు ఎంతో సంతోషాన్ని తీసుకురావాలని కోరుకుంటున్నాము!",
        "warm_respectful": "మీ ప్రేమ మరియు ఆశీర్వాదం మా కుటుంబానికి ఎప్పటికీ బలం.",
        "gentle_reassuring": "ఎలాంటి తొందర లేదు, మేము ఎల్లప్పుడూ మీ క్షేమాన్ని కోరుకుంటాము.",
        "playful_joyful": "నవ్వుతూ మందు వేసుకోండి, తదుపరి కాల్‌లో ఆనందంగా మాట్లాడుకుందాం!",
    },
}

SMS_TEMPLATES = {
    "en": "CareBridge AI: Dear {name}, gentle reminder for your {slot} medicine ({medicine}). Follow your doctor's advice. Reply 1=Taken, 2=Not taken, 3=Remind later.",
    "kn": "CareBridge AI: ಪ್ರೀತಿಯ {name}, ನಿಮ್ಮ {slot} ಮಾತ್ರೆ ({medicine}) సమಯ. ವೈದ್ಯರ ಸಲಹೆಯಂತೆ ತೆಗೆದುಕೊಳ್ಳಿ. ಉತ್ತರಿಸಿ: 1=ತೆಗೆದುಕೊಂಡಿದ್ದೇನೆ, 2=ಇಲ್ಲ, 3=ನಂತರ.",
    "hi": "CareBridge AI: प्रिय {name}, आपकी {slot} की दवाई ({medicine}) का समय है। डॉक्टर की सलाह अनुसार लें। उत्तर दें: 1=ले ली, 2=नहीं ली, 3=बाद में।",
    "ta": "CareBridge AI: அன்புள்ள {name}, உங்கள் {slot} மருந்து ({medicine}) நேரம். 1=எடுத்துக்கொண்டேன், 2=இல்லை, 3=பின்னர் நினைவூட்டு.",
    "te": "CareBridge AI: ప్రియమైన {name}, మీ {slot} మందు ({medicine}) సమయం. 1=వేసుకున్నాను, 2=లేదు, 3=తర్వాత గుర్తుచేయి.",
}

# Minor script fix for Kannada word "సమಯ" -> "ಸಮಯ"
SMS_TEMPLATES["kn"] = "CareBridge AI: ಪ್ರೀತಿಯ {name}, ನಿಮ್ಮ {slot} ಮಾತ್ರೆ ({medicine}) ಸಮಯವಾಗಿದೆ. ವೈದ್ಯರ ಸಲಹೆಯಂತೆ ತೆಗೆದುಕೊಳ್ಳಿ. ಉತ್ತರಿಸಿ: 1=ತೆಗೆದುಕೊಂಡಿದ್ದೇನೆ, 2=ಇಲ್ಲ, 3=ನಂತರ."

IVR_PROMPTS = {
    "en": {
        "menu": "Press 1 if you have taken your medicine. Press 2 if you have not taken it. Press 3 to be reminded again later.",
        "ack_taken": "Thank you! We have noted that you reported taking your medicine. Take care and stay well!",
        "ack_not_taken": "Thank you for letting us know. We will gently notify your family so they can check in with you.",
        "ack_later": "No problem at all. We will send you another gentle reminder shortly.",
        "invalid": "Sorry, we did not catch that choice. Let us repeat the options.",
    },
    "kn": {
        "menu": "ನೀವು ಮಾತ್ರೆ ತೆಗೆದುಕೊಂಡಿದ್ದರೆ 1 ಒತ್ತಿರಿ. ತೆಗೆದುಕೊಂಡಿಲ್ಲವಾದರೆ 2 ಒತ್ತಿರಿ. ಸ್ವಲ್ಪ ಸಮಯದ ನಂತರ ಮತ್ತೆ ನೆನಪಿಸಲು 3 ಒತ್ತಿರಿ.",
        "ack_taken": "ಧನ್ಯವಾದಗಳು! ನೀವು ಮಾತ್ರೆ ತೆಗೆದುಕೊಂಡಿರುವುದನ್ನು ದಾಖಲಿಸಿದ್ದೇವೆ. ಚೆನ್ನಾಗಿ ಇರಿ!",
        "ack_not_taken": "ತಿಳಿಸಿದಕ್ಕೆ ಧನ್ಯವಾದಗಳು. ನಿಮ್ಮ ಕುಟುಂಬದವರಿಗೆ ನಾವು ಮಾಹಿತಿ ನೀಡುತ್ತೇವೆ.",
        "ack_later": "ಪರವಾಗಿಲ್ಲ, ಸ್ವಲ್ಪ ಸಮಯದ ನಂತರ ಮತ್ತೆ ಪ್ರೀತಿಯಿಂದ ನೆನಪಿಸುತ್ತೇವೆ.",
        "invalid": "ಕ್ಷಮಿಸಿ, ಆಯ್ಕೆ ಸ್ಪಷ್ಟವಾಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
    },
    "hi": {
        "menu": "यदि आपने अपनी दवाई ले ली है तो 1 दबाएं। यदि नहीं ली है तो 2 दबाएं। थोड़ी देर बाद याद दिलाने के लिए 3 दबाएं।",
        "ack_taken": "धन्यवाद! हमने आपका उत्तर दर्ज कर लिया है। अपना ध्यान रखिए!",
        "ack_not_taken": "बताने के लिए धन्यवाद। हम आपके परिवार को सूचित कर देंगे ताकि वे आपसे बात कर सकें।",
        "ack_later": "कोई बात नहीं, थोड़ी देर बाद हम आपको फिर से याद दिलाएंगे।",
        "invalid": "क्षमा करें, यह विकल्प समझ नहीं आया। कृपया फिर से सुनिए।",
    },
    "ta": {
        "menu": "மருந்து எடுத்துக்கொண்டிருந்தால் 1 ஐ அழுத்தவும். எடுக்கவில்லை என்றால் 2 ஐ அழுத்தவும். பிறகு நினைவூட்ட 3 ஐ அழுத்தவும்.",
        "ack_taken": "நன்றி! உங்கள் பதிலைப் பதிவு செய்துவிட்டோம். நலமாக இருங்கள்!",
        "ack_not_taken": "தகவல் அளித்ததற்கு நன்றி. உங்கள் குடும்பத்தினருக்குத் தகவல் தெரிவிக்கிறோம்.",
        "ack_later": "பரவாயில்லை, சிறிது நேரத்தில் மீண்டும் நினைவூட்டுகிறோம்.",
        "invalid": "மன்னிக்கவும், அந்தத் தேர்வு புரியவில்லை. மீண்டும் கேளுங்கள்.",
    },
    "te": {
        "menu": "మీరు మందు వేసుకుంటే 1 నొక్కండి. వేసుకోకపోతే 2 నొక్కండి. కొద్దిసేపటి తర్వాత మళ్ళీ గుర్తుచేయడానికి 3 నొక్కండి.",
        "ack_taken": "ధన్యవాదాలు! మీ సమాచారాన్ని నమోదు చేశాము. జాగ్రత్తగా ఉండండి!",
        "ack_not_taken": "చెప్పినందుకు ధన్యవాదాలు. మీ కుటుంబ సభ్యులకు తెలియజేస్తాము.",
        "ack_later": "పర్వాలేదు, కొద్దిసేపటి తర్వాత మళ్ళీ గుర్తుచేస్తాము.",
        "invalid": "క్షమించండి, ఆ ఎంపిక అర్థం కాలేదు. దయచేసి మళ్ళీ వినండి.",
    },
}

VIDEO_NARRATION_TEMPLATES = {
    "en": "Remember these beautiful moments we shared together? Every memory with you is special to us. Keep smiling and take care of yourself, {name}. We love you!",
    "kn": "ನಾವು ಒಟ್ಟಿಗೆ ಕಳೆದ ಈ ಸುಂದರ ಕ್ಷಣಗಳು ನೆನಪಿದೆಯೇ {name}? ನಿಮ್ಮೊಂದಿಗಿರುವ ಪ್ರತಿಯೊಂದು ನೆನಪೂ ನಮಗೆ ಅಮೂಲ್ಯ. ಯಾವಾಗಲೂ ನಗುತ್ತಾ ಆರೋಗ್ಯವಾಗಿರಿ. ನಾವೆಲ್ಲರೂ ನಿಮ್ಮನ್ನು ತುಂಬಾ ಪ್ರೀತಿಸುತ್ತೇವೆ!",
    "hi": "क्या आपको ये प्यारे पल याद हैं जो हमने साथ बिताए थे {name}? आपके साथ जुड़ी हर याद हमारे लिए बेहद खास है। हमेशा मुस्कुराते रहिए और अपना ख्याल रखिए। हम आपसे बहुत प्यार करते हैं!",
    "ta": "நாம் ஒன்றாகக் கழித்த இந்த அழகிய தருணங்கள் நினைவிருக்கிறதா {name}? உங்களுடன் இருக்கும் ஒவ்வொரு நினைவும் எங்களுக்கு மிகவும் சிறப்பு. எப்போதும் சிரித்தபடி நலமாக இருங்கள்!",
    "te": "మనం కలిసి గడిపిన ఈ అందమైన క్షణాలు గుర్తున్నాయా {name}? మీతో ఉన్న ప్రతి జ్ఞాపకం మాకు ఎంతో ప్రత్యేకం. ఎల్లప్పుడూ నవ్వుతూ ఆరోగ్యంగా ఉండండి. మేము మిమ్మల్ని ఎంతో ప్రేమిస్తున్నాము!",
}

SLOT_LABELS = {
    "en": {"morning": "morning", "afternoon": "afternoon", "evening": "evening", "night": "night", "custom": "scheduled"},
    "kn": {"morning": "ಬೆಳಗಿನ", "afternoon": "ಮಧ್ಯಾಹ್ನದ", "evening": "ಸಂಜೆಯ", "night": "రాత్రి", "custom": "ನಿಗದಿತ"},
    "hi": {"morning": "सुबह", "afternoon": "दोपहर", "evening": "शाम", "night": "रात", "custom": "निर्धारित"},
    "ta": {"morning": "காலை", "afternoon": "மதிய", "evening": "மாலை", "night": "இரவு", "custom": "திட்டமிட்ட"},
    "te": {"morning": "ఉదయం", "afternoon": "మధ్యాహ్నం", "evening": "సాయంత్రం", "night": "రాత్రి", "custom": "నిర్ణీత"},
}
SLOT_LABELS["kn"]["night"] = "ರಾತ್ರಿಯ"

PATIENT_UI_STRINGS = {
    "en": {
        "greeting": "Hello",
        "today_reminders": "Today's Medicines",
        "listen_voice": "Listen to Family Voice",
        "taken_btn": "I Took My Medicine",
        "not_taken_btn": "Not Taken Yet",
        "later_btn": "Remind Me Later",
        "memories": "Family Memories",
        "contact_family": "Call My Family",
        "sos": "Emergency SOS",
        "history": "My History",
        "no_reminders": "No scheduled reminders right now. Rest peacefully!",
        "thank_you_taken": "Thank you! We recorded that you reported taking your medicine.",
        "reported_note": "Patient-reported acknowledgment (not medically verified ingestion).",
    },
    "kn": {
        "greeting": "ನಮಸ್ಕಾರ",
        "today_reminders": "ಇಂದಿನ ಮಾತ್ರೆಗಳು",
        "listen_voice": "ಕುಟುಂಬದ ಧ್ವನಿ ಕೇಳಿ",
        "taken_btn": "ನಾನು ಮಾತ್ರೆ ತೆಗೆದುಕೊಂಡೆ",
        "not_taken_btn": "ಇನ್ನೂ ತೆಗೆದುಕೊಂಡಿಲ್ಲ",
        "later_btn": "ಸ್ವಲ್ಪ ಸಮಯದ ನಂತರ ನೆನಪಿಸಿ",
        "memories": "ಕುಟುಂಬದ ನೆನಪುಗಳು",
        "contact_family": "ಕುಟುಂಬಕ್ಕೆ ಕರೆ ಮಾಡಿ",
        "sos": "ತುರ್ತು ಸಹಾಯ (SOS)",
        "history": "ನನ್ನ ಇತಿಹಾಸ",
        "no_reminders": "ಈಗ ಯಾವುದೇ ನಿಗದಿತ ಮಾತ್ರೆ ಇಲ್ಲ. ಆರಾಮವಾಗಿರಿ!",
        "thank_you_taken": "ಧನ್ಯವಾದಗಳು! ನೀವು ಮಾತ್ರೆ ತೆಗೆದುಕೊಂಡಿರುವುದನ್ನು ದಾಖಲಿಸಲಾಗಿದೆ.",
        "reported_note": "ರೋಗಿಯೇ ತಿಳಿಸಿದ ಮಾಹಿತಿ (ವೈದ್ಯಕೀಯವಾಗಿ ದೃಢಪಡಿಸಿದ ಸೇವನೆಯಲ್ಲ).",
    },
    "hi": {
        "greeting": "नमस्ते",
        "today_reminders": "आज की दवाइयाँ",
        "listen_voice": "परिवार की आवाज़ सुनें",
        "taken_btn": "मैंने दवाई ले ली",
        "not_taken_btn": "अभी नहीं ली",
        "later_btn": "बाद में याद दिलाएं",
        "memories": "परिवार की यादें",
        "contact_family": "परिवार को कॉल करें",
        "sos": "आपातकालीन सहायता (SOS)",
        "history": "मेरा इतिहास",
        "no_reminders": "अभी कोई निर्धारित दवाई नहीं है। आराम से रहिए!",
        "thank_you_taken": "धन्यवाद! हमने दर्ज कर लिया है कि आपने दवाई ले ली है।",
        "reported_note": "मरीज़ द्वारा दी गई जानकारी (चिकित्सीय रूप से सत्यापित नहीं)।",
    },
    "ta": {
        "greeting": "வணக்கம்",
        "today_reminders": "இன்றைய மருந்துகள்",
        "listen_voice": "குடும்ப குரலைக் கேளுங்கள்",
        "taken_btn": "மருந்து எடுத்துக்கொண்டேன்",
        "not_taken_btn": "இன்னும் எடுக்கவில்லை",
        "later_btn": "பின்னர் நினைவூட்டுங்கள்",
        "memories": "குடும்ப நினைவுகள்",
        "contact_family": "குடும்பத்தை அழைக்கவும்",
        "sos": "அவசர உதவி (SOS)",
        "history": "எனது வரலாறு",
        "no_reminders": "இப்போது மருந்து நேரம் இல்லை. நிம்மதியாக ஓய்வெடுங்கள்!",
        "thank_you_taken": "நன்றி! மருந்து எடுத்துக்கொண்டதாகப் பதிவு செய்துள்ளோம்.",
        "reported_note": "நோயாளி தெரிவித்த தகவல் (மருத்துவ ரீதியாக உறுதிப்படுத்தப்பட்டது அல்ல).",
    },
    "te": {
        "greeting": "నమస్కారం",
        "today_reminders": "నేటి మందులు",
        "listen_voice": "కుటుంబ స్వరం వినండి",
        "taken_btn": "నేను మందు వేసుకున్నాను",
        "not_taken_btn": "ఇంకా వేసుకోలేదు",
        "later_btn": "తర్వాత గుర్తుచేయండి",
        "memories": "కుటుంబ జ్ఞాపకాలు",
        "contact_family": "కుటుంబానికి కాల్ చేయండి",
        "sos": "అత్యవసర సహాయం (SOS)",
        "history": "నా చరిత్ర",
        "no_reminders": "ఇప్పుడు మందు వేసుకునే సమయం లేదు. విశ్రాంతి తీసుకోండి!",
        "thank_you_taken": "ధన్యవాదాలు! మీరు మందు వేసుకున్నట్లు నమోదు చేశాము.",
        "reported_note": "రోగి స్వయంగా తెలిపిన సమాచారం (వైద్యపరంగా ధృవీకరించబడింది కాదు).",
    },
}


def normalize_language(lang: str) -> str:
    code = (lang or "en").strip().lower()
    return code if code in SUPPORTED_LANGUAGES else "en"
