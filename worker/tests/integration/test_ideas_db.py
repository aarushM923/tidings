"""Publishing and the scoreboard against a real database (local Supabase or CI's).

Runs inside a transaction that is rolled back. Skipped when no database runs.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from typing import Any

import psycopg
import pytest

from tidings import db
from tidings.ideas.live import run_scoreboard
from tidings.ideas.publish import PickRow
from tidings.ideas.store import PgIdeasStore

pytestmark = pytest.mark.integration

DEC = date(2026, 12, 1)
JAN = date(2027, 1, 1)


@pytest.fixture
def conn() -> Iterator[psycopg.Connection[Any]]:
    try:
        connection = psycopg.connect(db.LOCAL_DATABASE_URL, connect_timeout=2)
    except psycopg.OperationalError:
        pytest.skip("local Supabase is not running (start it with make dev)")
    try:
        connection.execute("delete from public.scoreboard_daily")
        connection.execute("delete from public.picks")
        connection.execute(
            """
            insert into public.securities (symbol, name, short_name) values
              ('ZZA', 'Alpha Inc.', 'Alpha'), ('ZZB', 'Beta Inc.', 'Beta'),
              ('ZZC', 'Gamma Inc.', 'Gamma'), ('SPY', 'SPDR S&P 500', 'SPY')
            on conflict (symbol) do nothing
            """
        )
        yield connection
    finally:
        connection.rollback()
        connection.close()


def row(month: date, day: date, symbol: str, rank: int) -> PickRow:
    return PickRow(month, day, symbol, rank, 1.0, 1.0, {"rank": rank}, "text")


def test_a_real_publication_replaces_the_dry_run_and_is_written_once(
    conn: psycopg.Connection[Any],
) -> None:
    store = PgIdeasStore(conn)
    assert store.save_picks([row(DEC, date(2026, 12, 7), "ZZA", 1)], dry_run=True) == 1
    assert store.save_picks([row(DEC, date(2026, 12, 7), "ZZB", 1)], dry_run=True) == 1
    assert store.picks() == []  # dry runs never reach the scoreboard
    assert store.save_picks([row(DEC, date(2026, 12, 7), "ZZA", 1)], dry_run=False) == 1
    assert store.save_picks([row(DEC, date(2026, 12, 7), "ZZC", 1)], dry_run=False) == 0
    left = conn.execute("select symbol, dry_run from public.picks").fetchall()
    assert left == [("ZZA", False)]


def test_scoreboard_sets_entries_retires_and_builds_the_index(
    conn: psycopg.Connection[Any],
) -> None:
    store = PgIdeasStore(conn)
    store.save_picks(
        [row(DEC, date(2026, 12, 7), "ZZA", 1), row(DEC, date(2026, 12, 7), "ZZB", 2)], False
    )
    store.save_picks(
        [row(JAN, date(2027, 1, 4), "ZZA", 1), row(JAN, date(2027, 1, 4), "ZZC", 2)], False
    )
    closes = {
        "2026-12-07": {"ZZA": 100, "ZZB": 50, "ZZC": 10, "SPY": 500},
        "2026-12-08": {"ZZA": 110, "ZZB": 50, "ZZC": 10, "SPY": 505},
        "2027-01-04": {"ZZA": 120, "ZZB": 40, "ZZC": 10, "SPY": 510},
        "2027-01-05": {"ZZA": 120, "ZZB": 40, "ZZC": 11, "SPY": 520},
    }
    for day, prices in closes.items():
        for symbol, price in prices.items():
            conn.execute(
                """
                insert into public.quotes_daily (symbol, date, close) values (%s, %s, %s)
                on conflict (symbol, date) do update set close = excluded.close
                """,
                (symbol, day, price),
            )
    assert run_scoreboard(store) == {"days": 4}
    picks = conn.execute(
        """
        select month, symbol, entry_price, exit_price, retired_on from public.picks
        order by month, rank
        """
    ).fetchall()
    assert [(p[1], float(p[2])) for p in picks] == [
        ("ZZA", 100),
        ("ZZB", 50),
        ("ZZA", 120),
        ("ZZC", 10),
    ]
    # December's picks end at the Jan 4 close; January's are still held.
    assert [(p[1], p[3] and float(p[3]), p[4]) for p in picks[:2]] == [
        ("ZZA", 120, date(2027, 1, 4)),
        ("ZZB", 40, date(2027, 1, 4)),
    ]
    assert picks[2][4] is None
    index = conn.execute(
        "select date, portfolio_index, spy_index from public.scoreboard_daily order by date"
    ).fetchall()
    # Same hand-worked numbers as the unit test: 100, 105, 100, 105 and 100, 101, 102, 104.
    assert [(float(i[1]), float(i[2])) for i in index] == [
        (100, 100), (105, 101), (100, 102), (105, 104),
    ]  # fmt: skip
