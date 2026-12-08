"""Tiingo daily closes and the chart history backfill, with saved JSON and fakes only.

The fixture follows the response format in Tiingo's end-of-day API documentation. It has
its rows out of order and one row with a zero close, to test the parser.
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx

from tidings.backfill import MIN_CLOSES, backfill_closes, with_prev_close
from tidings.market.ratelimit import RateLimiter
from tidings.market.tiingo import DailyClose, Tiingo, parse_daily, tiingo_ticker
from tidings.store import MemoryStore, Watched

FIXTURES = Path(__file__).parent.parent / "fixtures" / "tiingo"
TODAY = date(2026, 12, 8)


def load(name: str) -> Any:
    return json.loads((FIXTURES / name).read_text())


def test_parse_daily_sorts_and_skips_zero_closes() -> None:
    rows = parse_daily(load("daily_MSFT.json"))
    assert rows == [
        DailyClose(date(2026, 12, 1), Decimal("468.25")),
        DailyClose(date(2026, 12, 2), Decimal("470.1")),
        DailyClose(date(2026, 12, 4), Decimal("461.08")),
    ]


def test_ticker_uses_a_dash_for_share_classes() -> None:
    assert tiingo_ticker("BRK.B") == "BRK-B"
    assert tiingo_ticker("MSFT") == "MSFT"


def test_client_sends_the_key_in_a_header_and_dates_in_the_url() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=load("daily_MSFT.json"))

    client = httpx.Client(
        base_url="https://api.tiingo.com",
        headers={"Authorization": "Token test-key"},
        transport=httpx.MockTransport(handler),
    )
    tiingo = Tiingo(client, limiter=RateLimiter(100, 1.0, sleep=lambda _s: None))
    rows = tiingo.daily_closes("BRK.B", date(2025, 12, 3), TODAY)
    assert len(rows) == 3
    req = seen[0]
    assert req.url.path == "/tiingo/daily/BRK-B/prices"
    assert req.url.params["startDate"] == "2025-12-03"
    assert req.url.params["endDate"] == "2026-12-08"
    assert "test-key" not in str(req.url)  # never in the URL, so never in a log line
    assert req.headers["Authorization"] == "Token test-key"


def test_with_prev_close_chains_each_day_to_the_one_before() -> None:
    rows = parse_daily(load("daily_MSFT.json"))
    assert with_prev_close(rows) == [
        (date(2026, 12, 1), Decimal("468.25"), None),
        (date(2026, 12, 2), Decimal("470.1"), Decimal("468.25")),
        (date(2026, 12, 4), Decimal("461.08"), Decimal("470.1")),
    ]


class FakeHistory:
    def __init__(self, fail: set[str] | None = None) -> None:
        self.asked: list[str] = []
        self.fail = fail or set()

    def daily_closes(self, symbol: str, start: date, end: date) -> list[DailyClose]:
        self.asked.append(symbol)
        if symbol in self.fail:
            raise httpx.HTTPError("unknown ticker")
        return parse_daily(load("daily_MSFT.json"))


def test_backfill_fills_only_stocks_without_history_and_keeps_stored_closes() -> None:
    store = MemoryStore()
    # MSFT already has today's close from Finnhub; NVDA has a full history.
    store.quotes[("MSFT", date(2026, 12, 4))] = (Decimal("462.00"), Decimal("470.00"))
    for i in range(MIN_CLOSES):
        store.quotes[("NVDA", date.fromordinal(TODAY.toordinal() - i))] = (
            Decimal("1"),
            Decimal("1"),
        )
    source = FakeHistory()
    saved = backfill_closes(store, source, ["MSFT", "NVDA"], TODAY)
    assert source.asked == ["MSFT"]
    assert saved == {"MSFT": 2}  # Dec 1 and Dec 2; Dec 4 was already stored
    assert store.quotes[("MSFT", date(2026, 12, 4))] == (Decimal("462.00"), Decimal("470.00"))
    assert store.quotes[("MSFT", date(2026, 12, 2))] == (Decimal("470.1"), Decimal("468.25"))


def test_backfill_limits_each_run_and_isolates_failures() -> None:
    store = MemoryStore()
    source = FakeHistory(fail={"BAD"})
    saved = backfill_closes(store, source, ["BAD", "A", "B", "C"], TODAY, per_run=3)
    assert source.asked == ["BAD", "A", "B"]
    assert saved == {"BAD": -1, "A": 3, "B": 3}


def test_tick_runs_the_backfill_when_given_a_history_source() -> None:
    from tests.unit.test_tick import FakeSec, quote  # the tick test's fakes
    from tidings.market.fake import FakeMarket
    from tidings.tick import run_tick

    store = MemoryStore(securities=[Watched("MSFT", "Microsoft Corp", "Microsoft", "stock", None)])
    market = FakeMarket(quotes={"MSFT": quote("MSFT", "500.00", "495.00")})
    now = datetime(2026, 12, 8, 15, 30, tzinfo=UTC)
    stats = run_tick(store, market, FakeSec(), None, now, FakeHistory())
    assert stats["backfilled"] == {"MSFT": 3}
