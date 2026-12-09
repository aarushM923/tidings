"""The morning briefing's database reads and writes against a real database. Rolled back at
the end. Skipped when no database runs."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import Any

import psycopg
import pytest

from tidings import db
from tidings.delivery.model import EarningsDate
from tidings.delivery.store import DeliveryRow, PgDeliveryStore, new_message_id

pytestmark = pytest.mark.integration
USER = "00000000-0000-0000-0000-00000000b0b0"
NINE = datetime(2026, 12, 9, 14, 0, tzinfo=UTC)


@pytest.fixture
def conn() -> Iterator[psycopg.Connection[Any]]:
    try:
        connection = psycopg.connect(db.LOCAL_DATABASE_URL, connect_timeout=2)
    except psycopg.OperationalError:
        pytest.skip("local Supabase is not running (start it with make dev)")
    try:
        yield connection
    finally:
        connection.rollback()
        connection.close()


def seed(conn: psycopg.Connection[Any]) -> None:
    run = conn.execute
    run("insert into public.securities (symbol, name, short_name) values ('ZBRF', 'Brief Co', "
        "'Brief') on conflict (symbol) do nothing")  # fmt: skip
    run("insert into auth.users (id, email) values (%s, 'b@example.test') on conflict do nothing",
        (USER,))  # fmt: skip
    run("update public.profiles set briefing_on = false where id = %s", (USER,))
    run("insert into public.watchlist_items (user_id, symbol) values (%s, 'ZBRF')", (USER,))
    run(
        """
        insert into public.earnings_calendar (symbol, year, quarter, report_date, hour)
        values ('ZBRF', 2026, 4, '2026-12-10', 'amc'), ('ZBRF', 2027, 1, '2027-03-10', 'bmo')
        """
    )


def push(bundle: str) -> DeliveryRow:
    return DeliveryRow(
        USER, "push", "queued", bundle=bundle, bundle_key=f"{bundle}:2026-12-09",
        message_id=new_message_id(),
    )  # fmt: skip


def test_store_reads_and_writes(conn: psycopg.Connection[Any]) -> None:
    seed(conn)
    store = PgDeliveryStore(conn)

    me = next(r for r in store.recipients() if r.user_id == USER)
    assert me.briefing_on is False and me.symbols == frozenset({"ZBRF"})

    found = store.earnings_between(["ZBRF"], date(2026, 12, 9), date(2026, 12, 16))
    assert found == [EarningsDate("ZBRF", date(2026, 12, 10), "amc")]

    content = {"overnight": [], "stocks": [{"symbol": "ZBRF", "change": "-0.0100"}]}
    store.save_briefing(USER, date(2026, 12, 9), "No new updates since the close.", content, NINE)
    store.save_briefing(USER, date(2026, 12, 9), "1 update since the close.", content, NINE)
    rows = conn.execute(
        "select headline, content from public.briefings where user_id = %s", (USER,)
    ).fetchall()
    assert rows == [("1 update since the close.", content)]  # replaced, not repeated

    # A sent briefing notification does not count toward the alert cap; an alert does.
    ids = store.add([push("briefing")])
    store.update([i for i in ids if i is not None], "sent", sent_at=NINE)
    window = (NINE - timedelta(hours=1), NINE + timedelta(hours=1))
    assert store.sent_count(USER, "push", *window) == 0
    ids = store.add([push("weekly")])
    store.update([i for i in ids if i is not None], "sent", sent_at=NINE)
    assert store.sent_count(USER, "push", *window) == 1
