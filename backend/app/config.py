import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _normalize_db_url(url: str) -> str:
    # Render/Heroku often supply postgres:// which SQLAlchemy 2.x requires as postgresql://
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql://", 1)
    return url


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-secret-change-in-production")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-only-jwt-secret-change-in-production")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        minutes=int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES_MINUTES", "30"))
    )
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(
        days=int(os.getenv("JWT_REFRESH_TOKEN_EXPIRES_DAYS", "14"))
    )
    JWT_TOKEN_LOCATION = ["headers"]
    JWT_ERROR_MESSAGE_KEY = "error"

    # On Vercel serverless, the repo filesystem is read-only except /tmp
    _IS_VERCEL = bool(os.getenv("VERCEL"))
    SQLALCHEMY_DATABASE_URI = _normalize_db_url(
        os.getenv(
            "DATABASE_URL",
            "sqlite:////tmp/carebridge_dev.db" if _IS_VERCEL else f"sqlite:///{BASE_DIR / 'carebridge_dev.db'}",
        )
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }

    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50 MB upload cap

    PUBLIC_FRONTEND_URL = os.getenv("PUBLIC_FRONTEND_URL", "http://localhost:5173").rstrip("/")
    PUBLIC_BACKEND_URL = os.getenv("PUBLIC_BACKEND_URL", "http://localhost:5000").rstrip("/")
    CORS_ORIGINS = [
        o.strip()
        for o in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if o.strip()
    ]

    # Private Storage (uses /tmp on Vercel serverless where app filesystem is read-only)
    STORAGE_BACKEND = os.getenv("STORAGE_BACKEND", "local")
    LOCAL_STORAGE_PATH = os.getenv(
        "LOCAL_STORAGE_PATH",
        "/tmp/carebridge_storage" if _IS_VERCEL else str(BASE_DIR / "private_storage"),
    )
    FILE_STORAGE_KEY = os.getenv("FILE_STORAGE_KEY", "")
    S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "")
    S3_REGION = os.getenv("S3_REGION", "")
    S3_ACCESS_KEY_ID = os.getenv("S3_ACCESS_KEY_ID", "")
    S3_SECRET_ACCESS_KEY = os.getenv("S3_SECRET_ACCESS_KEY", "")
    S3_ENDPOINT_URL = os.getenv("S3_ENDPOINT_URL", "")

    # Provider Keys
    VOICE_PROVIDER = os.getenv("VOICE_PROVIDER", "elevenlabs")
    VOICE_PROVIDER_API_KEY = os.getenv("VOICE_PROVIDER_API_KEY", "")
    VOICE_PROVIDER_BASE_URL = os.getenv("VOICE_PROVIDER_BASE_URL", "https://api.elevenlabs.io/v1")

    TTS_PROVIDER = os.getenv("TTS_PROVIDER", "elevenlabs")
    TTS_PROVIDER_API_KEY = os.getenv("TTS_PROVIDER_API_KEY", "") or os.getenv("VOICE_PROVIDER_API_KEY", "")
    TTS_DEFAULT_MODEL = os.getenv("TTS_DEFAULT_MODEL", "eleven_multilingual_v2")

    SMS_ENABLED = os.getenv("SMS_ENABLED", "true").lower() == "true"
    SMS_PROVIDER = os.getenv("SMS_PROVIDER", "twilio")
    SMS_PROVIDER_API_KEY = os.getenv("SMS_PROVIDER_API_KEY", "")
    SMS_PROVIDER_API_SECRET = os.getenv("SMS_PROVIDER_API_SECRET", "")
    SMS_SENDER_ID = os.getenv("SMS_SENDER_ID", "")
    FAST2SMS_API_KEY = os.getenv("FAST2SMS_API_KEY", "")

    TELEPHONY_PROVIDER = os.getenv("TELEPHONY_PROVIDER", "twilio")
    TELEPHONY_PROVIDER_API_KEY = os.getenv("TELEPHONY_PROVIDER_API_KEY", "")
    TELEPHONY_PROVIDER_API_SECRET = os.getenv("TELEPHONY_PROVIDER_API_SECRET", "")
    TELEPHONY_FROM_NUMBER = os.getenv("TELEPHONY_FROM_NUMBER", "")
    TELEPHONY_WEBHOOK_AUTH_TOKEN = os.getenv("TELEPHONY_WEBHOOK_AUTH_TOKEN", "")
    WEBHOOK_SIGNING_SECRET = os.getenv("WEBHOOK_SIGNING_SECRET", "")

    EMAIL_PROVIDER = os.getenv("EMAIL_PROVIDER", "smtp")
    EMAIL_API_KEY = os.getenv("EMAIL_API_KEY", "")
    EMAIL_FROM_ADDRESS = os.getenv("EMAIL_FROM_ADDRESS", "noreply@carebridge.local")
    SMTP_HOST = os.getenv("SMTP_HOST", "")
    SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USERNAME = os.getenv("SMTP_USERNAME", "")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
    SMTP_USE_TLS = os.getenv("SMTP_USE_TLS", "true").lower() == "true"

    VIDEO_PROVIDER = os.getenv("VIDEO_PROVIDER", "local_slideshow")
    VIDEO_PROVIDER_API_KEY = os.getenv("VIDEO_PROVIDER_API_KEY", "")
    VIDEO_PROVIDER_BASE_URL = os.getenv("VIDEO_PROVIDER_BASE_URL", "")

    # Web Push (VAPID) — private key stays strictly server-side
    VAPID_PUBLIC_KEY = os.getenv("VAPID_PUBLIC_KEY", "")
    VAPID_PRIVATE_KEY = os.getenv("VAPID_PRIVATE_KEY", "")
    VAPID_CLAIMS_SUB = os.getenv("VAPID_CLAIMS_SUB", "mailto:admin@carebridge.local")

    # Secret used by Vercel Cron / external cron workers calling /api/internal/scheduler-tick
    CRON_SECRET = os.getenv("CRON_SECRET", "")

    ENABLE_IN_PROCESS_SCHEDULER = os.getenv("ENABLE_IN_PROCESS_SCHEDULER", "false").lower() == "true"
    SCHEDULER_INTERVAL_SECONDS = int(os.getenv("SCHEDULER_INTERVAL_SECONDS", "30"))
    DEFAULT_RESPONSE_WAIT_MINUTES = int(os.getenv("DEFAULT_RESPONSE_WAIT_MINUTES", "15"))
    DEFAULT_FOLLOWUP_WAIT_MINUTES = int(os.getenv("DEFAULT_FOLLOWUP_WAIT_MINUTES", "15"))
    DEFAULT_MAX_RETRIES = int(os.getenv("DEFAULT_MAX_RETRIES", "2"))

    RATELIMIT_DEFAULT = "300 per minute"
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")


class DevelopmentConfig(Config):
    DEBUG = True
    ENV_MODE = "development"


class TestingConfig(Config):
    TESTING = True
    DEBUG = False
    ENV_MODE = "testing"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    RATELIMIT_ENABLED = False
    WEBHOOK_SIGNING_SECRET = "test-webhook-secret"
    JWT_SECRET_KEY = "test-jwt-secret-key-at-least-32-chars-long"
    SECRET_KEY = "test-app-secret-key-at-least-32-chars-long"
    ENABLE_IN_PROCESS_SCHEDULER = False


class ProductionConfig(Config):
    DEBUG = False
    ENV_MODE = "production"


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
