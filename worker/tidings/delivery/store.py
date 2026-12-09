"""Reads and writes for delivery: recipients, tier 1 events, alert levels and `deliveries`.

`PgDeliveryStore` is the real one (plain SQL); `MemoryDeliveryStore` keeps everything in
dicts for tests. Both follow `DeliveryStore`, so dispatch runs the same code on either.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Protocol

import psycopg
from psycopg.types.json import Jsonb

from tidings.delivery.model import Alert, AlertEvent, Channel, EarningsDate, Recipient, Status


@dataclass(frozen=True)
class HeldAlert:
    """An alert held in quiet hours: its `deliveries` row id and the alert."""

    row_id: int
    alert: Alert


@dataclass(frozen=True)
class DeliveryRow:
    """A row to write: one alert (or one bundle) on one channel."""

    user_id: str
    channel: Channel
    status: Status
    event_id: str | None = None
    alert_level: int = 0
    bundle: str | None = None  # digest, weekly, merged_alert, ideas
    bundle_key: str | None = None  # "digest:2026-12-09"
    message_id: str | None = None
    provider_id: str | None = None
    sent_at: datetime | None = None
    error: str | None = None


class DeliveryStore(Protocol):
    def recipients(self) -> list[Recipient]: ...

    def recent_alert_events(self, since: datetime) -> list[AlertEvent]:
        """Tier 1 events created or updated since `since`."""
        ...

    def delivered_keys(self, event_ids: Sequence[str]) -> set[tuple[str, str, str, int]]:
        """(user_id, event_id, channel, alert_level) of every row for these events."""
        ...

    def alert_level(self, user_id: str, symbol: str, day: date, direction: str) -> int: ...

    def set_alert_level(
        self, user_id: str, symbol: str, day: date, direction: str, level: int
    ) -> None: ...

    def held(self, user_id: str, channel: Channel) -> list[HeldAlert]: ...

    def sent_count(self, user_id: str, channel: Channel, start: datetime, end: datetime) -> int:
        """Messages sent on this channel between `start` and `end` (a merged one counts once)."""
        ...

    def add(self, rows: Sequence[DeliveryRow]) -> list[int | None]:
        """Insert rows; a row that would repeat (same event, channel and level, or the same
        bundle key) is skipped. Returns each row's new id, or None where it was skipped, so
        a run only sends what it actually claimed."""
        ...

    def update(
        self,
        row_ids: Sequence[int],
        status: Status,
        *,
        message_id: str | None = None,
        provider_id: str | None = None,
        sent_at: datetime | None = None,
        error: str | None = None,
    ) -> None: ...

    def bundle_sent(self, user_id: str, bundle_key: str, channel: Channel) -> bool: ...

    def texts_sent_since(self, start: datetime) -> int:
        """Text messages sent to anyone since `start` (for the monthly budget)."""
        ...

    def last_bundle_at(self, user_id: str, bundle: str) -> datetime | None: ...

    def invalidate_tokens(self, tokens: Sequence[str], at: datetime) -> None: ...

    def save_tickets(self, delivery_id: int, tickets: Sequence[tuple[str, str]]) -> None:
        """Store Expo's (ticket id, token) pairs for one push."""
        ...

    def unchecked_tickets(self, before: datetime) -> list[tuple[str, str]]:
        """(ticket id, token) of tickets made before `before` whose receipts are unchecked."""
        ...

    def mark_tickets_checked(self, ticket_ids: Sequence[str], at: datetime) -> None: ...


def new_message_id() -> str:
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------------------
# Postgres
# ---------------------------------------------------------------------------------------
_EVENT_COLUMNS = """
  e.id::text, e.symbol, e.kind, e.tier, e.title, e.summary, e.occurred_at, e.payload,
  coalesce(s.kind, 'stock'), coalesce(s.name, ''), e.created_at
"""


def _event(row: Sequence[Any]) -> AlertEvent:
    return AlertEvent(
        id=row[0], symbol=row[1], kind=row[2], tier=row[3], title=row[4], summary=row[5],
        occurred_at=row[6], payload=row[7] or {}, security_kind=row[8], name=row[9],
        created_at=row[10],
    )  # fmt: skip


