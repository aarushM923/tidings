"""The metrics loader against a real database (local Supabase or CI's).

Runs inside a transaction that is rolled back. Skipped when no database runs.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb

from tidings import db
from tidings.metrics import Rate, compute, load

pytestmark = pytest.mark.integration

A = "00000000-0000-0000-0000-0000000000e1"
B = "00000000-0000-0000-0000-0000000000e2"
NOW = datetime(2027, 1, 18, 13, tzinfo=UTC)
JAN_10 = datetime(2027, 1, 10, 15, tzinfo=UTC)


@pytest.fixture
def conn() -> Iterator[psycopg.Connection[Any]]:
    try:
        connection = psycopg.connect(db.LOCAL_DATABASE_URL, connect_timeout=2)
    except psycopg.OperationalError:
        pytest.skip("local Supabase is not running (start it with make dev)")
    try:
        # Other tests' rows would change the counts; this transaction sees only its own.
        for table in ("consents", "app_events", "deliveries", "push_tokens", "watchlist_items"):
            connection.execute(f"delete from public.{table}")
        connection.execute("delete from auth.users")
        connection.execute(
            "insert into auth.users (id, email) values (%s, 'a@example.com'), (%s, 'b@x.com')",
            (A, B),
        )
        yield connection
    finally:
        connection.rollback()
        connection.close()


def test_load_reads_every_source(conn: psycopg.Connection[Any]) -> None:
    conn.execute(
        "insert into public.app_events (user_id, name, at) values (%s, 'app_open', %s)", (A, JAN_10)
    )
    conn.execute(
        """
        insert into public.app_events (user_id, name, props, at)
        values (%s, 'notification_open', %s, %s)
        """,
        (
            A,
            Jsonb({"url": "tidings://event/x", "message": "11111111-1111-1111-1111-111111111111"}),
            JAN_10,
        ),
    )
    # Push: one opened message with two rows, one message never opened.
    for message in ("11111111-1111-1111-1111-111111111111",) * 2 + (
        "22222222-2222-2222-2222-222222222222",
    ):
        conn.execute(
            """
            insert into public.deliveries (user_id, channel, status, sent_at, message_id)
            values (%s, 'push', 'sent', %s, %s)
            """,
            (A, JAN_10, message),
        )
    # Email: B clicked one (which also makes B active), A got one and unsubscribed.
    conn.execute(
        """
        insert into public.deliveries (user_id, channel, status, sent_at, opened_at, clicked_at)
        values (%s, 'email', 'sent', %s, %s, %s), (%s, 'email', 'sent', %s, null, null)
        """,
        (B, JAN_10, JAN_10, NOW, A, JAN_10),
    )
    conn.execute(
        """
        insert into public.consents (user_id, kind, granted, text_version, text_shown, source, at)
        values (%s, 'email', false, 'unsubscribe-digest', 'Unsubscribe', 'unsubscribe_link', %s)
        """,
        (A, JAN_10),
    )

    m = compute(load(conn), NOW)
    assert m.signups == 2
    # A last opened the app on Jan 10, 8 days back; B clicked an email just now.
    assert m.weekly_active == 1
    assert m.push_open == Rate(1, 2)
    assert m.email_open == Rate(1, 2)
    assert m.email_click == Rate(1, 2)
    assert m.unsubscribe == Rate(1, 2)
