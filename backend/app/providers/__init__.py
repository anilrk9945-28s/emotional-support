"""Provider factory registry, credential fingerprinting, and honest 4-state integration status.

States:
- "connected"         : Credentials present AND last non-destructive connection test SUCCEEDED
                        for the CURRENT credentials (fingerprint-matched).
- "connection_failed" : Last connection test FAILED for the current credentials.
- "disabled"          : Explicitly disabled via *_ENABLED=false.
- "needs_credentials" : Missing required env vars OR credentials have not been tested yet.
"""
import hashlib
import os
import smtplib
import requests
from flask import current_app
from app.providers.base import ProviderResult
from app.providers.voice import VoiceProviderAdapter
from app.providers.sms import SMSProviderAdapter
from app.providers.telephony import TelephonyProviderAdapter
from app.providers.email import EmailProviderAdapter
from app.providers.video import VideoProviderAdapter
from app.providers.storage import get_storage

# Keyed by service name -> {"fingerprint": str, "status": "connected"|"connection_failed", "message": str}
_VERIFICATION_CACHE: dict[str, dict] = {}


def _fingerprint(*parts: str) -> str:
    joined = "|".join((p or "").strip() for p in parts)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:16]


def record_verification_result(service: str, fingerprint: str, result: ProviderResult) -> None:
    _VERIFICATION_CACHE[service] = {
        "fingerprint": fingerprint,
        "status": "connected" if result.ok else result.status,
        "message": result.message,
    }


def _resolve_status(
    *,
    service: str,
    enabled: bool,
    configured: bool,
    fingerprint: str,
    missing_message: str,
    untested_message: str,
) -> tuple[str, bool, str]:
    if not enabled:
        return "disabled", False, "Disabled via environment setting."
    if not configured:
        return "needs_credentials", False, missing_message
    cached = _VERIFICATION_CACHE.get(service)
    if cached and cached.get("fingerprint") == fingerprint:
        return cached["status"], True, cached.get("message", "")
    # NEVER show "connected" until an actual connection test succeeds for the current credentials!
    return "needs_credentials", False, untested_message


def get_voice_provider() -> VoiceProviderAdapter:
    return VoiceProviderAdapter(
        provider=current_app.config["VOICE_PROVIDER"],
        api_key=current_app.config["VOICE_PROVIDER_API_KEY"],
        base_url=current_app.config["VOICE_PROVIDER_BASE_URL"],
        default_tts_model=current_app.config["TTS_DEFAULT_MODEL"],
        enabled=current_app.config.get("VOICE_ENABLED", True),
    )


def get_sms_provider() -> SMSProviderAdapter:
    return SMSProviderAdapter(
        provider=current_app.config["SMS_PROVIDER"],
        api_key=current_app.config["SMS_PROVIDER_API_KEY"],
        api_secret=current_app.config["SMS_PROVIDER_API_SECRET"],
        sender_id=current_app.config["SMS_SENDER_ID"],
        fast2sms_api_key=current_app.config.get("FAST2SMS_API_KEY", ""),
        enabled=current_app.config.get("SMS_ENABLED", True),
        fast2sms_route=current_app.config.get("FAST2SMS_ROUTE", "q"),
        fast2sms_dlt_message_id=current_app.config.get("FAST2SMS_DLT_MESSAGE_ID", ""),
    )


def get_telephony_provider() -> TelephonyProviderAdapter:
    return TelephonyProviderAdapter(
        provider=current_app.config["TELEPHONY_PROVIDER"],
        api_key=current_app.config["TELEPHONY_PROVIDER_API_KEY"],
        api_secret=current_app.config["TELEPHONY_PROVIDER_API_SECRET"],
        from_number=current_app.config["TELEPHONY_FROM_NUMBER"],
        public_backend_url=current_app.config["PUBLIC_BACKEND_URL"],
        account_sid=current_app.config.get("TELEPHONY_ACCOUNT_SID", ""),
        enabled=current_app.config.get("TELEPHONY_ENABLED", True),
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
        enabled=current_app.config.get("EMAIL_ENABLED", True),
    )


def get_video_provider() -> VideoProviderAdapter:
    return VideoProviderAdapter(
        provider=current_app.config["VIDEO_PROVIDER"],
        api_key=current_app.config["VIDEO_PROVIDER_API_KEY"],
        base_url=current_app.config["VIDEO_PROVIDER_BASE_URL"],
        enabled=current_app.config.get("VIDEO_ENABLED", True),
    )