class PgDeliveryStore:
    def __init__(self, conn: psycopg.Connection[Any]) -> None:
        self.conn = conn

    def recipients(self) -> list[Recipient]:
        rows = self.conn.execute(
            """
            select p.id::text, p.email, p.timezone, p.quiet_start, p.quiet_end, p.sensitivity,
              p.email_on, p.instant_email_on, p.push_on,
              -- Texts only go to a number confirmed with a code (phone-verify).
              p.sms_on and p.phone_verified_at is not null, p.digest_on, p.weekly_on,
              p.phone,
              array(select t.token from public.push_tokens t
                    where t.user_id = p.id and t.invalid_at is null order by t.created_at),
              array(select w.symbol from public.watchlist_items w where w.user_id = p.id),
              p.briefing_on
            from public.profiles p order by p.created_at
            """
        ).fetchall()
        return [
            Recipient(
                user_id=r[0],
                email=r[1],
                timezone=r[2],
                quiet_start=r[3],
                quiet_end=r[4],
                sensitivity=r[5],
                email_on=r[6],
                instant_email_on=r[7],
                push_on=r[8],
                sms_on=r[9],
                digest_on=r[10],
                weekly_on=r[11],
                phone=r[12],
                push_tokens=tuple(r[13]),
                symbols=frozenset(r[14]),
                briefing_on=r[15],
            )
            for r in rows
        ]

    def recent_alert_events(self, since: datetime) -> list[AlertEvent]:
        rows = self.conn.execute(
            f"""
            select {_EVENT_COLUMNS}
            from public.events e left join public.securities s on s.symbol = e.symbol
            where e.tier = 1 and e.updated_at >= %s order by e.occurred_at
            """,  # noqa: S608 (a fixed column list, no user input)
            (since,),
        ).fetchall()
        return [_event(r) for r in rows]

    def delivered_keys(self, event_ids: Sequence[str]) -> set[tuple[str, str, str, int]]:
        if not event_ids:
            return set()
        rows = self.conn.execute(
            """
            select user_id::text, event_id::text, channel, alert_level from public.deliveries
            where event_id = any(%s::uuid[])
            """,
            (list(event_ids),),
        ).fetchall()
        return {(r[0], r[1], r[2], r[3]) for r in rows}

    def alert_level(self, user_id: str, symbol: str, day: date, direction: str) -> int:
        row = self.conn.execute(
            """
            select last_level from public.user_alert_state
            where user_id = %s and symbol = %s and date = %s and direction = %s
            """,
            (user_id, symbol, day, direction),
        ).fetchone()
        return int(row[0]) if row else 0

    def set_alert_level(
        self, user_id: str, symbol: str, day: date, direction: str, level: int
    ) -> None:
        self.conn.execute(
            """
            insert into public.user_alert_state (user_id, symbol, date, direction, last_level)
            values (%s, %s, %s, %s, %s)
            on conflict (user_id, symbol, date, direction) do update
              set last_level = greatest(public.user_alert_state.last_level, excluded.last_level)
            """,
            (user_id, symbol, day, direction, level),
        )

    def held(self, user_id: str, channel: Channel) -> list[HeldAlert]:
        rows = self.conn.execute(
            f"""
            select d.id, d.alert_level, {_EVENT_COLUMNS}
            from public.deliveries d
            join public.events e on e.id = d.event_id
            left join public.securities s on s.symbol = e.symbol
            where d.user_id = %s and d.channel = %s and d.status = 'held_quiet'
            order by d.queued_at, d.id
            """,  # noqa: S608 (a fixed column list, no user input)
            (user_id, channel),
        ).fetchall()
        return [HeldAlert(r[0], Alert(_event(r[2:]), r[1])) for r in rows]

    def sent_count(self, user_id: str, channel: Channel, start: datetime, end: datetime) -> int:
        row = self.conn.execute(
            """
            select count(distinct coalesce(message_id::text, id::text)) from public.deliveries
            where user_id = %s and channel = %s and status = 'sent'
              and sent_at >= %s and sent_at < %s
              -- The 9:00 briefing notification does not use up an alert.
              and bundle is distinct from 'briefing'
            """,
            (user_id, channel, start, end),
        ).fetchone()
        return int(row[0]) if row else 0

    def add(self, rows: Sequence[DeliveryRow]) -> list[int | None]:
        ids: list[int | None] = []
        for r in rows:
            # Two partial unique indexes guard against repeats; "do nothing" skips either.
            cur = self.conn.execute(
                """
                insert into public.deliveries
                  (user_id, event_id, alert_level, bundle, bundle_key, channel, status,
                   message_id, provider_id, sent_at, error)
                values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                on conflict do nothing
                returning id
                """,
                (
                    r.user_id,
                    r.event_id,
                    r.alert_level,
                    r.bundle,
                    r.bundle_key,
                    r.channel,
                    r.status,
                    r.message_id,
                    r.provider_id,
                    r.sent_at,
                    r.error,
                ),
            )
            row = cur.fetchone()
            ids.append(int(row[0]) if row else None)
        return ids

    def update(
        self,
        row_ids: Sequence[int],
        status: Status,
        *,
        message_id: str | None = None,
        provider_id: str | None = None,
        sent_at: datetime | None = None,
        error: str | None = None,
    ) -> None:
        if not row_ids:
            return
        self.conn.execute(
            """
            update public.deliveries set status = %s, message_id = coalesce(%s, message_id),
              provider_id = coalesce(%s, provider_id), sent_at = coalesce(%s, sent_at),
              error = %s
            where id = any(%s)
            """,
            (status, message_id, provider_id, sent_at, error, list(row_ids)),
        )

    def texts_sent_since(self, start: datetime) -> int:
        row = self.conn.execute(
            """
            select count(distinct coalesce(message_id::text, id::text)) from public.deliveries
            where channel = 'sms' and status = 'sent' and sent_at >= %s
            """,
            (start,),
        ).fetchone()
        return int(row[0]) if row else 0

    def bundle_sent(self, user_id: str, bundle_key: str, channel: Channel) -> bool:
        row = self.conn.execute(
            """
            select 1 from public.deliveries
            where user_id = %s and bundle_key = %s and channel = %s
            """,
            (user_id, bundle_key, channel),
        ).fetchone()
        return row is not None

    def last_bundle_at(self, user_id: str, bundle: str) -> datetime | None:
        row = self.conn.execute(
            """
            select max(sent_at) from public.deliveries
            where user_id = %s and bundle = %s and status = 'sent'
            """,
            (user_id, bundle),
        ).fetchone()
        return row[0] if row else None

    def invalidate_tokens(self, tokens: Sequence[str], at: datetime) -> None:
        if tokens:
            self.conn.execute(
                "update public.push_tokens set invalid_at = %s where token = any(%s)",
                (at, list(tokens)),
            )

    def save_tickets(self, delivery_id: int, tickets: Sequence[tuple[str, str]]) -> None:
        with self.conn.cursor() as cur:
            cur.executemany(
                """
                insert into public.push_tickets (ticket_id, token, delivery_id)
                values (%s, %s, %s) on conflict do nothing
                """,
                [(t, token, delivery_id) for t, token in tickets],
            )

    def unchecked_tickets(self, before: datetime) -> list[tuple[str, str]]:
        rows = self.conn.execute(
            """
            select ticket_id, token from public.push_tickets
            where checked_at is null and created_at < %s order by created_at limit 1000
            """,
            (before,),
        ).fetchall()
        return [(str(r[0]), str(r[1])) for r in rows]

    def mark_tickets_checked(self, ticket_ids: Sequence[str], at: datetime) -> None:
        if ticket_ids:
            self.conn.execute(
                "update public.push_tickets set checked_at = %s where ticket_id = any(%s)",
                (at, list(ticket_ids)),
            )

    # --- for the digest and the weekly summary ---------------------------------------
    def events_between(
        self, symbols: Sequence[str], start: datetime, end: datetime
    ) -> list[AlertEvent]:
        rows = self.conn.execute(
            f"""
            select {_EVENT_COLUMNS}
            from public.events e left join public.securities s on s.symbol = e.symbol
            where e.symbol = any(%s) and e.created_at >= %s and e.created_at < %s
            order by e.created_at
            """,  # noqa: S608 (a fixed column list, no user input)
            (list(symbols), start, end),
        ).fetchall()
        return [_event(r) for r in rows]

    def closes(self, symbols: Sequence[str], since: date) -> dict[str, list[tuple[date, Decimal]]]:
        rows = self.conn.execute(
            """
            select symbol, date, close from public.quotes_daily
            where symbol = any(%s) and date >= %s order by symbol, date
            """,
            (list(symbols), since),
        ).fetchall()
        out: dict[str, list[tuple[date, Decimal]]] = {}
        for symbol, day, close in rows:
            out.setdefault(symbol, []).append((day, close))
        return out

    def names(self, symbols: Sequence[str]) -> dict[str, str]:
        rows = self.conn.execute(
            """
            select symbol, coalesce(nullif(short_name, ''), name) from public.securities
            where symbol = any(%s)
            """,
            (list(symbols),),
        ).fetchall()
        return {str(r[0]): str(r[1]) for r in rows}

    def earnings_between(
        self, symbols: Sequence[str], start: date, end: date
    ) -> list[EarningsDate]:
        rows = self.conn.execute(
            """
            select symbol, report_date, hour from public.earnings_calendar
            where symbol = any(%s) and report_date between %s and %s
            order by report_date, symbol
            """,
            (list(symbols), start, end),
        ).fetchall()
        return [EarningsDate(str(r[0]), r[1], r[2]) for r in rows]

    def save_briefing(
        self, user_id: str, day: date, headline: str, content: dict[str, Any], now: datetime
    ) -> None:
        self.conn.execute(
            """
            insert into public.briefings (user_id, briefing_date, created_at, headline, content)
            values (%s, %s, %s, %s, %s)
            on conflict (user_id, briefing_date) do update set created_at = excluded.created_at,
              headline = excluded.headline, content = excluded.content
            """,
            (user_id, day, now, headline, Jsonb(content)),
        )


