"""The new-stock catch-up (tidings/catchup.py), with the saved filings and fake market data
the tick tests use. Values checked by hand."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

from tests.unit.test_tick import FILINGS, MSFT_CIK, FakeSec
from tidings.catchup import run_catchup
from tidings.market.base import EarningsRow, Recommendation
from tidings.market.fake import FakeMarket
from tidings.market.tiingo import DailyClose
from tidings.store import MemoryStore, Watched

NOW = datetime(2026, 12, 9, 1, 55, tzinfo=UTC)  # Tuesday 20:55 in New York, after the tick window


def rec(symbol: str, month: int, buy: int, hold: int, sell: int) -> Recommendation:
    return Recommendation(symbol, date(2026, month, 1), 0, buy, hold, sell, 0)


class FakeHistory:
    def __init__(self) -> None:
        self.asked: list[str] = []

    def daily_closes(self, symbol: str, start: date, end: date) -> list[DailyClose]:
        self.asked.append(symbol)
        days = [date(2026, 12, 4), date(2026, 12, 7), date(2026, 12, 8)]
        return [DailyClose(d, Decimal(100 + i)) for i, d in enumerate(days)]


def setup() -> tuple[MemoryStore, FakeMarket]:
    store = MemoryStore(
        securities=[
            Watched("MSFT", "Microsoft Corp", "Microsoft", "stock", MSFT_CIK),
            Watched("SPY", "SPDR S&P 500 ETF Trust", "SPDR S&P 500 ETF Trust", "etf", None),
        ]
    )
    market = FakeMarket(
        earnings=[
            # Reports 2027-01-27, 49 days out: past the 30-day market-wide call, inside 120.
            EarningsRow("MSFT", date(2027, 1, 27), "amc", 2027, 2, None, None, None, None),
        ],
        recs={"MSFT": [rec("MSFT", 12, 50, 6, 1), rec("MSFT", 11, 48, 8, 1)]},
    )
    return store, market


def test_a_new_stock_gets_everything_at_once() -> None:
    store, market = setup()
    history = FakeHistory()
    stats = run_catchup(store, market, FakeSec(), NOW, ["msft"], history=history)

    assert stats["symbols"] == ["MSFT"]
    assert history.asked == ["MSFT"]
    assert stats["closes"] == {"MSFT": 3}
    # Analyst event: 0 + 50 buy, 6 hold, 1 + 0 sell, against 48, 8, 1 in November.
    event = store.events["analyst_trend:MSFT:2026-12-01"]
    assert (
        event.summary
        == "Analysts rate it 50 buy, 6 hold, 1 sell, against 48 buy, 8 hold, 1 sell last month."
    )
    assert stats["earnings_rows"] == 1
    assert store.symbols_with_upcoming_earnings(date(2026, 12, 8)) == {"MSFT"}
    # Both MSFT filings are inside 7 days of Dec 9 (Dec 5 8-K, Dec 3 Form 4).
    assert stats["filings"] == len(FILINGS[MSFT_CIK]) == 2
    assert store.caught_up == {"MSFT": NOW}


def test_each_stock_is_caught_up_once() -> None:
    store, market = setup()
    run_catchup(store, market, FakeSec(), NOW, ["MSFT"])
    market.calls.clear()
    again = run_catchup(store, market, FakeSec(), NOW, ["MSFT"])
    assert again["symbols"] == []
    assert market.calls == []


def test_the_tick_form_catches_up_every_new_watched_stock_and_funds_get_closes_only() -> None:
    store, market = setup()
    history = FakeHistory()
    stats = run_catchup(store, market, FakeSec(), NOW, None, history=history)
    assert stats["symbols"] == ["MSFT", "SPY"]
    assert history.asked == ["MSFT", "SPY"]
    assert ("recommendations", "SPY") not in market.calls
    assert ("earnings_calendar", "SPY") not in market.calls


def test_a_symbol_nobody_watches_is_ignored() -> None:
    store, market = setup()
    stats = run_catchup(store, market, FakeSec(), NOW, ["TSLA"])
    assert stats["symbols"] == []
    assert market.calls == []


def test_a_failed_step_leaves_the_stock_for_the_next_run() -> None:
    store, market = setup()

    def broken(symbol: str) -> list[Recommendation]:
        raise TimeoutError("Finnhub timed out")

    market.recommendations = broken  # type: ignore[method-assign]
    stats = run_catchup(store, market, FakeSec(), NOW, ["MSFT"])
    assert stats["errors"] == ["analyst MSFT: Finnhub timed out"]
    assert stats["earnings_rows"] == 1  # the other steps still ran
    assert store.caught_up == {}
