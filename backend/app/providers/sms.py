"""SMS gateway adapter (Fast2SMS / Twilio / MSG91 compatible).

Honest behavior:
- NEVER claims an SMS was delivered just because the gateway accepted it
  ("SMS sent successfully" -> status="sent", awaiting Delivery Report confirmation).
- NEVER auto-switches between Fast2SMS Quick ('q') and DLT ('dlt') routes.
- NEVER logs API keys or unmasked patient mobile numbers.
- NEVER attempts to attach audio files to standard SMS for keypad phones.
"""
import logging
import os
import re
import requests
from app.providers.base import ProviderResult

logger = logging.getLogger("carebridge.sms")

FAST2SMS_SEND_URL = "https://www.fast2sms.com/dev/bulkV2"
FAST2SMS_DLR_URL = "https://www.fast2sms.com/dev/dlr/{request_id}"
FAST2SMS_WALLET_URL = "https://www.fast2sms.com/dev/wallet"


def mask_phone_number(phone: str | None) -> str:
    """Mask a phone number for safe logs (e.g. +919876543210 -> ******3210)."""
    digits = re.sub(r"\D", "", phone or "")
    if not digits:
        return "<missing>"
    if len(digits) <= 4:
        return "*" * len(digits)
    return ("*" * (len(digits) - 4)) + digits[-4:]


def normalize_indian_mobile(to_number: str | None) -> tuple[str | None, str | None]:
    """Normalize and strictly validate a 10-digit Indian mobile number for Fast2SMS.

    Accepted formats:
      - 9876543210
      - 09876543210
      - 919876543210
      - +91 98765-43210
      - 00919876543210

    Returns: (digits_10, error_message)
    """
    raw = (to_number or "").strip()
    if not raw:
        return None, "Mobile number is missing."

    digits = re.sub(r"\D", "", raw)
    if digits.startswith("0091") and len(digits) == 14:
        digits = digits[4:]
    elif digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    elif digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]

    if len(digits) != 10:
        return None, (
            f"Invalid Indian mobile number '{mask_phone_number(raw)}' "
            f"(expected 10 digits after stripping +91/0, got {len(digits)})."
        )

    if digits[0] not in ("6", "7", "8", "9"):
        return None, (
            f"Invalid Indian mobile number '{mask_phone_number(raw)}': "
            "Indian mobile numbers must start with 6, 7, 8, or 9."
        )

    return digits, None


def _map_fast2sms_dlr_status(raw_status: str | None) -> str:
    """Normalize Fast2SMS delivery report status to queued | sent | delivered | failed."""
    val = (raw_status or "").strip().lower()
    if val in ("delivered", "delivrd", "success", "delivered_to_handset"):
        return "delivered"
    if val in ("failed", "undelivered", "undeliv", "rejected", "expired", "dnd", "blocked", "error", "invalid"):
        return "failed"
    if val in ("queued", "pending", "inqueue", "in_queue", "scheduled", "waiting"):
        return "queued"
    return "sent"


def _extract_fast2sms_message(payload: dict, fallback: str = "") -> str:
    msg = payload.get("message")
    if isinstance(msg, list):
        return "; ".join(str(x) for x in msg if x is not None).strip() or fallback
    if msg is None:
        return fallback
    return str(msg).strip() or fallback


