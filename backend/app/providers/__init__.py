"""Provider factory registry & integration status reporting."""
from flask import current_app
from app.providers.voice import VoiceProviderAdapter
from app.providers.sms import SMSProviderAdapter
from app.providers.telephony import TelephonyProviderAdapter
from app.providers.email import EmailProviderAdapter
from app.providers.video import VideoProviderAdapter
from app.providers.storage import get_storage


def get_voice_provider() -> VoiceProviderAdapter:
    return VoiceProviderAdapter(
        provider=current_app.config["VOICE_PROVIDER"],
        api_key=current_app.config["VOICE_PROVIDER_API_KEY"],
        base_url=current_app.config["VOICE_PROVIDER_BASE_URL"],
        default_tts_model=current_app.config["TTS_DEFAULT_MODEL"],
    )


def get_sms_provider() -> SMSProviderAdapter:
    return SMSProviderAdapter(
        provider=current_app.config["SMS_PROVIDER"],
        api_key=current_app.config["SMS_PROVIDER_API_KEY"],
        api_secret=current_app.config["SMS_PROVIDER_API_SECRET"],
        sender_id=current_app.config["SMS_SENDER_ID"],
        fast2sms_api_key=current_app.config.get("FAST2SMS_API_KEY", ""),
        enabled=current_app.config.get("SMS_ENABLED", True),
    )


def get_telephony_provider() -> TelephonyProviderAdapter:
    return TelephonyProviderAdapter(
        provider=current_app.config["TELEPHONY_PROVIDER"],
        api_key=current_app.config["TELEPHONY_PROVIDER_API_KEY"],
        api_secret=current_app.config["TELEPHONY_PROVIDER_API_SECRET"],
        from_number=current_app.config["TELEPHONY_FROM_NUMBER"],
        public_backend_url=current_app.config["PUBLIC_BACKEND_URL"],
    )


def get_email_provider() -> EmailProviderAdapter:
    return EmailProviderAdapter(
        provider=current_app.config["EMAIL_PROVIDER"],
        api_key=current_app.config["EMAIL_API_KEY"],
        from_address=current_app.config["EMAIL_FROM_ADDRESS"],
        smtp_host=current_app.config["SMTP_HOST"],
        smtp_port=current_app.config["SMTP_PORT"],
        smtp_username=current_app.config["SMTP_USERNAME"],
        smtp_password=current_app.config["SMTP_PASSWORD"],
        use_tls=current_app.config.get("SMTP_USE_TLS", True),
    )


def get_video_provider() -> VideoProviderAdapter:
    return VideoProviderAdapter(
        provider=current_app.config["VIDEO_PROVIDER"],
        api_key=current_app.config["VIDEO_PROVIDER_API_KEY"],
        base_url=current_app.config["VIDEO_PROVIDER_BASE_URL"],
    )


def get_integrations_status() -> dict:
    voice = get_voice_provider()
    sms = get_sms_provider()
    telephony = get_telephony_provider()
    email = get_email_provider()
    video = get_video_provider()
    storage = get_storage()
    return {
        "voice_cloning": {
            "provider": voice.provider,
            "configured": voice.is_configured,
            "required_env": ["VOICE_PROVIDER_API_KEY"],
        },
        "sms": {
            "provider": sms.provider,
            "configured": sms.is_configured,
            "required_env": (
                ["FAST2SMS_API_KEY"]
                if sms.provider == "fast2sms"
                else (
                    ["SMS_PROVIDER_API_KEY", "SMS_SENDER_ID"]
                    if sms.provider == "msg91"
                    else ["SMS_PROVIDER_API_KEY", "SMS_PROVIDER_API_SECRET", "SMS_SENDER_ID"]
                )
            ),
        },
        "telephony_ivr": {
            "provider": telephony.provider,
            "configured": telephony.is_configured,
            "required_env": [
                "TELEPHONY_PROVIDER_API_KEY",
                "TELEPHONY_PROVIDER_API_SECRET",
                "TELEPHONY_FROM_NUMBER",
            ],
        },
        "email": {
            "provider": email.provider,
            "configured": email.is_configured,
            "required_env": (
                ["EMAIL_API_KEY", "EMAIL_FROM_ADDRESS"]
                if email.provider == "sendgrid"
                else ["SMTP_HOST", "SMTP_USERNAME", "SMTP_PASSWORD"]
            ),
        },
        "video_generation": {
            "provider": "local_ffmpeg" if video.ffmpeg_available else video.provider,
            "configured": video.is_external_configured or video.ffmpeg_available,
            "ffmpeg_available": video.ffmpeg_available,
            "mode": "mp4_render" if video.ffmpeg_available else ("external_api" if video.is_external_configured else "interactive_storyboard"),
            "required_env": ["VIDEO_PROVIDER_API_KEY (or install ffmpeg locally)"],
        },
        "storage": {
            "backend": storage.backend,
            "configured": storage.is_configured(),
            "required_env": [] if storage.backend == "local" else ["S3_BUCKET_NAME", "S3_ACCESS_KEY_ID", "S3_SECRET_ACCESS_KEY"],
        },
        "web_push": {
            "provider": "pywebpush (VAPID)",
            "configured": bool(
                (current_app.config.get("VAPID_PUBLIC_KEY") or "").strip()
                and (current_app.config.get("VAPID_PRIVATE_KEY") or "").strip()
            ),
            "required_env": ["VAPID_PUBLIC_KEY", "VAPID_PRIVATE_KEY"],
        },
    }
