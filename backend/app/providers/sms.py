"""SMS gateway adapter (Fast2SMS / Twilio / MSG91 compatible).

Honest behavior: Never claims an SMS was delivered when credentials are missing or rejected.
Never attempts to attach audio files to standard SMS for keypad phones.
"""
import re
import requests
from app.providers.base import ProviderResult


class SMSProviderAdapter:
    def __init__(
        self,
        provider: str,
        api_key: str,
        api_secret: str = "",
        sender_id: str = "",
        fast2sms_api_key: str = "",
        enabled: bool = True,
    ):
        self.provider = (provider or "twilio").strip().lower()
        self.api_key = (api_key or "").strip()
        self.api_secret = (api_secret or "").strip()
        self.sender_id = (sender_id or "").strip()
        self.fast2sms_api_key = (fast2sms_api_key or "").strip()
        self.enabled = bool(enabled)

    @property
    def is_configured(self) -> bool:
        if not self.enabled:
            return False
        if self.provider == "fast2sms":
            return bool(self.fast2sms_api_key or self.api_key)
        if self.provider == "twilio":
            return bool(self.api_key and self.api_secret and self.sender_id)
        if self.provider == "msg91":
            return bool(self.api_key and self.sender_id)
        return False

    def send_sms(self, to_number: str, body: str, status_callback_url: str | None = None) -> ProviderResult:
        if not self.enabled:
            return ProviderResult(
                ok=False,
                status="unconfigured",
                provider=self.provider,
                message="SMS sending is disabled (SMS_ENABLED=false in backend .env).",
            )
        if not self.is_configured:
            return ProviderResult(
                ok=False,
                status="unconfigured",
                provider=self.provider,
                message=(
                    f"SMS provider ({self.provider}) is not configured. Check your API key settings in backend .env. "
                    "Message was NOT sent."
                ),
            )

        if self.provider == "fast2sms":
            try:
                digits = re.sub(r"\D", "", to_number or "")
                # Fast2SMS expects 10-digit Indian mobile numbers without +91
                if len(digits) > 10 and digits.startswith("91"):
                    digits = digits[-10:]
                if len(digits) != 10:
                    return ProviderResult(
                        ok=False,
                        status="failed",
                        provider="fast2sms",
                        message=f"Fast2SMS requires a 10-digit Indian mobile number (got '{to_number}').",
                    )

                is_ascii = all(ord(ch) < 128 for ch in body)
                key = self.fast2sms_api_key or self.api_key
                resp = requests.post(
                    "https://www.fast2sms.com/dev/bulkV2",
                    headers={
                        "authorization": key,
                        "Content-Type": "application/json",
                        "Cache-Control": "no-cache",
                    },
                    json={
                        "route": "q",
                        "message": body,
                        "language": "english" if is_ascii else "unicode",
                        "flash": 0,
                        "numbers": digits,
                    },
                    timeout=20,
                )
                try:
                    payload = resp.json()
                except ValueError:
                    payload = {}

                if resp.status_code >= 400 or payload.get("return") is False:
                    err_msg = payload.get("message") or resp.text[:300]
                    if isinstance(err_msg, list):
                        err_msg = "; ".join(str(x) for x in err_msg)
                    return ProviderResult(
                        ok=False,
                        status="failed",
                        provider="fast2sms",
                        message=f"Fast2SMS error (HTTP {resp.status_code}): {err_msg}",
                        data=payload,
                    )
                req_id = payload.get("request_id")
                return ProviderResult(
                    ok=True,
                    status="sent",
                    provider="fast2sms",
                    external_id=req_id,
                    message=f"SMS accepted by Fast2SMS for {digits} (request_id: {req_id}).",
                    data=payload,
                )
            except requests.RequestException as exc:
                return ProviderResult(
                    ok=False,
                    status="failed",
                    provider="fast2sms",
                    message=f"Fast2SMS connection error: {exc}",
                )

        if self.provider == "twilio":
            try:
                data = {"To": to_number, "From": self.sender_id, "Body": body}
                if status_callback_url:
                    data["StatusCallback"] = status_callback_url
                resp = requests.post(
                    f"https://api.twilio.com/2010-04-01/Accounts/{self.api_key}/Messages.json",
                    auth=(self.api_key, self.api_secret),
                    data=data,
                    timeout=20,
                )
                if resp.status_code >= 400:
                    return ProviderResult(
                        ok=False,
                        status="failed",
                        provider=self.provider,
                        message=f"Twilio SMS error (HTTP {resp.status_code}): {resp.text[:300]}",
                    )
                payload = resp.json()
                return ProviderResult(
                    ok=True,
                    status="sent",  # Only delivery webhook upgrades to 'delivered'
                    provider=self.provider,
                    external_id=payload.get("sid"),
                    message="SMS accepted by provider for sending (awaiting delivery confirmation).",
                    data=payload,
                )
            except requests.RequestException as exc:
                return ProviderResult(
                    ok=False,
                    status="failed",
                    provider=self.provider,
                    message=f"SMS connection error: {exc}",
                )

        if self.provider == "msg91":
            try:
                resp = requests.post(
                    "https://control.msg91.com/api/v5/flow/",
                    headers={"authkey": self.api_key, "Content-Type": "application/json"},
                    json={
                        "sender": self.sender_id,
                        "mobiles": to_number.lstrip("+"),
                        "message": body,
                    },
                    timeout=20,
                )
                if resp.status_code >= 400:
                    return ProviderResult(
                        ok=False,
                        status="failed",
                        provider=self.provider,
                        message=f"MSG91 error (HTTP {resp.status_code}): {resp.text[:300]}",
                    )
                payload = resp.json()
                return ProviderResult(
                    ok=True,
                    status="sent",
                    provider=self.provider,
                    external_id=payload.get("request_id"),
                    message="SMS accepted by MSG91 (awaiting delivery confirmation).",
                    data=payload,
                )
            except requests.RequestException as exc:
                return ProviderResult(
                    ok=False,
                    status="failed",
                    provider=self.provider,
                    message=f"MSG91 connection error: {exc}",
                )

        return ProviderResult(
            ok=False,
            status="unconfigured",
            provider=self.provider,
            message=f"Unsupported SMS provider '{self.provider}'.",
        )
