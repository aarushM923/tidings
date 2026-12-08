"""Who gets which tier 1 alert, on which channel, and when (SPEC 9.2, 10.1, 10.2).

Everything here is a pure function of its inputs, so each rule has a hand-checked test.

- Price moves alert at the user's threshold, then again at each next multiple of it, per
  day and direction (9.2). Every other tier 1 event alerts once.
- Per user per day: at most 4 pushes, 4 instant emails and 2 texts. Past a cap the alert
  is marked `capped` and waits for the next daily digest.
- Quiet hours (default 21:00 to 7:00 in the user's time zone) hold pushes and texts. Email
  is not held. When quiet hours end, everything held goes out as one merged message,
  together with anything new in that run.
- 3 or more alerts for one user in one run go out as one merged message.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from decimal import Decimal
from typing import Literal, cast
from zoneinfo import ZoneInfo

from tidings.delivery.model import Alert, AlertEvent, Channel, Recipient
from tidings.events.fmt import pct
from tidings.events.prices import Sensitivity, direction_of, new_alert_level, threshold

CAPS: dict[Channel, int] = {"push": 4, "email": 4, "sms": 2}
MERGE_AT = 3  # this many alerts in one run become one message
HELD: tuple[Channel, ...] = ("push", "sms")  # held in quiet hours; email is not


def local_time(now: datetime, tz: str) -> datetime:
    return now.astimezone(ZoneInfo(tz))


def in_quiet_hours(at: time, start: time, end: time) -> bool:
    """True from `start` up to, not including, `end`. The usual window crosses midnight
    (21:00 to 7:00): 20:59 is not quiet, 21:00 is, 6:59 is, 7:00 is not."""
    if start == end:
        return False  # no quiet hours
    if start < end:
        return start <= at < end
    return at >= start or at < end


def channels_for(r: Recipient) -> list[Channel]:
    """The channels this user gets instant alerts on (SPEC 10.1)."""
    out: list[Channel] = []
    if r.push_on and r.push_tokens:
        out.append("push")
    if r.email_on and r.instant_email_on and r.email:
        out.append("email")
    if r.sms_on and r.phone:
        out.append("sms")
    return out


def price_alert_level(event: AlertEvent, sensitivity: str, last_level: int) -> int | None:
    """The level to alert this user at for a price move, or None for no alert.
    `last_level` is the highest level already alerted today in the move's direction."""
    change = Decimal(str(event.payload.get("change", "0")))
    limit = threshold(event.security_kind, cast(Sensitivity, sensitivity))
    return new_alert_level(change, limit, last_level)


def move_direction(event: AlertEvent) -> Literal["up", "down"]:
    return direction_of(Decimal(str(event.payload.get("change", "0"))))


# ---------------------------------------------------------------------------------------
# Planning one channel for one user in one run
# ---------------------------------------------------------------------------------------
PlanStatus = Literal["send", "held_quiet", "capped"]


@dataclass(frozen=True)
class Planned:
    """One message to send (or hold, or cap) and the alerts it covers."""

    status: PlanStatus
    alerts: tuple[Alert, ...]


def plan_channel(
    channel: Channel,
    new: list[Alert],
    held: list[Alert],
    sent_today: int,
    quiet: bool,
) -> list[Planned]:
    """Decide what happens to this run's alerts on one channel.

    `held` are alerts held earlier in quiet hours, still waiting. `sent_today` counts the
    messages already sent on this channel today (a merged message counts once).
    """
    if channel in HELD and quiet:
        return [Planned("held_quiet", (a,)) for a in new]

    waiting = [*held, *new]
    if not waiting:
        return []
    # Held alerts always go out merged with whatever is new; so do 3 or more at once.
    if held or len(waiting) >= MERGE_AT:
        groups = [tuple(waiting)] if len(waiting) > 1 else [(waiting[0],)]
    else:
        groups = [(a,) for a in waiting]

    room = max(0, CAPS[channel] - sent_today)
    plan: list[Planned] = []
    for g in groups:
        if room > 0:
            plan.append(Planned("send", g))
            room -= 1
        else:
            plan.append(Planned("capped", g))
    return plan


# ---------------------------------------------------------------------------------------
# Words
# ---------------------------------------------------------------------------------------
def short_label(e: AlertEvent) -> str:
    """A few words for a merged message: "AAPL down 6.2%", "MSFT 8-K", "NVDA earnings beat"."""
    if e.kind == "price_move":
        change = Decimal(str(e.payload.get("change", "0")))
        return f"{e.symbol} {'up' if change >= 0 else 'down'} {pct(change)}"
    if e.kind == "filing_8k":
        return f"{e.symbol} 8-K"
    if e.kind == "filing_6k":
        return f"{e.symbol} 6-K"
    if e.kind == "earnings_result":
        word = e.title.split(" ", 1)[0].lower()  # "Beat the EPS estimate..." -> "beat"
        return (
            f"{e.symbol} earnings {word}"
            if word in ("beat", "missed", "matched")
            else f"{e.symbol} earnings"
        )
    if e.kind == "insider_buy":
        return f"{e.symbol} insider buy"
    if e.kind == "insider_sell":
        return f"{e.symbol} insider sale"
    if e.kind == "risk_factors_changed":
        return f"{e.symbol} risk factors"
    return e.symbol


def headline(e: AlertEvent) -> str:
    """The title of a single alert: "AAPL down 6.2%" for a move, else "MSFT" and the event."""
    if e.kind == "price_move":
        return short_label(e)
    return f"{e.symbol} {e.title[:1].lower()}{e.title[1:]}" if e.title else e.symbol


def merged_headline(alerts: tuple[Alert, ...]) -> str:
    """The title of a merged message, "3 updates". `merged_body` lists them."""
    return f"{len(alerts)} updates"


def merged_body(alerts: tuple[Alert, ...]) -> str:
    return ", ".join(short_label(a.event) for a in alerts)


SMS_LIMIT = 160  # one segment, no links (SPEC 10.4)


def sms_text(alerts: tuple[Alert, ...]) -> str:
    """ "Tidings: AAPL down 6.2% today. Likely cause: iPhone forecast cut. Open the app for
    details." The cause is dropped, then cut, to stay within one segment."""
    end = " Open the app for details."
    if len(alerts) > 1:
        text = f"Tidings: {len(alerts)} updates, {merged_body(alerts)}."
    else:
        e = alerts[0].event
        what = headline(e) + (" today" if e.kind == "price_move" else "")
        text = f"Tidings: {what}."
        reason = e.summary.strip().rstrip(".")
        if e.kind == "price_move" and reason and not reason.startswith("No clear news"):
            with_reason = f"{text} Likely cause: {reason}."
            if len(with_reason) + len(end) <= SMS_LIMIT:
                text = with_reason
    if len(text) + len(end) > SMS_LIMIT:
        text = text[: SMS_LIMIT - len(end) - 1].rstrip() + "."
    return text + end