class SMSProviderAdapter:
    def __init__(
        self,
        provider: str,
        api_key: str,
        api_secret: str = "",
        sender_id: str = "",
        fast2sms_api_key: str = "",
        enabled: bool = True,
        fast2sms_route: str = "q",
        fast2sms_dlt_message_id: str = "",
    ):
        self.provider = (provider or "twilio").strip().lower()
        self.api_key = (api_key or "").strip()
        self.api_secret = (api_secret or "").strip()
        self.sender_id = (sender_id or "").strip()
        self.fast2sms_api_key = (fast2sms_api_key or "").strip()
        self.enabled = bool(enabled)
        self.fast2sms_route = (fast2sms_route or "q").strip().lower()
        self.fast2sms_dlt_message_id = (fast2sms_dlt_message_id or "").strip()

    @property
    def _effective_fast2sms_key(self) -> str:
        return self.fast2sms_api_key or self.api_key

    @property
    def is_configured(self) -> bool:
        if not self.enabled:
            return False
        if self.provider == "fast2sms":
            if not self._effective_fast2sms_key:
                return False
            if self.fast2sms_route == "dlt":
                return bool(self.sender_id and self.fast2sms_dlt_message_id)
            return self.fast2sms_route == "q"
        if self.provider == "twilio":
            return bool(self.api_key and self.api_secret and self.sender_id)
        if self.provider == "msg91":
            return bool(self.api_key and self.sender_id)
        return False

    def validate_fast2sms_config(self) -> tuple[bool, str | None]:
        """Validate Fast2SMS route and required credentials WITHOUT sending any SMS."""
        _env_hint = "Vercel Environment Variables" if os.getenv("VERCEL") else "backend .env"
        if not self.enabled:
            return False, f"SMS sending is disabled (SMS_ENABLED=false in {_env_hint})."
        if not self._effective_fast2sms_key:
            return False, f"FAST2SMS_API_KEY is missing in {_env_hint}."
        if self.fast2sms_route not in ("q", "dlt"):
            return False, (
                f"Invalid FAST2SMS_ROUTE='{self.fast2sms_route}'. "
                "Use 'q' (Quick SMS) or 'dlt' (DLT SMS). CareBridge AI will not auto-switch routes."
            )
        if self.fast2sms_route == "dlt":
            if not self.sender_id:
                return False, "FAST2SMS_ROUTE=dlt requires an approved 3–6 character SMS_SENDER_ID."
            if not (3 <= len(self.sender_id) <= 6) or not self.sender_id.isalnum():
                return False, (
                    f"SMS_SENDER_ID '{self.sender_id}' is invalid for DLT. "
                    "Use your approved 3–6 character alphanumeric DLT header."
                )
            if not self.fast2sms_dlt_message_id:
                return False, (
                    "FAST2SMS_ROUTE=dlt requires FAST2SMS_DLT_MESSAGE_ID "
                    "(the short Message ID from Fast2SMS DLT Manager)."
                )
            if self.fast2sms_dlt_message_id.isdigit() and len(self.fast2sms_dlt_message_id) >= 15:
                return False, (
                    "FAST2SMS_DLT_MESSAGE_ID appears to be a 19-digit DLT Content Template ID. "
                    "Fast2SMS requires the short Message ID shown on the template card in DLT Manager."
                )
        return True, None

    def send_sms(
        self,
        to_number: str,
        body: str,
        status_callback_url: str | None = None,
        dlt_variables: list[str] | str | None = None,
    ) -> ProviderResult:
        masked_to = mask_phone_number(to_number)
        logger.info(
            "SMS send triggered: provider=%s route=%s to=%s",
            self.provider,
            self.fast2sms_route if self.provider == "fast2sms" else "n/a",
            masked_to,
        )

        if not self.enabled:
            logger.warning("SMS skipped (disabled): provider=%s to=%s", self.provider, masked_to)
            return ProviderResult(
                ok=False,
                status="unconfigured",
                provider=self.provider,
                message=f"SMS sending is disabled (SMS_ENABLED=false in {'Vercel Environment Variables' if os.getenv('VERCEL') else 'backend .env'}).",
                data={"masked_to": masked_to},
            )

        if self.provider == "fast2sms":
            return self._send_fast2sms(to_number, body, dlt_variables=dlt_variables)

        if not self.is_configured:
            logger.warning("SMS skipped (unconfigured): provider=%s to=%s", self.provider, masked_to)
            return ProviderResult(
                ok=False,
                status="unconfigured",
                provider=self.provider,
                message=(
                    f"SMS provider ({self.provider}) is not configured. Check your API key settings in {'Vercel Environment Variables' if os.getenv('VERCEL') else 'backend .env'}. "
                    "Message was NOT sent."
                ),
                data={"masked_to": masked_to},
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
                    err = resp.text[:300]
                    logger.error("Twilio SMS failed: to=%s http=%s err=%s", masked_to, resp.status_code, err)
                    return ProviderResult(
                        ok=False,
                        status="failed",
                        provider=self.provider,
                        message=f"Twilio SMS error (HTTP {resp.status_code}): {err}",
                        data={"http_status": resp.status_code, "masked_to": masked_to},
                    )
                payload = resp.json()
                sid = payload.get("sid")
                logger.info("Twilio SMS accepted: to=%s http=%s sid=%s", masked_to, resp.status_code, sid)
                return ProviderResult(
                    ok=True,
                    status="sent",  # Only delivery webhook upgrades to 'delivered'
                    provider=self.provider,
                    external_id=sid,
                    message="SMS accepted by provider for sending (awaiting delivery confirmation).",
                    data={"http_status": resp.status_code, "masked_to": masked_to, "request_id": sid},
                )
            except requests.RequestException as exc:
                logger.error("Twilio SMS network error: to=%s err=%s", masked_to, exc)
                return ProviderResult(
                    ok=False,
                    status="failed",
                    provider=self.provider,
                    message=f"SMS connection error: {exc}",
                    data={"masked_to": masked_to},
                )

        if self.provider == "msg91":
            try:
                resp = requests.post(
                    "https://control.msg91.com/api/v5/flow/",
                    headers={"authkey": self.api_key, "Content-Type": "application/json"},
                    json={
                        "sender": self.sender_id,
                        "mobiles": (to_number or "").lstrip("+"),
                        "message": body,
                    },
                    timeout=20,
                )
                if resp.status_code >= 400:
                    err = resp.text[:300]
                    logger.error("MSG91 SMS failed: to=%s http=%s err=%s", masked_to, resp.status_code, err)
                    return ProviderResult(
                        ok=False,
                        status="failed",
                        provider=self.provider,
                        message=f"MSG91 error (HTTP {resp.status_code}): {err}",
                        data={"http_status": resp.status_code, "masked_to": masked_to},
                    )
                payload = resp.json()
                req_id = payload.get("request_id")
                logger.info("MSG91 SMS accepted: to=%s http=%s request_id=%s", masked_to, resp.status_code, req_id)
                return ProviderResult(
                    ok=True,
                    status="sent",
                    provider=self.provider,
                    external_id=req_id,
                    message="SMS accepted by MSG91 (awaiting delivery confirmation).",
                    data={"http_status": resp.status_code, "masked_to": masked_to, "request_id": req_id},
                )
            except requests.RequestException as exc:
                logger.error("MSG91 SMS network error: to=%s err=%s", masked_to, exc)
                return ProviderResult(
                    ok=False,
                    status="failed",
                    provider=self.provider,
                    message=f"MSG91 connection error: {exc}",
                    data={"masked_to": masked_to},
                )

        return ProviderResult(
            ok=False,
            status="unconfigured",
            provider=self.provider,
            message=f"Unsupported SMS provider '{self.provider}'.",
            data={"masked_to": masked_to},
        )

    def _send_fast2sms(
        self,
        to_number: str,
        body: str,
        dlt_variables: list[str] | str | None = None,
    ) -> ProviderResult:
        masked_to = mask_phone_number(to_number)
        ok_cfg, cfg_err = self.validate_fast2sms_config()
        if not ok_cfg:
            logger.error(
                "Fast2SMS config invalid: route=%s to=%s reason=%s",
                self.fast2sms_route,
                masked_to,
                cfg_err,
            )
            return ProviderResult(
                ok=False,
                status="unconfigured",
                provider="fast2sms",
                message=cfg_err or "Fast2SMS configuration is incomplete.",
                data={"route": self.fast2sms_route, "masked_to": masked_to, "failure_reason": cfg_err},
            )

        digits, phone_err = normalize_indian_mobile(to_number)
        if phone_err or not digits:
            logger.warning("Fast2SMS invalid mobile rejected: to=%s reason=%s", masked_to, phone_err)
            return ProviderResult(
                ok=False,
                status="failed",
                provider="fast2sms",
                message=phone_err or "Invalid Indian mobile number.",
                data={"route": self.fast2sms_route, "masked_to": masked_to, "failure_reason": phone_err},
            )

        if self.fast2sms_route == "dlt":
            if isinstance(dlt_variables, list):
                variables_str = "|".join(str(v).replace("|", " ").strip() for v in dlt_variables)
            elif isinstance(dlt_variables, str):
                variables_str = dlt_variables.strip()
            else:
                variables_str = ""
            json_payload: dict = {
                "route": "dlt",
                "sender_id": self.sender_id,
                "message": self.fast2sms_dlt_message_id,
                "flash": 0,
                "numbers": digits,
            }
            if variables_str:
                json_payload["variables_values"] = variables_str
        else:
            is_ascii = all(ord(ch) < 128 for ch in (body or ""))
            json_payload = {
                "route": "q",
                "message": body,
                "language": "english" if is_ascii else "unicode",
                "flash": 0,
                "numbers": digits,
            }

        try:
            resp = requests.post(
                FAST2SMS_SEND_URL,
                headers={
                    "authorization": self._effective_fast2sms_key,
                    "Content-Type": "application/json",
                    "Cache-Control": "no-cache",
                },
                json=json_payload,
                timeout=20,
            )
        except requests.Timeout:
            err = "Fast2SMS API request timed out after 20 seconds."
            logger.error("Fast2SMS timeout: route=%s to=%s", self.fast2sms_route, masked_to)
            return ProviderResult(
                ok=False,
                status="failed",
                provider="fast2sms",
                message=err,
                data={"route": self.fast2sms_route, "masked_to": masked_to, "failure_reason": err},
            )
        except requests.RequestException as exc:
            err = f"Fast2SMS network error: {exc}"
            logger.error("Fast2SMS network error: route=%s to=%s err=%s", self.fast2sms_route, masked_to, exc)
            return ProviderResult(
                ok=False,
                status="failed",
                provider="fast2sms",
                message=err,
                data={"route": self.fast2sms_route, "masked_to": masked_to, "failure_reason": err},
            )

        try:
            payload = resp.json()
        except ValueError:
            payload = {}

        raw_msg = _extract_fast2sms_message(payload, resp.text[:300].strip())
        req_id = payload.get("request_id")

        if resp.status_code >= 400 or payload.get("return") is not True:
            failure_reason = raw_msg or f"HTTP {resp.status_code} rejected by Fast2SMS"
            logger.error(
                "Fast2SMS rejected: route=%s to=%s http=%s request_id=%s reason=%s",
                self.fast2sms_route,
                masked_to,
                resp.status_code,
                req_id,
                failure_reason,
            )
            return ProviderResult(
                ok=False,
                status="failed",
                provider="fast2sms",
                external_id=req_id,
                message=f"Fast2SMS error (HTTP {resp.status_code}): {failure_reason}",
                data={
                    "http_status": resp.status_code,
                    "route": self.fast2sms_route,
                    "masked_to": masked_to,
                    "request_id": req_id,
                    "raw_response_message": raw_msg,
                    "failure_reason": failure_reason,
                    "return": payload.get("return"),
                },
            )

        # IMPORTANT: "SMS sent successfully" from Fast2SMS means ACCEPTED/SENT by gateway,
        # NOT confirmed delivered to the handset! Only the Delivery Report API sets 'delivered'.
        logger.info(
            "Fast2SMS accepted: route=%s to=%s http=%s request_id=%s msg=%s",
            self.fast2sms_route,
            masked_to,
            resp.status_code,
            req_id,
            raw_msg,
        )
        return ProviderResult(
            ok=True,
            status="sent",
            provider="fast2sms",
            external_id=req_id,
            message=(
                f"Accepted by Fast2SMS ({raw_msg or 'queued for delivery'}) "
                f"for {masked_to} [request_id: {req_id}]. "
                "Status is SENT — check Delivery Report to confirm actual handset delivery."
            ),
            data={
                "http_status": resp.status_code,
                "route": self.fast2sms_route,
                "masked_to": masked_to,
                "request_id": req_id,
                "raw_response_message": raw_msg,
                "delivery_report_available": bool(req_id),
                "return": True,
            },
        )

    def fetch_delivery_report(self, request_id: str) -> ProviderResult:
        """Query Fast2SMS Delivery Report API (GET /dev/dlr/{request_id}).

        Returns normalized status in: queued | sent | delivered | failed.
        """
        rid = (request_id or "").strip()
        if self.provider != "fast2sms":
            return ProviderResult(
                ok=False,
                status="unconfigured",
                provider=self.provider,
                message=f"Delivery Report polling is only implemented for Fast2SMS (current: {self.provider}).",
            )
        if not self._effective_fast2sms_key:
            return ProviderResult(
                ok=False,
                status="unconfigured",
                provider="fast2sms",
                message=f"FAST2SMS_API_KEY is missing in {'Vercel Environment Variables' if os.getenv('VERCEL') else 'backend .env'}.",
            )
        if not rid:
            return ProviderResult(
                ok=False,
                status="failed",
                provider="fast2sms",
                message="Missing Fast2SMS request_id; cannot fetch delivery report.",
            )

        logger.info("Fast2SMS DLR check triggered: request_id=%s", rid)
        try:
            resp = requests.get(
                FAST2SMS_DLR_URL.format(request_id=rid),
                headers={"authorization": self._effective_fast2sms_key, "Cache-Control": "no-cache"},
                timeout=15,
            )
        except requests.Timeout:
            err = "Fast2SMS Delivery Report API timed out."
            logger.error("Fast2SMS DLR timeout: request_id=%s", rid)
            return ProviderResult(ok=False, status="failed", provider="fast2sms", external_id=rid, message=err)
        except requests.RequestException as exc:
            err = f"Fast2SMS Delivery Report network error: {exc}"
            logger.error("Fast2SMS DLR error: request_id=%s err=%s", rid, exc)
            return ProviderResult(ok=False, status="failed", provider="fast2sms", external_id=rid, message=err)

        try:
            payload = resp.json()
        except ValueError:
            payload = {}

        if resp.status_code >= 400 or payload.get("return") is False:
            err_msg = _extract_fast2sms_message(payload, resp.text[:300].strip())
            logger.error("Fast2SMS DLR rejected: request_id=%s http=%s reason=%s", rid, resp.status_code, err_msg)
            return ProviderResult(
                ok=False,
                status="failed",
                provider="fast2sms",
                external_id=rid,
                message=f"Fast2SMS DLR error (HTTP {resp.status_code}): {err_msg}",
                data={"http_status": resp.status_code, "request_id": rid, "failure_reason": err_msg},
            )

        # Normalize diverse Fast2SMS DLR response shapes into sanitized per-number reports
        raw_rows = payload.get("data") or payload.get("report") or payload.get("dlr") or []
        if isinstance(raw_rows, dict):
            raw_rows = [raw_rows]
        if not isinstance(raw_rows, list):
            raw_rows = []

        reports = []
        statuses = []
        failure_reasons = []
        for row in raw_rows:
            if not isinstance(row, dict):
                continue
            raw_st = (
                row.get("status")
                or row.get("delivery_status")
                or row.get("dlr_status")
                or "sent"
            )
            norm_st = _map_fast2sms_dlr_status(str(raw_st))
            reason = row.get("reason") or row.get("error") or row.get("description") or None
            num_masked = mask_phone_number(str(row.get("number") or row.get("mobile") or row.get("to") or ""))
            statuses.append(norm_st)
            if norm_st == "failed" and reason:
                failure_reasons.append(str(reason))
            reports.append({
                "masked_to": num_masked,
                "raw_status": str(raw_st),
                "status": norm_st,
                "reason": str(reason) if reason else None,
                "delivery_time": row.get("delivery_time") or row.get("delivered_at") or None,
                "sms_count": row.get("sms_count") or row.get("count") or None,
            })

        if not statuses:
            # No rows returned yet — Fast2SMS accepted request_id, report still pending
            overall = "queued" if "pending" in _extract_fast2sms_message(payload, "").lower() else "sent"
        elif "delivered" in statuses and "failed" not in statuses:
            overall = "delivered"
        elif all(s == "failed" for s in statuses):
            overall = "failed"
        elif "queued" in statuses:
            overall = "queued"
        elif "delivered" in statuses:
            overall = "delivered"
        else:
            overall = "sent"

        reason_summary = "; ".join(failure_reasons) if failure_reasons else None
        logger.info(
            "Fast2SMS DLR result: request_id=%s http=%s status=%s rows=%d reason=%s",
            rid,
            resp.status_code,
            overall,
            len(reports),
            reason_summary,
        )
        summary_msg = (
            f"Fast2SMS delivery status for {rid}: {overall.upper()}"
            + (f" ({reason_summary})" if reason_summary else "")
            + ("" if reports else " (awaiting carrier delivery report)")
        )
        return ProviderResult(
            ok=True,
            status=overall,
            provider="fast2sms",
            external_id=rid,
            message=summary_msg,
            data={
                "http_status": resp.status_code,
                "request_id": rid,
                "delivery_status": overall,
                "failure_reason": reason_summary,
                "reports": reports,
                "raw_response_message": _extract_fast2sms_message(payload, ""),
            },
        )
