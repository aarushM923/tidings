"""The earnings job and the analyst step with fakes. A second run adds nothing."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from tidings.earnings_job import run_analyst_trends, run_earnings
from tidings.market.base import EarningsRow
from tidings.market.fake import FakeMarket
from tidings.market.finnhub import parse_recommendations
from tidings.store import MemoryStore, Watched

FIX = Path(__file__).resolve().parents[1] / "fixtures"
NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)  # Tuesday 7:00 in New York


def row(symbol: str, day: date, hour: str, year: int, q: int, **nums: str) -> EarningsRow:
    def d(key: str) -> Decimal | None:
        return Decimal(nums[key]) if key in nums else None

    return EarningsRow(
        symbol, day, hour, year, q, d("eps_est"), d("eps"), d("rev_est"), d("rev")
    )  # fmt: skip


def setup() -> tuple[MemoryStore, FakeMarket]:
    store = MemoryStore(
        securities=[
            Watched("AAPL", "Apple Inc.", "Apple", "stock", "0000320193"),
            Watched("MSFT", "Microsoft Corp", "Microsoft", "stock", "0000789019"),
            Watched("NVDA", "NVIDIA Corp", "Nvidia", "stock", "0001045810"),
            Watched("SPY", "SPDR S&P 500 ETF Trust", "SPDR S&P 500 ETF Trust", "etf", None),
        ]
    )
    market = FakeMarket(
        earnings=[
            # Reported last night: EPS $3.10 vs $2.90, a surprise of 0.20 / 2.90 = +6.9%.
            row("MSFT", date(2026, 12, 7), "amc", 2027, 2, eps_est="2.90", eps="3.10",
                rev_est="80000000000", rev="81500000000"),
            # Thursday after the close: 2 trading days away.
            row("NVDA", date(2026, 12, 10), "amc", 2027, 3, eps_est="0.82", rev_est="5100000000"),
            # Not watched: saved for the Company screen, no event.
            row("AZO", date(2026, 12, 8), "bmo", 2027, 1, eps_est="35.58", eps="37.51"),
            # Apple is further out than the market-wide call reaches.
            row("AAPL", date(2027, 1, 27), "amc", 2027, 1, eps_est="2.9581"),
        ]
    )  # fmt: skip
    return store, market


def test_results_and_upcoming_reports() -> None:
    store, market = setup()
    stats = run_earnings(store, market, NOW)

    assert sorted(store.events) == [
        "earnings_result:MSFT:2027Q2",
        "earnings_upcoming:NVDA:2027Q3",
    ]
    result = store.events["earnings_result:MSFT:2027Q2"]
    assert (result.tier, result.title) == (1, "Beat the EPS estimate by 7%")
    assert result.summary == (
        "Beat the EPS estimate by 7% ($3.10 vs $2.90). Revenue $81.5B vs $80B expected."
    )
    upcoming = store.events["earnings_upcoming:NVDA:2027Q3"]
    assert (upcoming.tier, upcoming.title) == (2, "Earnings in 2 trading days, Thu Dec 10")
    assert stats["events"] == {"new": 2, "updated": 0, "same": 0}

    # Every row is kept, Apple's through its own call.
    assert sorted(store.earnings) == [
        ("AAPL", 2027, 1),
        ("AZO", 2027, 1),
        ("MSFT", 2027, 2),
        ("NVDA", 2027, 3),
    ]
    assert ("earnings_calendar", "AAPL") in market.calls
    assert ("earnings_calendar", "SPY") not in market.calls  # funds do not report earnings


def test_second_run_adds_nothing() -> None:
    store, market = setup()
    run_earnings(store, market, NOW)
    events, calls = dict(store.events), len(market.calls)

    stats = run_earnings(store, market, NOW)

    assert stats["events"] == {"new": 0, "updated": 0, "same": 2}
    assert store.events == events
    # Apple's next date is known now. Microsoft just reported and has no next date, so it
    # is asked about again in the morning run, but not later in the day.
    assert market.calls[calls:] == [("earnings_calendar", ""), ("earnings_calendar", "MSFT")]
    evening = datetime(2026, 12, 8, 22, 0, tzinfo=UTC)  # 17:00 in New York
    calls = len(market.calls)
    run_earnings(store, market, evening)
    assert market.calls[calls:] == [("earnings_calendar", "")]


def test_weekend_does_nothing() -> None:
    store, market = setup()
    assert run_earnings(store, market, datetime(2026, 12, 12, 12, tzinfo=UTC)) == {
        "skipped": "weekend"
    }
    assert market.calls == []


def test_analyst_trends_once_a_month() -> None:
    data = json.loads((FIX / "finnhub" / "recommendation_AAPL.json").read_text())
    store, _ = setup()
    market = FakeMarket(recs={"AAPL": parse_recommendations(data)})

    assert run_analyst_trends(store, market, NOW) == {
        "analyst_events": {"new": 1, "updated": 0, "same": 0}
    }
    assert store.events["analyst_trend:AAPL:2026-12-01"].title == (
        "Analysts rate it 33 buy, 13 hold, 5 sell"
    )
    assert run_analyst_trends(store, market, NOW)["analyst_events"]["new"] == 0
    assert ("recommendations", "SPY") not in market.calls
