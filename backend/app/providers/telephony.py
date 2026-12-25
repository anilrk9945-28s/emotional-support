"""Outbound IVR telephony adapter (Twilio / Exotel compatible).

Supports:
- Outbound automated calls for keypad phones
- Pre-generated family-voice audio playback via TwiML <Play> (with TTS <Say> fallback)
- DTMF responses: 1=Taken, 2=Not taken, 3=Remind later
- Call status callbacks and retry tracking
"""
import xml.sax.saxutils as saxutils
import requests
from app.providers.base import ProviderResult
from app.i18n.translations import SUPPORTED_LANGUAGES, IVR_PROMPTS, normalize_language


class TelephonyProviderAdapter:
    def __init__(
        self,
        provider: str,
        api_key: str,
        api_secret: str,
        from_number: str,
        public_backend_url: str,
    ):
        self.provider = (provider or "twilio").lower()
        self.api_key = (api_key or "").strip()
        self.api_secret = (api_secret or "").strip()
        self.from_number = (from_number or "").strip()
        self.public_backend_url = (public_backend_url or "http://localhost:5000").rstrip("/")

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_secret and self.from_number)

    def place_outbound_call(self, to_number: str, event_id: str) -> ProviderResult:
        if not self.is_configured:
            return ProviderResult(
                ok=False,
                status="unconfigured",
                provider=self.provider,
                message=(
                    f"Telephony IVR provider ({self.provider}) is not configured. Set "
                    "TELEPHONY_PROVIDER_API_KEY, TELEPHONY_PROVIDER_API_SECRET, and "
                    "TELEPHONY_FROM_NUMBER in backend .env. Outbound call was NOT placed."
                ),
            )

        twiml_url = f"{self.public_backend_url}/api/webhooks/telephony/ivr/{event_id}"
        status_url = f"{self.public_backend_url}/api/webhooks/telephony/status"

        if self.provider == "twilio":
            try:
                resp = requests.post(
                    f"https://api.twilio.com/2010-04-01/Accounts/{self.api_key}/Calls.json",
                    auth=(self.api_key, self.api_secret),
                    data={
                        "To": to_number,
                        "From": self.from_number,
                        "Url": twiml_url,
                        "Method": "POST",
                        "StatusCallback": status_url,
                        "StatusCallbackEvent": ["initiated", "ringing", "answered", "completed"],
                        "StatusCallbackMethod": "POST",
                    },
                    timeout=20,
                )
                if resp.status_code >= 400:
                    return ProviderResult(
                        ok=False,
                        status="failed",
                        provider=self.provider,
                        message=f"Twilio call error (HTTP {resp.status_code}): {resp.text[:300]}",
                    )
                payload = resp.json()
                return ProviderResult(
                    ok=True,
                    status="initiated",
                    provider=self.provider,
                    external_id=payload.get("sid"),
                    message="Outbound IVR call initiated via provider.",
                    data=payload,
                )
            except requests.RequestException as exc:
                return ProviderResult(
                    ok=False,
                    status="failed",
                    provider=self.provider,
                    message=f"Telephony connection error: {exc}",
                )

        return ProviderResult(
            ok=False,
            status="unconfigured",
            provider=self.provider,
            message=f"Unsupported TELEPHONY_PROVIDER '{self.provider}'.",
        )

    def build_ivr_twiml(
        self,
        event_id: str,
        message_text: str,
        language: str,
        signed_audio_url: str | None = None,
    ) -> str:
        lang = normalize_language(language)
        tts_lang = SUPPORTED_LANGUAGES[lang]["tts_code"]
        prompts = IVR_PROMPTS[lang]
        action_url = saxutils.escape(
            f"{self.public_backend_url}/api/webhooks/telephony/dtmf/{event_id}"
        )
        safe_msg = saxutils.escape(message_text)
        safe_menu = saxutils.escape(prompts["menu"])
        safe_invalid = saxutils.escape(prompts["invalid"])

        if signed_audio_url:
            media_tag = f"<Play>{saxutils.escape(signed_audio_url)}</Play>"
        else:
            media_tag = f'<Say language="{tts_lang}">{safe_msg}</Say>'

        return (
            '<?xml version="1.0" encoding="UTF-8"?>'
            "<Response>"
            f'<Gather numDigits="1" timeout="10" action="{action_url}" method="POST">'
            f"{media_tag}"
            f'<Pause length="1"/>'
            f'<Say language="{tts_lang}">{safe_menu}</Say>'
            "</Gather>"
            f'<Say language="{tts_lang}">{safe_invalid}</Say>'
            f'<Redirect method="POST">{saxutils.escape(f"{self.public_backend_url}/api/webhooks/telephony/ivr/{event_id}")}</Redirect>'
            "</Response>"
        )

    def build_dtmf_reply_twiml(self, response_type: str, language: str) -> str:
        lang = normalize_language(language)
        tts_lang = SUPPORTED_LANGUAGES[lang]["tts_code"]
        prompts = IVR_PROMPTS[lang]
        key = {
            "taken": "ack_taken",
            "not_taken": "ack_not_taken",
            "remind_later": "ack_later",
        }.get(response_type, "invalid")
        say_text = saxutils.escape(prompts[key])
        return (
            '<?xml version="1.0" encoding="UTF-8"?>'
            "<Response>"
            f'<Say language="{tts_lang}">{say_text}</Say>'
            "<Hangup/>"
            "</Response>"
        )
