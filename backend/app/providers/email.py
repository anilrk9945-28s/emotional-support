"""Email delivery adapter (SMTP / SendGrid compatible)."""
import smtplib
from email.message import EmailMessage
import requests
from app.providers.base import ProviderResult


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

    @property
    def is_configured(self) -> bool:
        if self.provider == "sendgrid":
            return bool(self.api_key and self.from_address)
        if self.provider == "smtp":
            return bool(self.smtp_host and self.smtp_username and self.smtp_password)
        return False

    def send_email(self, to_email: str, subject: str, body: str) -> ProviderResult:
        if not self.is_configured:
            return ProviderResult(
                ok=False,
                status="unconfigured",
                provider=self.provider,
                message=(
                    f"Email provider ({self.provider}) is not configured. Configure SMTP_* or "
                    "EMAIL_PROVIDER=sendgrid + EMAIL_API_KEY in backend .env. Email was NOT sent."
                ),
            )

        if self.provider == "sendgrid":
            try:
                resp = requests.post(
                    "https://api.sendgrid.com/v3/mail/send",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "personalizations": [{"to": [{"email": to_email}]}],
                        "from": {"email": self.from_address, "name": "CareBridge AI"},
                        "subject": subject,
                        "content": [{"type": "text/plain", "value": body}],
                    },
                    timeout=20,
                )
                if resp.status_code >= 400:
                    return ProviderResult(
                        ok=False,
                        status="failed",
                        provider=self.provider,
                        message=f"SendGrid HTTP {resp.status_code}: {resp.text[:300]}",
                    )
                return ProviderResult(
                    ok=True,
                    status="sent",
                    provider=self.provider,
                    external_id=resp.headers.get("X-Message-Id"),
                    message="Email accepted by SendGrid.",
                )
            except requests.RequestException as exc:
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
                msg["To"] = to_email
                msg.set_content(body)
                with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=15) as server:
                    if self.use_tls:
                        server.starttls()
                    server.login(self.smtp_username, self.smtp_password)
                    server.send_message(msg)
                return ProviderResult(
                    ok=True,
                    status="sent",
                    provider=self.provider,
                    message="Email sent via SMTP server.",
                )
            except Exception as exc:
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
