"""Voice cloning & TTS provider adapter (ElevenLabs-compatible).

Honest behavior:
- Never exposes API keys to the frontend.
- Never fabricates a successful voice clone when credentials are absent.
- Supports deletion/revocation of remote voice models when configured.
"""
import requests
from typing import List, Tuple
from app.providers.base import ProviderResult


class VoiceProviderAdapter:
    def __init__(
        self,
        provider: str,
        api_key: str,
        base_url: str,
        default_tts_model: str,
        enabled: bool = True,
    ):
        self.provider = (provider or "elevenlabs").lower()
        self.api_key = (api_key or "").strip()
        self.base_url = (base_url or "https://api.elevenlabs.io/v1").rstrip("/")
        self.default_tts_model = default_tts_model or "eleven_multilingual_v2"
        self.enabled = bool(enabled)

    @property
    def is_configured(self) -> bool:
        return self.enabled and bool(self.api_key)

    def verify_connection(self) -> ProviderResult:
        """NON-destructive ElevenLabs API key verification — NEVER clones or generates audio."""
        if not self.enabled:
            return ProviderResult(
                ok=False,
                status="disabled",
                provider=self.provider,
                message="Voice Cloning (ElevenLabs) is disabled (VOICE_ENABLED=false).",
            )
        if not self.api_key:
            return ProviderResult(
                ok=False,
                status="needs_credentials",
                provider=self.provider,
                message="Missing VOICE_PROVIDER_API_KEY in backend .env.",
            )
        if self.provider == "elevenlabs":
            try:
                resp = requests.get(
                    f"{self.base_url}/user",
                    headers={"xi-api-key": self.api_key},
                    timeout=15,
                )
                if resp.status_code == 200:
                    return ProviderResult(
                        ok=True,
                        status="connected",
                        provider=self.provider,
                        message="ElevenLabs API key verified successfully! (No voice was cloned or generated.)",
                    )
                return ProviderResult(
                    ok=False,
                    status="connection_failed",
                    provider=self.provider,
                    message=f"ElevenLabs rejected the API key (HTTP {resp.status_code}). Check VOICE_PROVIDER_API_KEY.",
                )
            except requests.RequestException as exc:
                return ProviderResult(
                    ok=False,
                    status="connection_failed",
                    provider=self.provider,
                    message=f"Could not reach ElevenLabs API: {exc}",
                )
        return ProviderResult(
            ok=False,
            status="needs_credentials",
            provider=self.provider,
            message=f"Unsupported VOICE_PROVIDER '{self.provider}'.",
        )

    def clone_voice(
        self,
        name: str,
        description: str,
        audio_files: List[Tuple[str, bytes, str]],
    ) -> ProviderResult:
        if not self.is_configured:
            return ProviderResult(
                ok=False,
                status="unconfigured",
                provider=self.provider,
                message=(
                    "Voice cloning API is not configured. Set VOICE_PROVIDER_API_KEY in backend .env "
                    "to create an authorized cloned voice model. Your recording is safely stored privately."
                ),
            )

        if self.provider == "elevenlabs":
            try:
                files = [
                    ("files", (fname, content, mime))
                    for fname, content, mime in audio_files
                ]
                resp = requests.post(
                    f"{self.base_url}/voices/add",
                    headers={"xi-api-key": self.api_key},
                    data={"name": name, "description": description},
                    files=files,
                    timeout=60,
                )
                if resp.status_code >= 400:
                    return ProviderResult(
                        ok=False,
                        status="failed",
                        provider=self.provider,
                        message=f"Voice provider returned HTTP {resp.status_code}: {resp.text[:300]}",
                    )
                payload = resp.json()
                voice_id = payload.get("voice_id")
                if not voice_id:
                    return ProviderResult(
                        ok=False,
                        status="failed",
                        provider=self.provider,
                        message="Voice provider did not return a voice_id.",
                    )
                return ProviderResult(
                    ok=True,
                    status="ready",
                    provider=self.provider,
                    external_id=voice_id,
                    message="Authorized voice model created via provider.",
                    data=payload,
                )
            except requests.RequestException as exc:
                return ProviderResult(
                    ok=False,
                    status="failed",
                    provider=self.provider,
                    message=f"Voice provider connection error: {exc}",
                )

        return ProviderResult(
            ok=False,
            status="unconfigured",
            provider=self.provider,
            message=f"Unsupported VOICE_PROVIDER '{self.provider}'. Configure 'elevenlabs' or implement an adapter.",
        )

    def synthesize_speech(
        self,
        text: str,
        provider_voice_id: str | None = None,
        language: str = "en",
    ) -> ProviderResult:
        if not self.is_configured:
            return ProviderResult(
                ok=False,
                status="unconfigured",
                provider=self.provider,
                message=(
                    "Text-to-Speech provider is not configured. Set VOICE_PROVIDER_API_KEY / TTS_PROVIDER_API_KEY "
                    "in backend .env to generate audio files. Browser read-aloud remains available for previews."
                ),
            )

        if not provider_voice_id:
            return ProviderResult(
                ok=False,
                status="unconfigured",
                provider=self.provider,
                message="No active provider voice model ID is linked yet. Complete voice model creation first.",
            )

        if self.provider == "elevenlabs":
            try:
                resp = requests.post(
                    f"{self.base_url}/text-to-speech/{provider_voice_id}",
                    headers={
                        "xi-api-key": self.api_key,
                        "Accept": "audio/mpeg",
                        "Content-Type": "application/json",
                    },
                    json={
                        "text": text,
                        "model_id": self.default_tts_model,
                        "voice_settings": {
                            "stability": 0.55,
                            "similarity_boost": 0.78,
                        },
                    },
                    timeout=45,
                )
                if resp.status_code >= 400:
                    return ProviderResult(
                        ok=False,
                        status="failed",
                        provider=self.provider,
                        message=f"TTS synthesis failed (HTTP {resp.status_code}): {resp.text[:300]}",
                    )
                return ProviderResult(
                    ok=True,
                    status="ready",
                    provider=self.provider,
                    message="AI-generated reminder audio synthesized successfully.",
                    raw_bytes=resp.content,
                    mime_type="audio/mpeg",
                )
            except requests.RequestException as exc:
                return ProviderResult(
                    ok=False,
                    status="failed",
                    provider=self.provider,
                    message=f"TTS provider connection error: {exc}",
                )

        return ProviderResult(
            ok=False,
            status="unconfigured",
            provider=self.provider,
            message=f"Unsupported TTS_PROVIDER '{self.provider}'.",
        )

    def delete_voice(self, provider_voice_id: str) -> ProviderResult:
        if not self.is_configured:
            return ProviderResult(
                ok=False,
                status="unconfigured",
                provider=self.provider,
                message="Local voice model removed; provider API key not configured for remote deletion.",
            )
        if self.provider == "elevenlabs" and provider_voice_id:
            try:
                resp = requests.delete(
                    f"{self.base_url}/voices/{provider_voice_id}",
                    headers={"xi-api-key": self.api_key},
                    timeout=20,
                )
                if resp.status_code in (200, 204, 404):
                    return ProviderResult(
                        ok=True,
                        status="ready",
                        provider=self.provider,
                        message="Voice model deleted from provider.",
                    )
                return ProviderResult(
                    ok=False,
                    status="failed",
                    provider=self.provider,
                    message=f"Provider delete returned HTTP {resp.status_code}",
                )
            except requests.RequestException as exc:
                return ProviderResult(
                    ok=False,
                    status="failed",
                    provider=self.provider,
                    message=f"Remote voice deletion failed: {exc}",
                )
        return ProviderResult(ok=True, status="ready", provider=self.provider, message="No remote model to delete.")
