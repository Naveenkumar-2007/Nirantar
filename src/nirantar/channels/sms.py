"""SMS over India's DLT (ADR-0036), sent through Exotel.

TRAI's TCCCPR rules: every commercial SMS carries the sender's DLT entity id (principal entity), a registered 6-letter
header (sender id) and the id of a content template registered on the DLT portal; the text must match that template,
with variables only where the template has {#var#}. A mismatch is dropped by the operator's scrubber — silently.
So Nirantar checks the match BEFORE sending and refuses loudly when it fails.

Config (deployment): EXOTEL_ACCOUNT_SID, EXOTEL_API_KEY, EXOTEL_API_TOKEN, EXOTEL_SUBDOMAIN (shared with voice),
SMS_SENDER_ID (the DLT header), DLT_ENTITY_ID. Templates: `python -m nirantar.admin sms-templates` prints the exact
text to register for each key and language; `register-sms-template` stores the id the portal issued.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any

import httpx

from nirantar.core.errors import NirantarError

VAR = "{#var#}"
MAX_VAR_CHARS = 30                                   # DLT: a {#var#} holds at most 30 characters


class SmsError(NirantarError):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(f"sms {status}: {message}")
        self.status = status


class DltMismatch(NirantarError):
    """The text does not match the registered DLT template: it would be dropped by the operator."""


def to_dlt_text(registry_body: str) -> str:
    """Registry template ("…{amount} will be debited on {date}…") → the text to register on the DLT portal."""
    return re.sub(r"\{[a-z_]+\}", VAR, registry_body)


def dlt_regex(registered_text: str) -> re.Pattern[str]:
    parts = [re.escape(p) for p in registered_text.split(VAR)]
    return re.compile("^" + f"(.{{1,{MAX_VAR_CHARS}}})".join(parts) + "$", re.DOTALL)


def check_dlt(text: str, registered_text: str) -> None:
    if not dlt_regex(registered_text).match(text):
        raise DltMismatch("the message does not match its registered DLT template (or a value is longer than "
                          f"{MAX_VAR_CHARS} characters); the operator would drop it")


# Exotel SMS status → comms.messages.status
STATUS = {"queued": "sent", "sending": "sent", "submitted": "sent", "sent": "sent", "delivered": "delivered",
          "failed": "failed", "failed-dnd": "failed"}


@dataclass(frozen=True)
class SentSms:
    sid: str
    status: str


class ExotelSms:
    def __init__(self, account_sid: str, api_key: str, api_token: str, subdomain: str, sender_id: str,
                 entity_id: str, *, client: httpx.Client | None = None) -> None:
        if not all((account_sid, api_key, api_token, subdomain, sender_id, entity_id)):
            raise ValueError("exotel sms: credentials, sender id and DLT entity id are required")
        host = subdomain.removeprefix("https://").removeprefix("http://").strip("/")
        self.sender_id, self.entity_id = sender_id, entity_id
        self._url = f"https://{host}/v1/Accounts/{account_sid}/Sms/send.json"
        self._http = client or httpx.Client(auth=(api_key, api_token), timeout=15.0)

    @classmethod
    def from_env(cls) -> ExotelSms | None:
        keys = ("EXOTEL_ACCOUNT_SID", "EXOTEL_API_KEY", "EXOTEL_API_TOKEN", "EXOTEL_SUBDOMAIN", "SMS_SENDER_ID",
                "DLT_ENTITY_ID")
        vals = [os.environ.get(k, "").strip() for k in keys]
        return cls(*vals) if all(vals) else None

    def send(self, to_digits: str, text: str, dlt_template_id: str, sms_type: str,
             status_callback: str | None = None) -> SentSms:
        data: dict[str, Any] = {"From": self.sender_id, "To": to_digits, "Body": text, "DltEntityId": self.entity_id,
                                "DltTemplateId": dlt_template_id, "SmsType": sms_type, "Priority": "high"}
        if status_callback:
            data["StatusCallback"] = status_callback
        r = self._http.post(self._url, data=data)
        if r.status_code >= 300:
            try:
                rest = r.json().get("RestException", {})
                msg = str(rest.get("Message") or r.text)[:200]
            except ValueError:
                msg = r.text[:200]
            raise SmsError(r.status_code, msg)
        sms = r.json().get("SMSMessage", {})
        return SentSms(str(sms["Sid"]), STATUS.get(str(sms.get("Status", "queued")).lower(), "sent"))
