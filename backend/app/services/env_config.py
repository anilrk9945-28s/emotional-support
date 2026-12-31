"""Safe backend .env credential updater & runtime hot-reloader.

NEVER returns stored API keys or passwords to the frontend—only masked boolean status.
"""
import os
from pathlib import Path
from flask import current_app

ENV_FILE = Path(__file__).resolve().parent.parent.parent / ".env"

ALLOWED_KEYS = {
    "EMAIL_ENABLED",
    "EMAIL_PROVIDER",
    "EMAIL_API_KEY",
    "EMAIL_FROM_ADDRESS",
    "SMTP_HOST",
    "SMTP_PORT",
    "SMTP_USERNAME",
    "SMTP_PASSWORD",
    "SMTP_USE_TLS",
    "SMS_ENABLED",
    "SMS_PROVIDER",
    "SMS_PROVIDER_API_KEY",
    "SMS_PROVIDER_API_SECRET",
    "SMS_SENDER_ID",
    "FAST2SMS_API_KEY",
    "FAST2SMS_ROUTE",
    "FAST2SMS_DLT_MESSAGE_ID",
    "TELEPHONY_ENABLED",
    "TELEPHONY_PROVIDER",
    "TELEPHONY_ACCOUNT_SID",
    "TELEPHONY_PROVIDER_API_KEY",
    "TELEPHONY_PROVIDER_API_SECRET",
    "TELEPHONY_FROM_NUMBER",
    "TELEPHONY_WEBHOOK_AUTH_TOKEN",
    "VOICE_ENABLED",
    "VOICE_PROVIDER",
    "VOICE_PROVIDER_API_KEY",
    "VOICE_PROVIDER_BASE_URL",
    "TTS_PROVIDER",
    "TTS_PROVIDER_API_KEY",
    "TTS_DEFAULT_MODEL",
    "VIDEO_ENABLED",
    "VIDEO_PROVIDER",
    "VIDEO_PROVIDER_API_KEY",
    "VIDEO_PROVIDER_BASE_URL",
    "PUBLIC_BACKEND_URL",
}


def update_env_and_reload(updates: dict) -> list[str]:
    """Persist allowed keys into backend/.env and hot-reload current Flask app.config."""
    clean_updates = {}
    for k, v in (updates or {}).items():
        if k in ALLOWED_KEYS and v is not None:
            val = str(v).strip()
            if val != "":
                # Strip accidental newlines to prevent env injection
                val = val.replace("\r", "").replace("\n", "")
                clean_updates[k] = val

    if not clean_updates:
        return []

    existing_lines = []
    if ENV_FILE.exists():
        existing_lines = ENV_FILE.read_text(encoding="utf-8").splitlines()

    written = set()
    new_lines = []
    for line in existing_lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.split("=", 1)[0].strip()
            if key in clean_updates:
                new_lines.append(f"{key}={clean_updates[key]}")
                written.add(key)
                continue
        new_lines.append(line)

    for k, v in clean_updates.items():
        if k not in written:
            new_lines.append(f"{k}={v}")

    if os.getenv("VERCEL"):
        raise OSError(
            "Cannot write backend/.env on Vercel serverless (read-only filesystem). "
            "Set environment variables in Vercel Project Settings -> Environment Variables instead."
        )

    ENV_FILE.write_text("\n".join(new_lines) + "\n", encoding="utf-8")

    # Apply to os.environ and active Flask config immediately
    for k, v in clean_updates.items():
        os.environ[k] = v
        if k == "SMTP_PORT":
            try:
                current_app.config[k] = int(v)
            except ValueError:
                pass
        elif k in ("SMS_ENABLED", "SMTP_USE_TLS", "TELEPHONY_ENABLED", "VOICE_ENABLED", "VIDEO_ENABLED", "EMAIL_ENABLED"):
            current_app.config[k] = v.lower() == "true"
        else:
            current_app.config[k] = v

    # Keep TTS key synced with voice key if only one was provided
    if "VOICE_PROVIDER_API_KEY" in clean_updates and "TTS_PROVIDER_API_KEY" not in clean_updates:
        current_app.config["TTS_PROVIDER_API_KEY"] = clean_updates["VOICE_PROVIDER_API_KEY"]

    return sorted(clean_updates.keys())
