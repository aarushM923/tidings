"""The calls that actually send: Expo push, Resend email and Twilio text, plus a console fake.

Safety switch (docs/DECISIONS.md, "Phase 4"): a real provider is used only when
`DELIVERY_MODE=live` and the user's id is in `DELIVERY_ALLOWLIST`. Everyone else, and every
run in console mode, gets the console sender, which logs the message and sends nothing.
Texts also need `SMS_LIVE=true`, set once the toll-free number is verified (gate H3).

Sends are not retried: a retry after a timeout could deliver the same message twice, and
the spec says a message never goes twice. A failed send is recorded as `failed`.

Logs name users by the first 8 characters of their id, never by email or phone.
"""

from __future__ import annotations

import itertools
import logging
import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx

from tidings.config import APP_NAME, Settings
from tidings.delivery.model import Channel, Message, Recipient

log = logging.getLogger(__name__)

EXPO_SEND = "https://exp.host/--/api/v2/push/send"
EXPO_RECEIPTS = "https://exp.host/--/api/v2/push/getReceipts"
RESEND_EMAILS = "https://api.resend.com/emails"
TWILIO_MESSAGES = "https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
EXPO_BATCH = 100  # Expo takes at most 100 messages per request
RECEIPT_BATCH = 1000  # and at most 1,000 receipt ids


@dataclass(frozen=True)
class SendResult:
    ok: bool
    provider_id: str | None = None
    error: str | None = None
    tickets: tuple[tuple[str, str], ...] = ()  # push only: (Expo ticket id, device token)
    invalid_tokens: tuple[str, ...] = ()  # push only: tokens Expo says are gone


class Sender(Protocol):
    def send(self, to: Recipient, message: Message) -> SendResult: ...


def who(user_id: str) -> str:
    """How logs name a user: the start of their id, nothing personal."""
    return f"user {user_id[:8]}"


@dataclass
class ConsoleSender:
    """Logs what would be sent. Used in console mode and for anyone not on the allowlist."""

    sent: list[tuple[str, Message]] = field(default_factory=list)  # kept for tests

    def send(self, to: Recipient, message: Message) -> SendResult:
        self.sent.append((to.user_id, message))
        log.info(
            "[console] %s to %s: %s | %s",
            message.channel,
            who(to.user_id),
            message.title,
            message.body.replace("\n", " ")[:200],
        )
        return SendResult(ok=True, provider_id=f"console-{uuid.uuid4().hex[:12]}")


def _error(exc: httpx.HTTPError) -> str:
    """A short error for the deliveries table. Never the request body, which holds the
    address."""
    if isinstance(exc, httpx.HTTPStatusError):
        return f"HTTP {exc.response.status_code}"
    return type(exc).__name__


def _chunks(items: Sequence[Any], size: int) -> Iterable[Sequence[Any]]:
    it = iter(items)
    while chunk := list(itertools.islice(it, size)):
        yield chunk


# ---------------------------------------------------------------------------------------
# Expo push (SPEC 10.5)
# ---------------------------------------------------------------------------------------
class ExpoPush:
    def __init__(self, client: httpx.Client, access_token: str | None = None) -> None:
        self.client = client
        self.headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if access_token:
            self.headers["Authorization"] = f"Bearer {access_token}"

    def send(self, to: Recipient, message: Message) -> SendResult:
        tokens = list(to.push_tokens)
        if not tokens:
            return SendResult(ok=False, error="no device")
        body = [
            {
                "to": t,
                "title": message.title,
                "body": message.body,
                "data": {"url": message.url, "message": message.message_id},
                "sound": "default",
            }
            for t in tokens
        ]
        try:
            response = self.client.post(EXPO_SEND, json=body, headers=self.headers)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            return SendResult(ok=False, error=_error(exc))
        return parse_push_tickets(tokens, response.json())

    def receipts(self, ticket_ids: Sequence[str]) -> dict[str, str | None]:
        """Ticket id -> None if delivered to Apple or Google, else Expo's error code."""
        out: dict[str, str | None] = {}
        for chunk in _chunks(ticket_ids, RECEIPT_BATCH):
            response = self.client.post(
                EXPO_RECEIPTS, json={"ids": list(chunk)}, headers=self.headers
            )
            response.raise_for_status()
            out.update(parse_receipts(response.json()))
        return out