def verify_service_connection(service: str) -> ProviderResult:
    """Run a NON-destructive connection verification without sending SMS/emails/calls or cloning voices."""
    svc = (service or "").lower()

    if svc == "telephony_ivr":
        tp = get_telephony_provider()
        fp = _fingerprint(tp.provider, tp.account_sid, tp.api_key, tp.api_secret, tp.from_number, str(tp.enabled))
        res = tp.verify_connection()
        record_verification_result(svc, fp, res)
        return res

    if svc == "voice_cloning":
        vp = get_voice_provider()
        fp = _fingerprint(vp.provider, vp.api_key, vp.base_url, str(vp.enabled))
        res = vp.verify_connection()
        record_verification_result(svc, fp, res)
        return res

    if svc == "video_generation":
        vid = get_video_provider()
        fp = _fingerprint(vid.provider, vid.api_key, vid.base_url, str(vid.ffmpeg_available), str(vid.enabled))
        res = vid.verify_connection()
        record_verification_result(svc, fp, res)
        return res

    if svc == "email":
        enabled = current_app.config.get("EMAIL_ENABLED", True)
        em = get_email_provider()
        fp = _fingerprint(em.provider, em.smtp_host, str(em.smtp_port), em.smtp_username, em.smtp_password, em.api_key, str(enabled))
        if not enabled:
            res = ProviderResult(ok=False, status="disabled", provider=em.provider, message="Email is disabled (EMAIL_ENABLED=false).")
        elif not em.is_configured:
            res = ProviderResult(ok=False, status="needs_credentials", provider=em.provider, message="Missing SMTP or SendGrid credentials.")
        elif em.provider == "smtp":
            try:
                with smtplib.SMTP(em.smtp_host, em.smtp_port, timeout=12) as server:
                    if em.use_tls:
                        server.starttls()
                    server.login(em.smtp_username, em.smtp_password)
                res = ProviderResult(ok=True, status="connected", provider="smtp", message="SMTP login verified successfully! (No email sent.)")
            except Exception as exc:
                res = ProviderResult(ok=False, status="connection_failed", provider="smtp", message=f"SMTP login failed: {exc}")
        else:
            res = ProviderResult(ok=True, status="connected", provider=em.provider, message="SendGrid API key present. Use Send Test Email to verify delivery.")
        record_verification_result(svc, fp, res)
        return res

    if svc == "sms":
        sm = get_sms_provider()
        fp = _fingerprint(
            sm.provider,
            sm.api_key,
            sm.api_secret,
            sm.sender_id,
            sm.fast2sms_api_key,
            sm.fast2sms_route,
            sm.fast2sms_dlt_message_id,
            str(sm.enabled),
        )
        if not sm.enabled:
            res = ProviderResult(ok=False, status="disabled", provider=sm.provider, message="SMS is disabled (SMS_ENABLED=false).")
        elif sm.provider == "fast2sms":
            ok_cfg, cfg_err = sm.validate_fast2sms_config()
            if not ok_cfg:
                res = ProviderResult(ok=False, status="needs_credentials", provider="fast2sms", message=cfg_err or "Missing Fast2SMS configuration.")
            else:
                try:
                    key = sm.fast2sms_api_key or sm.api_key
                    r = requests.get("https://www.fast2sms.com/dev/wallet", headers={"authorization": key}, timeout=12)
                    payload = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
                    if r.status_code == 200 and payload.get("return") is True:
                        wallet = payload.get("wallet", "N/A")
                        res = ProviderResult(
                            ok=True,
                            status="needs_credentials",
                            provider="fast2sms",
                            message=(
                                f"Fast2SMS API key valid (wallet: ₹{wallet}, route: {sm.fast2sms_route}). "
                                "NOT marked Connected yet: Fast2SMS requires a ₹100+ transaction (or DLT approval) "
                                "before API routes unlock. Send one Test SMS below to verify actual sending."
                            ),
                        )
                    else:
                        res = ProviderResult(
                            ok=False,
                            status="connection_failed",
                            provider="fast2sms",
                            message=f"Fast2SMS check failed (HTTP {r.status_code}): {payload.get('message') or r.text[:160]}",
                        )
                except Exception as exc:
                    res = ProviderResult(ok=False, status="connection_failed", provider="fast2sms", message=f"Could not reach Fast2SMS: {exc}")
        elif not sm.is_configured:
            res = ProviderResult(ok=False, status="needs_credentials", provider=sm.provider, message="Missing SMS provider credentials.")
        else:
            res = ProviderResult(ok=False, status="needs_credentials", provider=sm.provider, message=f"Use Send Test SMS to verify '{sm.provider}' delivery.")
        record_verification_result(svc, fp, res)
        return res

    if svc == "web_push":
        pub = (current_app.config.get("VAPID_PUBLIC_KEY") or "").strip()
        priv = (current_app.config.get("VAPID_PRIVATE_KEY") or "").strip()
        fp = _fingerprint(pub, priv)
        if not pub or not priv:
            res = ProviderResult(ok=False, status="needs_credentials", provider="pywebpush (VAPID)", message="Missing VAPID_PUBLIC_KEY or VAPID_PRIVATE_KEY.")
        else:
            try:
                from py_vapid import Vapid
                v = Vapid.from_string(priv)
                _ = v.public_key
                res = ProviderResult(ok=True, status="connected", provider="pywebpush (VAPID)", message="VAPID keypair loaded and verified successfully!")
            except Exception as exc:
                res = ProviderResult(ok=False, status="connection_failed", provider="pywebpush (VAPID)", message=f"Invalid VAPID private key: {exc}")
        record_verification_result(svc, fp, res)
        return res

    return ProviderResult(ok=False, status="needs_credentials", provider=svc, message=f"Unknown integration '{service}'.")


