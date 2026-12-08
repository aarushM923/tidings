"""Tier 1 dispatch: the last step of every tick (SPEC 9.5, 10.1, 10.2).

For each user with at least one channel turned on:

1. Find today's tier 1 events for stocks on their watchlist. A price move counts only when
   it has reached a new multiple of the user's threshold (9.2).
2. For each channel, drop what this channel already got (the `deliveries` table), add what
   was held in quiet hours, and let `rules.plan_channel` decide: send, hold or cap.
3. Record each message in `deliveries` as `queued` before sending. The unique index means a
   second run that overlaps this one cannot claim the same alert, so nothing goes twice.
   After the send the rows become `sent` or `failed` and are committed at once.

Pushes are checked again about 15 minutes later (`check_receipts`): a device Expo reports
as no longer registered gets its token marked invalid.
"""

from __future__ import annotations

import logging
from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

from tidings.clock import to_ny
from tidings.delivery.messages import Links, alert_message
from tidings.delivery.model import Alert, AlertEvent, Channel, Recipient, Status
from tidings.delivery.rules import (
    CAPS,
    HELD,
    Planned,
    channels_for,
    in_quiet_hours,
    local_time,
    move_direction,
    plan_channel,
    price_alert_level,
)
from tidings.delivery.senders import ExpoPush, Senders, who
from tidings.delivery.store import DeliveryRow, DeliveryStore, HeldAlert, new_message_id

log = logging.getLogger(__name__)

# Events older than this are not alerted. It covers a worker that missed a few ticks and
# keeps someone who adds a stock in the evening from getting that morning's news pushed.
WINDOW = timedelta(hours=12)
RECEIPT_DELAY = timedelta(minutes=15)  # Expo asks to wait about 15 minutes for receipts

# Texts stop for everyone past $50 in a month (SPEC 16). A toll-free text costs about 1 cent
# plus carrier fees; counting 2 cents each keeps a margin: 50 / 0.02 = 2,500 texts.
TEXT_BUDGET_DOLLARS = 50
TEXT_COST_DOLLARS = 0.02
MAX_TEXTS_PER_MONTH = int(TEXT_BUDGET_DOLLARS / TEXT_COST_DOLLARS)


def month_start(now: datetime) -> datetime:
    """Midnight on the 1st of this month in New York, in UTC."""
    ny = to_ny(now).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return ny.astimezone(UTC)


def _trading_day(e: AlertEvent) -> date:
    """The New York date of a price move, from the quote time it was last updated with."""
    as_of = e.payload.get("as_of")
    at = datetime.fromisoformat(as_of) if isinstance(as_of, str) else e.occurred_at
    return to_ny(at).date()


def alerts_for(
    store: DeliveryStore, r: Recipient, events: list[AlertEvent], today: date
) -> list[Alert]:
    """The tier 1 events this user should hear about now."""
    out: list[Alert] = []
    for e in events:
        if e.symbol not in r.symbols:
            continue
        if e.kind != "price_move":
            out.append(Alert(e))
            continue
        day = _trading_day(e)
        if day != today:
            continue  # yesterday's move is old news
        last = store.alert_level(r.user_id, e.symbol, day, move_direction(e))
        level = price_alert_level(e, r.sensitivity, last)
        if level is not None:
            out.append(Alert(e, -level if move_direction(e) == "down" else level))
    return out


def _day_bounds(now: datetime, tz: str) -> tuple[datetime, datetime]:
    """Midnight to midnight in the user's time zone, in UTC. Caps count per local day."""
    start = local_time(now, tz).replace(hour=0, minute=0, second=0, microsecond=0)
    # Adding a day to a local time keeps the wall clock, so a daylight-saving day is 23 or
    # 25 hours long, as it should be.
    end = start + timedelta(days=1)
    return start.astimezone(UTC), end.astimezone(UTC)


