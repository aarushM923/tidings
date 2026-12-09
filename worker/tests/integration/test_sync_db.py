"""The sync job against the local Supabase database (start it with `make dev`).

Each test runs inside a transaction that is rolled back at the end, so the local database
is left as it was. Skipped when the local database is not running, as in CI's worker job.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import psycopg
import pytest

from tidings import db
from tidings.sync import SyncError, sync_steps

pytestmark = pytest.mark.integration

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
NOW = datetime(2026, 12, 13, 8, 0, tzinfo=UTC)
USER = "00000000-0000-0000-0000-0000000000a1"


class FixtureSources:
    """The saved SEC and Wikipedia files, optionally with some SEC rows removed."""

    def __init__(self, drop: frozenset[str] = frozenset()) -> None:
        data: dict[str, Any] = json.loads(
            (FIXTURES / "sec" / "company_tickers_exchange.json").read_text()
        )
        data["data"] = [row for row in data["data"] if row[2] not in drop]
        self._sec = data
        self._html = (FIXTURES / "wikipedia" / "sp500.html").read_text()

    def sec_tickers(self, now: datetime) -> dict[str, Any]:
        return self._sec

    def sp500_html(self, now: datetime) -> str:
        return self._html


@pytest.fixture
def conn() -> Iterator[psycopg.Connection[Any]]:
    try:
        connection = psycopg.connect(db.LOCAL_DATABASE_URL, connect_timeout=2)
    except psycopg.OperationalError:
        pytest.skip("local Supabase is not running (start it with make dev)")
    try:
        # Start from an empty universe inside this transaction, whatever the local data is.
        connection.execute("update public.securities set active = false")
        yield connection
    finally:
        connection.rollback()
        connection.close()


def _row(conn: psycopg.Connection[Any], symbol: str) -> tuple[Any, ...]:
    row = conn.execute(
        "select name, kind, in_sp500, active, sector from public.securities where symbol = %s",
        (symbol,),
    ).fetchone()
    assert row is not None, symbol
    return tuple(row)


def test_first_run_writes_the_universe(conn: psycopg.Connection[Any]) -> None:
    stats = sync_steps(conn, FixtureSources(), NOW)
    assert stats["securities"] == 551  # see test_universe.test_universe_size
    assert stats["sp500_members"] == 503
    active = conn.execute("select count(*) from public.securities where active").fetchone()
    assert active == (551,)
    assert _row(conn, "AAPL") == ("Apple Inc.", "stock", True, True, "Information Technology")
    assert _row(conn, "INFY") == ("Infosys", "adr", False, True, None)
    assert _row(conn, "QQQ") == ("Invesco QQQ Trust", "etf", False, True, None)


def test_second_run_changes_nothing(conn: psycopg.Connection[Any]) -> None:
    sync_steps(conn, FixtureSources(), NOW)
    again = sync_steps(conn, FixtureSources(), NOW)
    assert (again["inserted"], again["updated"], again["deactivated"]) == (0, 0, 0)


def test_symbol_that_leaves_the_list_is_deactivated_not_deleted(
    conn: psycopg.Connection[Any],
) -> None:
    sync_steps(conn, FixtureSources(), NOW)
    stats = sync_steps(conn, FixtureSources(drop=frozenset({"MMYT"})), NOW)
    assert stats["deactivated"] == 1
    assert _row(conn, "MMYT")[3] is False  # still there, so old watchlists keep working
    # Back in the list next week: active again.
    stats = sync_steps(conn, FixtureSources(), NOW)
    assert stats["updated"] == 1
    assert _row(conn, "MMYT")[3] is True


def test_much_shorter_list_is_refused(conn: psycopg.Connection[Any]) -> None:
    sync_steps(conn, FixtureSources(), NOW)
    # Pretend 1,000 securities are active, then offer a list of 551: under 80%, refused.
    conn.execute(
        "insert into public.securities (symbol, name, short_name) "
        "select 'ZZ' || i, 'Test ' || i, 'Test' from generate_series(1, 1000) as i"
    )
    with pytest.raises(SyncError, match="551 securities but 1551 are active"):
        sync_steps(conn, FixtureSources(), NOW)


def test_retention_deletes_rows_older_than_180_days(conn: psycopg.Connection[Any]) -> None:
    sync_steps(conn, FixtureSources(), NOW)
    conn.execute("insert into auth.users (id, email) values (%s, 'retention@example.com')", (USER,))
    # 181 and 179 days before NOW: only the first is past the cutoff.
    for days in (181, 179):
        conn.execute(
            "insert into public.deliveries (user_id, channel, status, queued_at) "
            "values (%s, 'email', 'sent', %s - make_interval(days => %s))",
            (USER, NOW, days),
        )
        conn.execute(
            "insert into public.app_events (user_id, name, at) "
            "values (%s, 'app_open', %s - make_interval(days => %s))",
            (USER, NOW, days),
        )
    stats = db.delete_old_rows(conn, NOW)
    assert stats["deliveries_deleted"] == 1 and stats["app_events_deleted"] == 1
    left = conn.execute(
        "select (select count(*) from public.deliveries where user_id = %s),"
        " (select count(*) from public.app_events where user_id = %s)",
        (USER, USER),
    ).fetchone()
    assert left == (1, 1)
