"""Dispatch, the digest and push tickets against a real database (local Supabase or CI's).

Each test runs inside a transaction that is rolled back. Skipped when no database runs.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb

from tidings import db
from tidings.delivery.bundles import run_digest
from tidings.delivery.dispatch import run_dispatch
from tidings.delivery.messages import Links
from tidings.delivery.senders import ConsoleSender, Senders
from tidings.delivery.store import PgDeliveryStore

pytestmark = pytest.mark.integration

USER = "00000000-0000-0000-0000-0000000000d1"
TOKEN = "ExponentPushToken[dispatch]"
NOON = datetime(2026, 12, 8, 17, 0, tzinfo=UTC)  # Tuesday 12:00 New York


@pytest.fixture
def conn() -> Iterator[psycopg.Connection[Any]]:
    try:
        connection = psycopg.connect(db.LOCAL_DATABASE_URL, connect_timeout=2)
    except psycopg.OperationalError:
        pytest.skip("local Supabase is not running (start it with make dev)")
    try:
        connection.execute(
            """
            insert into public.securities (symbol, name, short_name, kind)
            values ('AAPL', 'Apple Inc.', 'Apple', 'stock'), ('MSFT', 'Microsoft Corp',
              'Microsoft', 'stock')
            on conflict (symbol) do nothing
            """
        )
        connection.execute(
            "insert into auth.users (id, email) values (%s, 'dispatch@example.com')", (USER,)
        )
        connection.execute(
            "update public.profiles set instant_email_on = false where id = %s", (USER,)
        )
        connection.execute(
            """
            insert into public.watchlist_items (user_id, symbol)
            values (%s, 'AAPL'), (%s, 'MSFT')
            """,
            (USER, USER),
        )
        connection.execute(
            "insert into public.push_tokens (token, user_id, platform) values (%s, %s, 'ios')",
            (TOKEN, USER),
        )
        yield connection
    finally:
        connection.rollback()
        connection.close()


def add_event(
    conn: psycopg.Connection[Any], symbol: str, kind: str, tier: int, key: str,
    payload: dict[str, Any], at: datetime = NOON,
) -> str:  # fmt: skip
    row = conn.execute(
        """
        insert into public.events (symbol, kind, tier, occurred_at, title, summary, payload,
          dedupe_key, created_at, updated_at)
        values (%s, %s, %s, %s, 'Change involving the CFO', 'The CFO is leaving.', %s, %s,
          %s, %s)
        returning id::text
        """,
        (symbol, kind, tier, at, Jsonb(payload), key, at, at),
    ).fetchone()
    assert row is not None
    return str(row[0])


def test_dispatch_records_and_never_repeats(conn: psycopg.Connection[Any]) -> None:
    add_event(conn, "MSFT", "filing_8k", 1, "test:8k", {})
    move = add_event(conn, "AAPL", "price_move", 1, "test:pm",
                     {"change": "-0.062", "as_of": NOON.isoformat()})  # fmt: skip
    store = PgDeliveryStore(conn)
    console = ConsoleSender()
    stats = run_dispatch(store, Senders(console), Links(), NOON)
    assert stats == {"sent": 2}
    assert sorted(m.title for _, m in console.sent) == [
        "AAPL down 6.2%",
        "MSFT change involving the CFO",
    ]
    rows = conn.execute(
        """
        select channel, status, alert_level, provider_id like 'console-%%'
        from public.deliveries where user_id = %s order by alert_level
        """,
        (USER,),
    ).fetchall()
    assert rows == [("push", "sent", -2, True), ("push", "sent", 0, True)]
    level = conn.execute(
        "select last_level from public.user_alert_state where user_id = %s and direction = 'down'",
        (USER,),
    ).fetchone()
    assert level == (2,)
    # A second run, with the same events still recent, sends nothing.
    assert run_dispatch(store, Senders(console), Links(), NOON) == {}
    assert (
        store.sent_count(USER, "push", NOON - timedelta(hours=12), NOON + timedelta(hours=1)) == 2
    )
    assert move  # the event id came back as text


def test_quiet_hours_hold_then_release_merged(conn: psycopg.Connection[Any]) -> None:
    night = datetime(2026, 12, 9, 3, 0, tzinfo=UTC)  # 22:00 New York
    add_event(conn, "MSFT", "filing_8k", 1, "test:8k-night", {}, at=night)
    store = PgDeliveryStore(conn)
    console = ConsoleSender()
    assert run_dispatch(store, Senders(console), Links(), night) == {"held_quiet": 1}
    seven = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
    add_event(conn, "AAPL", "filing_8k", 1, "test:8k-morning", {}, at=seven)
    assert run_dispatch(store, Senders(console), Links(), seven) == {"sent": 1}
    assert [(m.title, m.body) for _, m in console.sent] == [("2 updates", "MSFT 8-K, AAPL 8-K")]
    ids = conn.execute(
        "select distinct message_id from public.deliveries where user_id = %s", (USER,)
    ).fetchall()
    assert len(ids) == 1


def test_digest_reads_events_and_closes(conn: psycopg.Connection[Any]) -> None:
    for day, close in ((date(2026, 12, 7), "368.70"), (date(2026, 12, 8), "345.87")):
        conn.execute(
            """
            insert into public.quotes_daily (symbol, date, close) values ('AAPL', %s, %s)
            on conflict (symbol, date) do update set close = excluded.close
            """,
            (day, Decimal(close)),
        )
    seven = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
    add_event(conn, "AAPL", "filing_8k", 2, "test:8k-digest", {}, at=seven - timedelta(hours=5))
    store = PgDeliveryStore(conn)
    console = ConsoleSender()
    assert run_digest(store, Senders(console), Links(), seven) == {"sent": 1}
    body = console.sent[0][1].body
    assert "Apple (AAPL)\nClosed at $345.87, \u22126.2%" in body
    assert run_digest(store, Senders(console), Links(), seven) == {"nothing_new": 1}


def test_push_tickets_round_trip(conn: psycopg.Connection[Any]) -> None:
    store = PgDeliveryStore(conn)
    ids = store.add([])
    assert ids == []
    row = conn.execute(
        """
        insert into public.deliveries (user_id, channel, status)
        values (%s, 'push', 'sent') returning id
        """,
        (USER,),
    ).fetchone()
    assert row is not None
    store.save_tickets(int(row[0]), [("ticket-1", TOKEN)])
    later = datetime.now(UTC) + timedelta(hours=1)
    assert store.unchecked_tickets(later) == [("ticket-1", TOKEN)]
    store.mark_tickets_checked(["ticket-1"], later)
    store.invalidate_tokens([TOKEN], later)
    assert store.unchecked_tickets(later) == []
    assert next(r for r in store.recipients() if r.user_id == USER).push_tokens == ()