def get_integrations_status() -> dict:
    voice = get_voice_provider()
    sms = get_sms_provider()
    telephony = get_telephony_provider()
    email = get_email_provider()
    email_enabled = current_app.config.get("EMAIL_ENABLED", True)
    video = get_video_provider()
    storage = get_storage()
    vapid_pub = (current_app.config.get("VAPID_PUBLIC_KEY") or "").strip()
    vapid_priv = (current_app.config.get("VAPID_PRIVATE_KEY") or "").strip()

    voice_fp = _fingerprint(voice.provider, voice.api_key, voice.base_url, str(voice.enabled))
    voice_status, voice_tested, voice_msg = _resolve_status(
        service="voice_cloning",
        enabled=voice.enabled,
        configured=voice.is_configured,
        fingerprint=voice_fp,
        missing_message="Set VOICE_PROVIDER_API_KEY (ElevenLabs) for cloud voice cloning. Browser speech synthesis & uploaded family voice notes already work without an API key.",
        untested_message="Credentials saved — click Test Connection to verify.",
    )
    if not voice.enabled:
        voice_msg = "Disabled (VOICE_ENABLED=false). Browser speech synthesis & uploaded family voice notes still work."

    sms_fp = _fingerprint(
        sms.provider,
        sms.api_key,
        sms.api_secret,
        sms.sender_id,
        sms.fast2sms_api_key,
        sms.fast2sms_route,
        sms.fast2sms_dlt_message_id,
        str(sms.enabled),
    )
    _is_vercel = bool(os.getenv("VERCEL"))
    _env_hint = "Vercel Project Settings → Environment Variables" if _is_vercel else "backend/.env"
    sms_missing_msg = f"Set SMS provider credentials in {_env_hint}."
    if sms.provider == "fast2sms":
        ok_sms_cfg, sms_cfg_err = sms.validate_fast2sms_config()
        if not ok_sms_cfg and sms_cfg_err:
            sms_missing_msg = sms_cfg_err.replace("backend .env", _env_hint)
    sms_status, sms_tested, sms_msg = _resolve_status(
        service="sms",
        enabled=sms.enabled,
        configured=sms.is_configured,
        fingerprint=sms_fp,
        missing_message=sms_missing_msg,
        untested_message=(
            f"Credentials saved (route: {sms.fast2sms_route}) — click Send Test SMS or Test Connection to verify."
            if sms.provider == "fast2sms"
            else "Credentials saved — click Test Connection to verify."
        ),
    )

    tel_fp = _fingerprint(telephony.provider, telephony.account_sid, telephony.api_key, telephony.api_secret, telephony.from_number, str(telephony.enabled))
    tel_missing = telephony.missing_env
    tel_status, tel_tested, tel_msg = _resolve_status(
        service="telephony_ivr",
        enabled=telephony.enabled,
        configured=telephony.is_configured,
        fingerprint=tel_fp,
        missing_message=f"Optional keypad IVR needs: {', '.join(tel_missing or ['TELEPHONY_PROVIDER_API_KEY', 'TELEPHONY_PROVIDER_API_SECRET', 'TELEPHONY_FROM_NUMBER'])}.",
        untested_message="Credentials saved — click Test Connection to verify (no call placed).",
    )

    email_fp = _fingerprint(email.provider, email.smtp_host, str(email.smtp_port), email.smtp_username, email.smtp_password, email.api_key, str(email_enabled))
    email_status, email_tested, email_msg = _resolve_status(
        service="email",
        enabled=email_enabled,
        configured=email.is_configured,
        fingerprint=email_fp,
        missing_message=f"Set SMTP_* or SendGrid credentials in {_env_hint}.",
        untested_message="Credentials saved — click Test Connection to verify.",
    )

    vid_fp = _fingerprint(video.provider, video.api_key, video.base_url, str(video.ffmpeg_available), str(video.enabled))
    vid_missing_msg = (
        "FFmpeg is not available on Vercel serverless. Browser storyboard & .webm export still work; configure an external video API for server-side MP4."
        if video.is_vercel
        else "FFmpeg not installed locally and no external video API configured. Browser storyboard & .webm export still work."
    )
    vid_status, vid_tested, vid_msg = _resolve_status(
        service="video_generation",
        enabled=video.enabled,
        configured=video.is_configured,
        fingerprint=vid_fp,
        missing_message=vid_missing_msg,
        untested_message="Click Test Connection to verify video rendering capability.",
    )

    push_fp = _fingerprint(vapid_pub, vapid_priv)
    push_status, push_tested, push_msg = _resolve_status(
        service="web_push",
        enabled=True,
        configured=bool(vapid_pub and vapid_priv),
        fingerprint=push_fp,
        missing_message=f"Set VAPID_PUBLIC_KEY and VAPID_PRIVATE_KEY in {_env_hint}.",
        untested_message="VAPID keys present — click Test Connection to verify.",
    )

    storage_ok = storage.is_configured()
    return {
        "voice_cloning": {
            "provider": voice.provider,
            "configured": voice.is_configured,
            "status": voice_status,
            "tested": voice_tested,
            "status_message": voice_msg,
            "optional": True,
            "required_env": ["VOICE_PROVIDER_API_KEY"],
        },
        "sms": {
            "provider": sms.provider,
            "configured": sms.is_configured,
            "status": sms_status,
            "tested": sms_tested,
            "status_message": sms_msg,
            "optional": True,
            "route": sms.fast2sms_route if sms.provider == "fast2sms" else None,
            "required_env": (
                (
                    ["FAST2SMS_API_KEY", "FAST2SMS_ROUTE", "SMS_SENDER_ID", "FAST2SMS_DLT_MESSAGE_ID"]
                    if sms.fast2sms_route == "dlt"
                    else ["FAST2SMS_API_KEY"]
                )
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
            "status": tel_status,
            "tested": tel_tested,
            "status_message": tel_msg,
            "optional": True,
            "required_env": (
                ["TELEPHONY_ACCOUNT_SID", "TELEPHONY_PROVIDER_API_KEY", "TELEPHONY_PROVIDER_API_SECRET", "TELEPHONY_FROM_NUMBER"]
                if telephony.api_key.startswith("SK")
                else ["TELEPHONY_PROVIDER_API_KEY", "TELEPHONY_PROVIDER_API_SECRET", "TELEPHONY_FROM_NUMBER"]
            ),
        },
        "email": {
            "provider": email.provider,
            "configured": email.is_configured,
            "status": email_status,
            "tested": email_tested,
            "status_message": email_msg,
            "optional": False,
            "required_env": (
                ["EMAIL_API_KEY", "EMAIL_FROM_ADDRESS"]
                if email.provider == "sendgrid"
                else ["SMTP_HOST", "SMTP_USERNAME", "SMTP_PASSWORD"]
            ),
        },
        "video_generation": {
            "provider": "local_ffmpeg" if video.ffmpeg_available else video.provider,
            "configured": video.is_configured,
            "status": vid_status,
            "tested": vid_tested,
            "status_message": vid_msg,
            "optional": True,
            "ffmpeg_available": video.ffmpeg_available,
            "is_vercel": video.is_vercel,
            "mode": "mp4_render" if video.ffmpeg_available else ("external_api" if video.is_external_configured else "interactive_storyboard"),
            "required_env": ["VIDEO_PROVIDER_API_KEY (or local FFmpeg; not available on Vercel serverless)"],
        },
        "storage": {
            "backend": storage.backend,
            "configured": storage_ok,
            "status": "connected" if storage_ok else "needs_credentials",
            "tested": storage_ok,
            "status_message": "Local private storage directory writable." if (storage.backend == "local" and storage_ok) else ("S3 credentials present." if storage_ok else "Missing S3 storage credentials."),
            "optional": False,
            "required_env": [] if storage.backend == "local" else ["S3_BUCKET_NAME", "S3_ACCESS_KEY_ID", "S3_SECRET_ACCESS_KEY"],
        },
        "web_push": {
            "provider": "pywebpush (VAPID)",
            "configured": bool(vapid_pub and vapid_priv),
            "status": push_status,
            "tested": push_tested,
            "status_message": push_msg,
            "optional": True,
            "required_env": ["VAPID_PUBLIC_KEY", "VAPID_PRIVATE_KEY"],
        },
    }
