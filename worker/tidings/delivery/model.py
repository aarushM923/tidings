"""The shapes delivery works with: who gets messages, what they are about, and what to send.

Nothing here talks to the database or a provider; `rules.py` decides, `dispatch.py` runs it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Any, Literal

Channel = Literal["push", "email", "sms"]
CHANNELS: tuple[Channel, ...] = ("push", "email", "sms")
Status = Literal["queued", "held_quiet", "sent", "failed", "capped"]


@dataclass(frozen=True)
class Recipient:
    """One user and the delivery settings from their profile (SPEC 7)."""

    user_id: str
    email: str
    timezone: str = "America/New_York"
    quiet_start: time = time(21, 0)
    quiet_end: time = time(7, 0)
    sensitivity: str = "normal"
    email_on: bool = True
    instant_email_on: bool = True
    push_on: bool = True
    sms_on: bool = False  # the database only allows this with a confirmed phone
    digest_on: bool = True
    weekly_on: bool = True
    briefing_on: bool = True  # the 9:00 morning briefing notification
    phone: str | None = None
    push_tokens: tuple[str, ...] = ()  # valid tokens only
    symbols: frozenset[str] = frozenset()  # the watchlist


@dataclass(frozen=True)
class EarningsDate:
    """One earnings calendar row, for the morning briefing."""

    symbol: str
    report_date: date
    hour: str | None  # bmo (before the open), amc (after the close), dmh, or unknown


@dataclass(frozen=True)
class AlertEvent:
    """A stored tier 1 event, as dispatch needs it."""

    id: str
    symbol: str
    kind: str
    tier: int
    title: str
    summary: str
    occurred_at: datetime
    payload: dict[str, Any] = field(default_factory=dict)
    security_kind: str = "stock"  # stock, etf or adr; ETFs have smaller price thresholds
    name: str = ""  # company name, for email headings
    created_at: datetime | None = None  # when it was first stored

    @property
    def stored_at(self) -> datetime:
        return self.created_at or self.occurred_at


@dataclass(frozen=True)
class Alert:
    """An event to tell one user about. `level` is the multiple of the user's price
    threshold the move has reached (SPEC 9.2), negative for a fall, so a move that reverses
    direction during the day counts afresh. It is 0 for every other kind."""

    event: AlertEvent
    level: int = 0


@dataclass(frozen=True)
class Message:
    """What one provider call sends. A merged message covers several alerts."""

    channel: Channel
    title: str  # push title, email subject; unused for texts
    body: str  # push body, plain-text email, the whole text message
    url: str  # where tapping or clicking leads, like tidings://event/<id>
    html: str | None = None  # email only
    unsubscribe_url: str | None = None  # email only, for the one-click header
    alerts: tuple[Alert, ...] = ()
    # The deliveries rows' message_id. Push carries it so the app can log which message was
    # opened, for the push open rate (SPEC 13, Phase 6).
    message_id: str | None = None