def run_dispatch(
    store: DeliveryStore,
    senders: Senders,
    links: Links,
    now: datetime,
    commit: Callable[[], None] = lambda: None,
) -> dict[str, int]:
    """Send, hold or cap every tier 1 alert that is due. Returns counts by outcome."""
    events = store.recent_alert_events(now - WINDOW)
    today = to_ny(now).date()
    delivered = store.delivered_keys([e.id for e in events])
    stats: Counter[str] = Counter()
    for r in store.recipients():
        channels = channels_for(r)
        if not channels:
            continue
        alerts = alerts_for(store, r, events, today)
        local = local_time(now, r.timezone)
        quiet = in_quiet_hours(local.time(), r.quiet_start, r.quiet_end)
        start, end = _day_bounds(now, r.timezone)
        for channel in channels:
            new = [a for a in alerts if (r.user_id, a.event.id, channel, a.level) not in delivered]
            held = store.held(r.user_id, channel) if channel in HELD else []
            if not new and not held:
                continue
            sent_today = store.sent_count(r.user_id, channel, start, end)
            if channel == "sms" and store.texts_sent_since(month_start(now)) >= MAX_TEXTS_PER_MONTH:
                # Over budget: texts are capped (they wait for the digest) and the owner is
                # told through a failed-looking log line and the job's stats.
                if not stats["text_budget_reached"]:
                    log.error(
                        "Text budget of $%d this month reached; texts are paused",
                        TEXT_BUDGET_DOLLARS,
                    )
                stats["text_budget_reached"] = 1
                sent_today = CAPS["sms"]
            plan = plan_channel(channel, new, [h.alert for h in held], sent_today, quiet)
            for p in plan:
                _carry_out(store, senders, links, r, channel, p, held, now, stats, commit)
        # Remember the level reached, so the same multiple is not alerted again today.
        for a in alerts:
            if a.event.kind == "price_move":
                day, direction = _trading_day(a.event), move_direction(a.event)
                store.set_alert_level(r.user_id, a.event.symbol, day, direction, abs(a.level))
        commit()
    return dict(stats)


def _carry_out(
    store: DeliveryStore,
    senders: Senders,
    links: Links,
    r: Recipient,
    channel: Channel,
    p: Planned,
    held: list[HeldAlert],
    now: datetime,
    stats: Counter[str],
    commit: Callable[[], None],
) -> None:
    held_ids = {(h.alert.event.id, h.alert.level): h.row_id for h in held}
    old = [held_ids[k] for a in p.alerts if (k := (a.event.id, a.level)) in held_ids]
    new = [a for a in p.alerts if (a.event.id, a.level) not in held_ids]

    if p.status != "send":
        # Held or capped. Capped alerts are picked up by the next daily digest.
        status: Status = "held_quiet" if p.status == "held_quiet" else "capped"
        store.add([_row(r, channel, a, status) for a in new])
        if old:
            store.update(old, status)
        stats[status] += 1
        return

    message_id = new_message_id()
    ids = store.add([_row(r, channel, a, "queued", message_id, len(p.alerts)) for a in new])
    claimed = [a for a, i in zip(new, ids, strict=True) if i is not None]
    row_ids = old + [i for i in ids if i is not None]
    if not row_ids:
        return  # another run already took all of these
    held_alerts = [a for a in p.alerts if (a.event.id, a.level) in held_ids]
    message = alert_message(channel, tuple(held_alerts + claimed), r.user_id, links)
    try:
        result = senders.for_user(channel, r.user_id).send(
            r, replace(message, message_id=message_id)
        )
    except Exception as exc:  # a bug in a sender must not stop everyone else's alerts
        log.exception("%s to %s failed", channel, who(r.user_id))
        store.update(row_ids, "failed", message_id=message_id, error=type(exc).__name__)
        commit()
        stats["failed"] += 1
        return
    store.update(
        row_ids,
        "sent" if result.ok else "failed",
        message_id=message_id,
        provider_id=result.provider_id,
        sent_at=now if result.ok else None,
        error=result.error,
    )
    if result.tickets:
        store.save_tickets(row_ids[0], result.tickets)
    if result.invalid_tokens:
        store.invalidate_tokens(result.invalid_tokens, now)
    commit()  # the send happened; record it before anything else can fail
    stats["sent" if result.ok else "failed"] += 1


def _row(
    r: Recipient,
    channel: Channel,
    a: Alert,
    status: Status,
    message_id: str | None = None,
    size: int = 1,
) -> DeliveryRow:
    return DeliveryRow(
        user_id=r.user_id,
        channel=channel,
        status=status,
        event_id=a.event.id,
        alert_level=a.level,
        bundle="merged_alert" if size > 1 else None,
        message_id=message_id,
    )


def check_receipts(store: DeliveryStore, push: ExpoPush | None, now: datetime) -> dict[str, int]:
    """Ask Expo how earlier pushes went; mark tokens of uninstalled apps invalid."""
    if push is None:
        return {}
    tickets = store.unchecked_tickets(now - RECEIPT_DELAY)
    if not tickets:
        return {}
    receipts = push.receipts([t for t, _ in tickets])
    token_of = dict(tickets)
    gone = [token_of[t] for t, err in receipts.items() if err == "DeviceNotRegistered"]
    store.invalidate_tokens(gone, now)
    # Receipts Expo has not made yet stay unchecked and are asked for again next tick.
    store.mark_tickets_checked(list(receipts), now)
    errors = sum(1 for err in receipts.values() if err)
    return {"receipts": len(receipts), "receipt_errors": errors, "tokens_invalid": len(gone)}
