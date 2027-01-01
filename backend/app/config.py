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
    # Resolve relative SQLite URLs (e.g. sqlite:///carebridge_dev.db) against backend/ root
    # instead of Flask-SQLAlchemy 3.x's instance/ directory so existing DB records are never missed!
    if url.startswith("sqlite:///") and not url.startswith("sqlite:////") and url != "sqlite:///:memory:":
        rel_path = url[len("sqlite:///"):]
        if not Path(rel_path).is_absolute():
            return f"sqlite:///{(BASE_DIR / rel_path).resolve()}"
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
    _DEFAULT_DB_URL = "sqlite:////tmp/carebridge_dev.db" if _IS_VERCEL else f"sqlite:///{BASE_DIR / 'carebridge_dev.db'}"
    SQLALCHEMY_DATABASE_URI = _normalize_db_url(
        (os.getenv("DATABASE_URL") or "").strip() or _DEFAULT_DB_URL
    )
    _IS_POSTGRES = SQLALCHEMY_DATABASE_URI.startswith("postgresql://")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        **({"pool_recycle": 300} if _IS_POSTGRES else {}),
    }

    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50 MB upload cap

    PUBLIC_FRONTEND_URL = os.getenv("PUBLIC_FRONTEND_URL", "http://localhost:5173").rstrip("/")
    PUBLIC_BACKEND_URL = os.getenv("PUBLIC_BACKEND_URL", "http://localhost:5000").rstrip("/")
    _raw_cors = (os.getenv("CORS_ORIGINS") or "").strip()
    if _raw_cors:
        CORS_ORIGINS = [o.strip() for o in _raw_cors.split(",") if o.strip()]
    else:
        CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]
        for _host_env in ("VERCEL_PROJECT_PRODUCTION_URL", "VERCEL_URL"):
            _host = (os.getenv(_host_env) or "").strip()
            if _host:
                _origin = _host if _host.startswith(("http://", "https://")) else f"https://{_host}"
                if _origin not in CORS_ORIGINS:
                    CORS_ORIGINS.append(_origin)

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
    # Browser speech synthesis & real uploaded family voice notes work without any external API.
    # Keep external voice cloning (ElevenLabs) disabled unless explicitly enabled with an API key.
    VOICE_ENABLED = os.getenv("VOICE_ENABLED", "false").lower() == "true"
    VOICE_PROVIDER = os.getenv("VOICE_PROVIDER", "elevenlabs")
    VOICE_PROVIDER_API_KEY = os.getenv("VOICE_PROVIDER_API_KEY", "")
    VOICE_PROVIDER_BASE_URL = os.getenv("VOICE_PROVIDER_BASE_URL", "https://api.elevenlabs.io/v1")

    TTS_PROVIDER = os.getenv("TTS_PROVIDER", "elevenlabs")
    TTS_PROVIDER_API_KEY = os.getenv("TTS_PROVIDER_API_KEY", "") or os.getenv("VOICE_PROVIDER_API_KEY", "")
    TTS_DEFAULT_MODEL = os.getenv("TTS_DEFAULT_MODEL", "eleven_multilingual_v2")

    SMS_ENABLED = os.getenv("SMS_ENABLED", "true").lower() == "true"
    SMS_PROVIDER = os.getenv("SMS_PROVIDER", "fast2sms")
    SMS_PROVIDER_API_KEY = os.getenv("SMS_PROVIDER_API_KEY", "")
    SMS_PROVIDER_API_SECRET = os.getenv("SMS_PROVIDER_API_SECRET", "")
    SMS_SENDER_ID = os.getenv("SMS_SENDER_ID", "")
    FAST2SMS_API_KEY = os.getenv("FAST2SMS_API_KEY", "")
    FAST2SMS_ROUTE = os.getenv("FAST2SMS_ROUTE", "q").strip().lower()
    FAST2SMS_DLT_MESSAGE_ID = os.getenv("FAST2SMS_DLT_MESSAGE_ID", "").strip()

    # Telephony IVR is disabled by default until a real provider is configured.
    TELEPHONY_ENABLED = os.getenv("TELEPHONY_ENABLED", "false").lower() == "true"
    TELEPHONY_PROVIDER = os.getenv("TELEPHONY_PROVIDER", "twilio")
    TELEPHONY_ACCOUNT_SID = os.getenv("TELEPHONY_ACCOUNT_SID", "")
    TELEPHONY_PROVIDER_API_KEY = os.getenv("TELEPHONY_PROVIDER_API_KEY", "")
    TELEPHONY_PROVIDER_API_SECRET = os.getenv("TELEPHONY_PROVIDER_API_SECRET", "")
    TELEPHONY_FROM_NUMBER = os.getenv("TELEPHONY_FROM_NUMBER", "")
    TELEPHONY_WEBHOOK_AUTH_TOKEN = os.getenv("TELEPHONY_WEBHOOK_AUTH_TOKEN", "")
    WEBHOOK_SIGNING_SECRET = os.getenv("WEBHOOK_SIGNING_SECRET", "")

    EMAIL_ENABLED = os.getenv("EMAIL_ENABLED", "true").lower() == "true"
    EMAIL_PROVIDER = os.getenv("EMAIL_PROVIDER", "smtp")
    EMAIL_API_KEY = os.getenv("EMAIL_API_KEY", "")
    EMAIL_FROM_ADDRESS = (
        (os.getenv("EMAIL_FROM_ADDRESS") or "").strip()
        or (os.getenv("SMTP_USERNAME") or "").strip()
        or "noreply@carebridge.local"
    )
    SMTP_HOST = os.getenv("SMTP_HOST", "")
    SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USERNAME = os.getenv("SMTP_USERNAME", "")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
    SMTP_USE_TLS = os.getenv("SMTP_USE_TLS", "true").lower() == "true"

    VIDEO_ENABLED = os.getenv("VIDEO_ENABLED", "true").lower() == "true"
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


