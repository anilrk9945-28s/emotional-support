"""Email delivery adapter (Gmail SMTP / SendGrid compatible).

Honest & safe behavior:
- Respects EMAIL_ENABLED flag.
- NEVER logs SMTP passwords or API keys.
- Distinguishes Gmail App Password authentication errors from network/TLS errors.
- Validates sender and recipient email formats before attempting SMTP login.
"""
import logging
import os
import re
import smtplib
from email.message import EmailMessage
import requests
from app.providers.base import ProviderResult

logger = logging.getLogger("carebridge.email")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _mask_email(addr: str | None) -> str:
    raw = (addr or "").strip()
    if "@" not in raw:
        return "<invalid>"
    local, domain = raw.split("@", 1)
    if len(local) <= 2:
        return f"**@{domain}"
    return f"{local[:2]}***@{domain}"


class EmailProviderAdapter:
    def __init__(
        self,
        provider: str,
        api_key: str,
        from_address: str,
        smtp_host: str = "",
        smtp_port: int = 587,
        smtp_username: str = "",
        smtp_password: str = "",
        use_tls: bool = True,
        enabled: bool = True,
    ):
        self.provider = (provider or "smtp").lower()
        self.api_key = (api_key or "").strip()
        self.from_address = (from_address or smtp_username or "noreply@carebridge.local").strip()
        self.smtp_host = (smtp_host or "").strip()
        self.smtp_port = int(smtp_port or 587)
        self.smtp_username = (smtp_username or "").strip()
        # Strip whitespace so Gmail App Passwords work whether pasted with or without spaces
        self.smtp_password = (smtp_password or "").replace(" ", "").strip()
        self.use_tls = bool(use_tls)
        self.enabled = bool(enabled)

    @property
    def is_configured(self) -> bool:
        if not self.enabled:
            return False
        if self.provider == "sendgrid":
            return bool(self.api_key and self.from_address)
        if self.provider == "smtp":
            return bool(self.smtp_host and self.smtp_username and self.smtp_password)
        return False

    def send_email(self, to_email: str, subject: str, body: str) -> ProviderResult:
        recipient = (to_email or "").strip()
        masked_to = _mask_email(recipient)

        _env_hint = "Vercel Environment Variables" if os.getenv("VERCEL") else "backend .env"
        if not self.enabled:
            logger.info("Email skipped (disabled): to=%s", masked_to)
            return ProviderResult(
                ok=False,
                status="disabled",
                provider=self.provider,
                message=f"Email sending is disabled (EMAIL_ENABLED=false in {_env_hint}).",
            )

        if not self.is_configured:
            logger.warning("Email skipped (unconfigured): provider=%s to=%s", self.provider, masked_to)
            return ProviderResult(
                ok=False,
                status="unconfigured",
                provider=self.provider,
                message=(
                    f"Email provider ({self.provider}) is not configured. Configure SMTP_* or "
                    f"EMAIL_PROVIDER=sendgrid + EMAIL_API_KEY in {_env_hint}. Email was NOT sent."
                ),
            )

        if not _EMAIL_RE.match(recipient):
            err = f"Invalid recipient email address ({masked_to})."
            logger.warning("Email rejected: %s", err)
            return ProviderResult(ok=False, status="failed", provider=self.provider, message=err)

        if not _EMAIL_RE.match(self.from_address):
            err = "EMAIL_FROM_ADDRESS is invalid."
            logger.error("Email config error: %s", err)
            return ProviderResult(ok=False, status="failed", provider=self.provider, message=err)

        if self.provider == "sendgrid":
            try:
                resp = requests.post(
                    "https://api.sendgrid.com/v3/mail/send",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "personalizations": [{"to": [{"email": recipient}]}],
                        "from": {"email": self.from_address, "name": "CareBridge AI"},
                        "subject": subject,
                        "content": [{"type": "text/plain", "value": body}],
                    },
                    timeout=20,
                )
                if resp.status_code >= 400:
                    logger.error("SendGrid failed: to=%s http=%s", masked_to, resp.status_code)
                    return ProviderResult(
                        ok=False,
                        status="failed",
                        provider=self.provider,
                        message=f"SendGrid HTTP {resp.status_code}: {resp.text[:300]}",
                    )
                msg_id = resp.headers.get("X-Message-Id")
                logger.info("SendGrid accepted email: to=%s msg_id=%s", masked_to, msg_id)
                return ProviderResult(
                    ok=True,
                    status="sent",
                    provider=self.provider,
                    external_id=msg_id,
                    message="Email accepted by SendGrid.",
                )
            except requests.RequestException as exc:
                logger.error("SendGrid connection error: to=%s err=%s", masked_to, exc)
                return ProviderResult(
                    ok=False,
                    status="failed",
                    provider=self.provider,
                    message=f"SendGrid error: {exc}",
                )

        if self.provider == "smtp":
            try:
                msg = EmailMessage()
                msg["Subject"] = subject
                msg["From"] = f"CareBridge AI <{self.from_address}>"
                msg["To"] = recipient
                msg.set_content(body)
                with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=15) as server:
                    server.ehlo()
                    if self.use_tls:
                        server.starttls()
                        server.ehlo()
                    server.login(self.smtp_username, self.smtp_password)
                    server.send_message(msg)
                logger.info("SMTP email sent: host=%s to=%s", self.smtp_host, masked_to)
                return ProviderResult(
                    ok=True,
                    status="sent",
                    provider=self.provider,
                    message="Email sent via SMTP server.",
                )
            except smtplib.SMTPAuthenticationError:
                err = (
                    "SMTP authentication failed. For Gmail, enable 2-Step Verification and use a "
                    "16-character Gmail App Password in SMTP_PASSWORD."
                )
                logger.error("SMTP auth error: host=%s to=%s", self.smtp_host, masked_to)
                return ProviderResult(ok=False, status="failed", provider=self.provider, message=err)
            except (smtplib.SMTPException, OSError) as exc:
                logger.error("SMTP send failed: host=%s to=%s err=%s", self.smtp_host, masked_to, exc)
                return ProviderResult(
                    ok=False,
                    status="failed",
                    provider=self.provider,
                    message=f"SMTP send failed: {exc}",
                )

        return ProviderResult(
            ok=False,
            status="unconfigured",
            provider=self.provider,
            message=f"Unsupported EMAIL_PROVIDER '{self.provider}'.",
        )