# ---------------------------------------------------------------------------------------
# In memory, for tests
# ---------------------------------------------------------------------------------------
@dataclass
class MemoryDeliveryStore:
    people: list[Recipient] = field(default_factory=list)
    events: list[AlertEvent] = field(default_factory=list)
    levels: dict[tuple[str, str, date, str], int] = field(default_factory=dict)
    rows: list[dict[str, Any]] = field(default_factory=list)
    invalid: dict[str, datetime] = field(default_factory=dict)
    tickets: dict[str, tuple[str, int, datetime | None]] = field(default_factory=dict)
    daily: dict[str, list[tuple[date, Decimal]]] = field(default_factory=dict)
    company_names: dict[str, str] = field(default_factory=dict)
    earnings: list[EarningsDate] = field(default_factory=list)
    briefings: dict[tuple[str, date], tuple[str, dict[str, Any]]] = field(default_factory=dict)

    def recipients(self) -> list[Recipient]:
        return [
            Recipient(
                **{
                    **r.__dict__,
                    "push_tokens": tuple(t for t in r.push_tokens if t not in self.invalid),
                }
            )
            for r in self.people
        ]

    def recent_alert_events(self, since: datetime) -> list[AlertEvent]:
        return [e for e in self.events if e.tier == 1]

    def delivered_keys(self, event_ids: Sequence[str]) -> set[tuple[str, str, str, int]]:
        return {
            (r["user_id"], r["event_id"], r["channel"], r["alert_level"])
            for r in self.rows
            if r["event_id"] in event_ids
        }

    def alert_level(self, user_id: str, symbol: str, day: date, direction: str) -> int:
        return self.levels.get((user_id, symbol, day, direction), 0)

    def set_alert_level(
        self, user_id: str, symbol: str, day: date, direction: str, level: int
    ) -> None:
        key = (user_id, symbol, day, direction)
        self.levels[key] = max(self.levels.get(key, 0), level)

    def held(self, user_id: str, channel: Channel) -> list[HeldAlert]:
        by_id = {e.id: e for e in self.events}
        return [
            HeldAlert(r["id"], Alert(by_id[r["event_id"]], r["alert_level"]))
            for r in self.rows
            if r["user_id"] == user_id and r["channel"] == channel and r["status"] == "held_quiet"
        ]

    def sent_count(self, user_id: str, channel: Channel, start: datetime, end: datetime) -> int:
        return len(
            {
                r["message_id"] or r["id"]
                for r in self.rows
                if r["user_id"] == user_id
                and r["channel"] == channel
                and r["status"] == "sent"
                and r["sent_at"] is not None
                and start <= r["sent_at"] < end
                and r.get("bundle") != "briefing"
            }
        )

    def add(self, rows: Sequence[DeliveryRow]) -> list[int | None]:
        ids: list[int | None] = []
        for d in rows:
            repeat = any(
                r["user_id"] == d.user_id
                and r["channel"] == d.channel
                and (
                    (
                        d.event_id is not None
                        and r["event_id"] == d.event_id
                        and r["alert_level"] == d.alert_level
                    )
                    or (d.bundle_key is not None and r["bundle_key"] == d.bundle_key)
                )
                for r in self.rows
            )
            if repeat:
                ids.append(None)
                continue
            self.rows.append({"id": len(self.rows) + 1, **d.__dict__, "opened_at": None})
            ids.append(len(self.rows))
        return ids

    def update(
        self,
        row_ids: Sequence[int],
        status: Status,
        *,
        message_id: str | None = None,
        provider_id: str | None = None,
        sent_at: datetime | None = None,
        error: str | None = None,
    ) -> None:
        for r in self.rows:
            if r["id"] in row_ids:
                r["status"] = status
                r["message_id"] = message_id or r["message_id"]
                r["provider_id"] = provider_id or r["provider_id"]
                r["sent_at"] = sent_at or r["sent_at"]
                r["error"] = error

    def texts_sent_since(self, start: datetime) -> int:
        return len(
            {
                r["message_id"] or r["id"]
                for r in self.rows
                if r["channel"] == "sms"
                and r["status"] == "sent"
                and r["sent_at"] is not None
                and r["sent_at"] >= start
            }
        )

    def bundle_sent(self, user_id: str, bundle_key: str, channel: Channel) -> bool:
        return any(
            r["user_id"] == user_id and r["bundle_key"] == bundle_key and r["channel"] == channel
            for r in self.rows
        )

    def last_bundle_at(self, user_id: str, bundle: str) -> datetime | None:
        times = [
            r["sent_at"]
            for r in self.rows
            if r["user_id"] == user_id and r["bundle"] == bundle and r["status"] == "sent"
        ]
        return max(times) if times else None

    def invalidate_tokens(self, tokens: Sequence[str], at: datetime) -> None:
        for t in tokens:
            self.invalid[t] = at

    def save_tickets(self, delivery_id: int, tickets: Sequence[tuple[str, str]]) -> None:
        for ticket, token in tickets:
            self.tickets[ticket] = (token, delivery_id, None)

    def unchecked_tickets(self, before: datetime) -> list[tuple[str, str]]:
        return [(t, v[0]) for t, v in self.tickets.items() if v[2] is None]

    def mark_tickets_checked(self, ticket_ids: Sequence[str], at: datetime) -> None:
        for t in ticket_ids:
            token, delivery_id, _ = self.tickets[t]
            self.tickets[t] = (token, delivery_id, at)

    def events_between(
        self, symbols: Sequence[str], start: datetime, end: datetime
    ) -> list[AlertEvent]:
        found = [e for e in self.events if e.symbol in symbols and start <= e.stored_at < end]
        return sorted(found, key=lambda e: e.stored_at)

    def closes(self, symbols: Sequence[str], since: date) -> dict[str, list[tuple[date, Decimal]]]:
        return {
            s: [(d, c) for d, c in rows if d >= since]
            for s, rows in self.daily.items()
            if s in symbols
        }

    def names(self, symbols: Sequence[str]) -> dict[str, str]:
        return {s: n for s, n in self.company_names.items() if s in symbols}

    def earnings_between(
        self, symbols: Sequence[str], start: date, end: date
    ) -> list[EarningsDate]:
        found = [e for e in self.earnings if e.symbol in symbols and start <= e.report_date <= end]
        return sorted(found, key=lambda e: (e.report_date, e.symbol))

    def save_briefing(
        self, user_id: str, day: date, headline: str, content: dict[str, Any], now: datetime
    ) -> None:
        self.briefings[(user_id, day)] = (headline, content)