def _is_insecure_secret(val: str | None) -> bool:
    s = (val or "").strip()
    if len(s) < 32:
        return True
    lower = s.lower()
    return lower.startswith(("dev-only", "replace-with", "change-me", "your-", "test-"))


def validate_production_config(cfg: dict) -> tuple[list[str], list[str]]:
    """Validate production security, database, and URL settings WITHOUT exposing secret values.

    Returns: (errors, warnings)
    """
    errors: list[str] = []
    warnings: list[str] = []

    secret_key = str(cfg.get("SECRET_KEY") or "")
    jwt_key = str(cfg.get("JWT_SECRET_KEY") or "")
    if _is_insecure_secret(secret_key):
        errors.append("SECRET_KEY is missing, too short (<32 chars), or uses an insecure placeholder.")
    if _is_insecure_secret(jwt_key):
        errors.append("JWT_SECRET_KEY is missing, too short (<32 chars), or uses an insecure placeholder.")
    if secret_key and jwt_key and secret_key == jwt_key:
        errors.append("SECRET_KEY and JWT_SECRET_KEY must be distinct random values.")

    if _is_insecure_secret(str(cfg.get("WEBHOOK_SIGNING_SECRET") or "")):
        warnings.append("WEBHOOK_SIGNING_SECRET is missing or weak; incoming webhooks will fail closed.")
    if _is_insecure_secret(str(cfg.get("CRON_SECRET") or "")):
        warnings.append("CRON_SECRET is missing or weak; /api/reminders/internal/scheduler-tick will reject triggers (HTTP 503).")

    db_uri = str(cfg.get("SQLALCHEMY_DATABASE_URI") or "")
    if not db_uri or db_uri.startswith("sqlite"):
        msg = "DATABASE_URL is using SQLite in production. Use managed PostgreSQL to avoid losing patient data during deployments."
        if os.getenv("VERCEL"):
            errors.append(msg)
        else:
            warnings.append(msg)

    cors = cfg.get("CORS_ORIGINS") or []
    if cors and all("localhost" in str(o) or "127.0.0.1" in str(o) for o in cors):
        warnings.append("CORS_ORIGINS only lists localhost origins; set your production frontend domain.")

    if str(cfg.get("PUBLIC_FRONTEND_URL") or "").startswith("http://localhost"):
        warnings.append("PUBLIC_FRONTEND_URL still points to http://localhost.")
    if str(cfg.get("PUBLIC_BACKEND_URL") or "").startswith("http://localhost"):
        warnings.append("PUBLIC_BACKEND_URL still points to http://localhost.")

    return errors, warnings


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