def parse_push_tickets(tokens: Sequence[str], answer: dict[str, Any]) -> SendResult:
    """Expo answers one ticket per token, in the same order:
    {"data": [{"status": "ok", "id": "..."}, {"status": "error", "details": {"error":
    "DeviceNotRegistered"}}]}."""
    tickets: list[tuple[str, str]] = []
    invalid: list[str] = []
    errors: list[str] = []
    for token, ticket in zip(tokens, answer.get("data", []), strict=False):
        if ticket.get("status") == "ok" and ticket.get("id"):
            tickets.append((str(ticket["id"]), token))
            continue
        code = str((ticket.get("details") or {}).get("error") or "error")
        errors.append(code)
        if code == "DeviceNotRegistered":
            invalid.append(token)
    return SendResult(
        ok=bool(tickets),
        provider_id=tickets[0][0] if tickets else None,
        error=None if tickets else (errors[0] if errors else "no ticket"),
        tickets=tuple(tickets),
        invalid_tokens=tuple(invalid),
    )


def parse_receipts(answer: dict[str, Any]) -> dict[str, str | None]:
    out: dict[str, str | None] = {}
    for ticket_id, receipt in (answer.get("data") or {}).items():
        if receipt.get("status") == "ok":
            out[ticket_id] = None
        else:
            out[ticket_id] = str((receipt.get("details") or {}).get("error") or "error")
    return out


# ---------------------------------------------------------------------------------------
# Resend email (SPEC 10.3)
# ---------------------------------------------------------------------------------------
class ResendEmail:
    def __init__(self, client: httpx.Client, api_key: str, domain: str) -> None:
        self.client = client
        self.api_key = api_key
        self.sender = f"{APP_NAME} <updates@{domain}>"

    def send(self, to: Recipient, message: Message) -> SendResult:
        body: dict[str, Any] = {
            "from": self.sender,
            "to": [to.email],
            "subject": message.title,
            "text": message.body,
            "html": message.html or "",
        }
        if message.unsubscribe_url:
            # One-click unsubscribe (RFC 8058): mail apps show their own button for it.
            body["headers"] = {
                "List-Unsubscribe": f"<{message.unsubscribe_url}>",
                "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
            }
        try:
            response = self.client.post(
                RESEND_EMAILS, json=body, headers={"Authorization": f"Bearer {self.api_key}"}
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            return SendResult(ok=False, error=_error(exc))
        return SendResult(ok=True, provider_id=str(response.json().get("id") or ""))


# ---------------------------------------------------------------------------------------
# Twilio text (SPEC 10.4)
# ---------------------------------------------------------------------------------------
class TwilioText:
    def __init__(self, client: httpx.Client, sid: str, token: str, from_number: str) -> None:
        self.client = client
        self.url = TWILIO_MESSAGES.format(sid=sid)
        self.auth = (sid, token)
        self.from_number = from_number

    def send(self, to: Recipient, message: Message) -> SendResult:
        if not to.phone:
            return SendResult(ok=False, error="no phone")
        try:
            response = self.client.post(
                self.url,
                data={"To": to.phone, "From": self.from_number, "Body": message.body},
                auth=self.auth,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            return SendResult(ok=False, error=_error(exc))
        return SendResult(ok=True, provider_id=str(response.json().get("sid") or ""))


# ---------------------------------------------------------------------------------------
# Choosing a sender
# ---------------------------------------------------------------------------------------
@dataclass
class Senders:
    """Picks the sender for each message: real only in live mode for allowlisted users."""

    console: ConsoleSender
    live: dict[Channel, Sender] = field(default_factory=dict)
    allowlist: frozenset[str] = frozenset()
    push: ExpoPush | None = None  # also used to check receipts

    def for_user(self, channel: Channel, user_id: str) -> Sender:
        if user_id in self.allowlist and channel in self.live:
            return self.live[channel]
        return self.console


def make_senders(settings: Settings, client: httpx.Client) -> Senders:
    """Real senders for the channels whose keys are set, when DELIVERY_MODE is live."""
    console = ConsoleSender()
    if settings.delivery_mode != "live":
        return Senders(console)
    live: dict[Channel, Sender] = {}
    push = ExpoPush(client, settings.expo_access_token)
    live["push"] = push
    if settings.resend_api_key and settings.email_domain:
        live["email"] = ResendEmail(client, settings.resend_api_key, settings.email_domain)
    if (
        settings.sms_live
        and settings.twilio_account_sid
        and settings.twilio_auth_token
        and settings.twilio_from_number
    ):
        live["sms"] = TwilioText(
            client,
            settings.twilio_account_sid,
            settings.twilio_auth_token,
            settings.twilio_from_number,
        )
    log.info(
        "Live delivery for %d allowlisted user(s) on: %s",
        len(settings.delivery_allowlist),
        ", ".join(sorted(live)),
    )
    return Senders(console, live, frozenset(settings.delivery_allowlist), push)
