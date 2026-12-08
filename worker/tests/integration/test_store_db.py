"""The Postgres store and the tick job against a real database.

Runs against the local Supabase database (`make dev`) or the one CI starts. Each test runs
inside a transaction that is rolled back. Skipped when no database is running.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest

from tidings import db
from tidings.events.model import EventDraft, Source
from tidings.market.base import EarningsRow, NewsItem
from tidings.sec.submissions import FilingRef
from tidings.store import PgStore
from tidings.tick import run_tick

from ..unit.test_tick import NOW, setup

pytestmark = pytest.mark.integration

USER = "00000000-0000-0000-0000-0000000000b1"
SECURITIES = [
    ("MSFT", "Microsoft Corp", "Microsoft", "0000789019", "stock"),
    ("NVDA", "NVIDIA Corp", "Nvidia", "0001045810", "stock"),
    ("SPY", "SPDR S&P 500 ETF Trust", "SPDR S&P 500 ETF Trust", None, "etf"),
    ("QQQ", "Invesco QQQ Trust", "Invesco QQQ Trust", None, "etf"),
    ("AAPL", "Apple Inc.", "Apple", "0000320193", "stock"),
]


@pytest.fixture
def conn() -> Iterator[psycopg.Connection[Any]]:
    try:
        connection = psycopg.connect(db.LOCAL_DATABASE_URL, connect_timeout=2)
    except psycopg.OperationalError:
        pytest.skip("local Supabase is not running (start it with make dev)")
    try:
        connection.execute("delete from public.watchlist_items")
        for symbol, name, short, cik, kind in SECURITIES:
            connection.execute(
                """
                insert into public.securities (symbol, name, short_name, cik, kind)
                values (%s, %s, %s, %s, %s)
                on conflict (symbol) do update set
                  name = excluded.name, short_name = excluded.short_name, cik = excluded.cik,
                  kind = excluded.kind, active = true
                """,
                (symbol, name, short, cik, kind),
            )
        connection.execute(
            "insert into auth.users (id, email) values (%s, 'store@example.com')", (USER,)
        )
        for symbol in ("NVDA", "MSFT"):
            connection.execute(
                "insert into public.watchlist_items (user_id, symbol) values (%s, %s)",
                (USER, symbol),
            )
        yield connection
    finally:
        connection.rollback()
        connection.close()


def event(kind: str, key: str, title: str) -> EventDraft:
    return EventDraft(
        symbol="NVDA",
        kind=kind,
        tier=1,
        occurred_at=NOW,
        title=title,
        summary="Summary.",
        dedupe_key=key,
        sources=[Source("SEC EDGAR", "https://www.sec.gov/x")],
        numbers=[("Price", "$188.00")],
        extra={"change": "-0.06"},
        llm_meta={"model": "fake-llm"},
    )


def test_watched_is_watchlists_plus_spy_and_qqq(conn: psycopg.Connection[Any]) -> None:
    store = PgStore(conn)
    # Apple is in the database but on nobody's watchlist, so it is not polled.
    assert [w.symbol for w in store.watched()] == ["MSFT", "NVDA", "QQQ", "SPY"]
    nvda = store.watched()[1]
    assert (nvda.short_name, nvda.kind, nvda.cik) == ("Nvidia", "stock", "0001045810")


def test_price_move_is_updated_in_place(conn: psycopg.Connection[Any]) -> None:
    store = PgStore(conn)
    key = "price_move:NVDA:2026-12-08"
    assert store.save_event(event("price_move", key, "Down 6.0% to $188.00")) == "new"
    assert store.save_event(event("price_move", key, "Down 6.0% to $188.00")) == "same"
    assert store.save_event(event("price_move", key, "Down 7.0% to $186.00")) == "updated"
    stored = store.get_event(key)
    assert stored is not None
    assert stored.payload["numbers"] == [{"label": "Price", "value": "$188.00"}]
    assert stored.llm_meta == {"model": "fake-llm"}
    row = conn.execute(
        "select title, source_urls from public.events where dedupe_key = %s", (key,)
    ).fetchone()
    assert row == ("Down 7.0% to $186.00", ["https://www.sec.gov/x"])


def test_other_events_are_written_once(conn: psycopg.Connection[Any]) -> None:
    store = PgStore(conn)
    key = "filing_8k:0001045810-26-000090"
    assert store.save_event(event("filing_8k", key, "8-K: first")) == "new"
    assert store.save_event(event("filing_8k", key, "8-K: second")) == "same"
    row = conn.execute("select title from public.events where dedupe_key = %s", (key,)).fetchone()
    assert row == ("8-K: first",)


def test_quotes_news_filings_and_earnings(conn: psycopg.Connection[Any]) -> None:
    store = PgStore(conn)
    day = date(2026, 12, 8)
    store.save_quote("NVDA", day, Decimal("188.00"), Decimal("200.00"))
    store.save_quote("NVDA", day, Decimal("186.00"), Decimal("200.00"))
    row = conn.execute(
        "select close, prev_close from public.quotes_daily where symbol = 'NVDA' and date = %s",
        (day,),
    ).fetchone()
    assert row == (Decimal("186.0000"), Decimal("200.0000"))

    # Intraday prices: the same trade time twice is stored once; pruning removes old rows.
    store.save_intraday("NVDA", NOW - timedelta(days=12), Decimal("190.00"))
    store.save_intraday("NVDA", NOW, Decimal("188.00"))
    store.save_intraday("NVDA", NOW, Decimal("188.00"))
    count = "select count(*) from public.quotes_intraday where symbol = 'NVDA'"
    assert conn.execute(count).fetchone() == (2,)
    assert store.prune_intraday(NOW - timedelta(days=10)) == 1
    assert conn.execute(count).fetchone() == (1,)

    # Past closes from the backfill never replace a stored close.
    rows = [
        (date(2026, 12, 4), Decimal("190.00"), None),
        (day, Decimal("999.00"), Decimal("190.00")),  # Dec 8 is already stored above
    ]
    assert store.save_closes("NVDA", rows) == 1
    assert store.close_counts(["NVDA", "MSFT"], date(2026, 12, 1)) == {"NVDA": 2}
    row = conn.execute(
        "select close from public.quotes_daily where symbol = 'NVDA' and date = %s", (day,)
    ).fetchone()
    assert row == (Decimal("186.0000"),)

    item = NewsItem("NVDA", "v1", "Nvidia falls", "Reuters", "https://news.test/1", NOW)
    assert store.save_news([item]) == 1
    assert store.save_news([item]) == 0

    ref = FilingRef(
        "0001045810-26-000090", "0001045810", "8-K", NOW, ("5.02", "9.01"), "a.htm", "8-K"
    )
    assert store.known_filings([ref.accession, "other"]) == set()
    store.save_filing(ref, "NVDA", "Item 5.02 ...")
    store.save_filing(ref, "NVDA", "Item 5.02 ...")
    assert store.known_filings([ref.accession, "other"]) == {ref.accession}

    def row_for(symbol: str, eps_est: str, hour: str) -> EarningsRow:
        return EarningsRow(
            symbol, date(2027, 1, 27), hour, 2027, 1, Decimal(eps_est), None, None, None
        )

    # A symbol not in securities is skipped instead of failing the whole job.
    assert store.save_earnings([row_for("AAPL", "2.95", ""), row_for("ZZZZ", "1", "bmo")]) == 1
    assert store.save_earnings([row_for("AAPL", "2.9581", "amc")]) == 1  # estimate moved
    row = conn.execute(
        "select eps_estimate, hour from public.earnings_calendar where symbol = 'AAPL'"
    ).fetchone()
    assert row == (Decimal("2.9581"), "amc")
    assert store.symbols_with_upcoming_earnings(date(2026, 12, 8)) == {"AAPL"}
    assert store.symbols_with_upcoming_earnings(date(2027, 2, 1)) == set()


def test_tick_twice_stores_each_event_once(conn: psycopg.Connection[Any]) -> None:
    _, market, sec, llm = setup()
    store = PgStore(conn)
    first = run_tick(store, market, sec, llm, NOW)
    second = run_tick(store, market, sec, llm, NOW)
    assert first["events"]["new"] == 6
    assert second["events"] == {"new": 0, "updated": 0, "same": 2}
    rows = conn.execute(
        "select kind, count(*) from public.events where symbol in ('NVDA', 'MSFT', 'SPY')"
        " group by kind order by kind"
    ).fetchall()
    assert rows == [("filing_8k", 2), ("insider_sell", 2), ("price_move", 2)]


def test_a_slot_counts_as_done_only_after_a_successful_run(conn: psycopg.Connection[Any]) -> None:
    # Rows are written directly: db.run_job commits, which would escape the rollback.
    slot = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)

    def log_run(ok: bool) -> None:
        conn.execute(
            "insert into public.job_runs (job, started_at, ok) values ('earnings', %s, %s)",
            (slot, ok),
        )

    assert not db.ran_ok_since(conn, "earnings", slot)
    log_run(False)
    assert not db.ran_ok_since(conn, "earnings", slot)  # a failed run is retried next wake-up
    log_run(True)
    assert db.ran_ok_since(conn, "earnings", slot)
    assert not db.ran_ok_since(conn, "earnings", datetime(2026, 12, 8, 22, 0, tzinfo=UTC))
