"""Finnhub parsing, the client's rules (rate limit, header key, news cache) and the limiter.

Parsers read real answers saved by scripts/fetch_fixtures.py. Expected values were read off
those files by hand.
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx

from tidings.market.finnhub import (
    Finnhub,
    parse_earnings,
    parse_news,
    parse_quote,
    parse_recommendations,
)
from tidings.market.ratelimit import RateLimiter

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "finnhub"


def load(name: str) -> Any:
    return json.loads((FIX / name).read_text())


# --- parsers -----------------------------------------------------------------------------


def test_quote_keeps_exact_decimals() -> None:
    q = parse_quote("AAPL", load("quote_AAPL.json"))
    assert q is not None
    assert q.price == Decimal("351.87")
    assert q.prev_close == Decimal("349.46")
    assert q.at == datetime(2026, 12, 8, 17, 17, 59, tzinfo=UTC)


def test_unknown_symbol_quote_is_none() -> None:
    # Finnhub's answer for a symbol it does not know: all zeros.
    zeros = {"c": 0, "d": None, "dp": None, "h": 0, "l": 0, "o": 0, "pc": 0, "t": 0}
    assert parse_quote("ZZZZ", zeros) is None


def test_news_parsing() -> None:
    items = parse_news("AAPL", load("news_AAPL.json"))
    assert len(items) == 99
    first = items[0]
    assert first.vendor_id == "144420194"
    assert first.source == "Yahoo"
    assert first.published_at == datetime(2026, 12, 8, 15, 33, 58, tzinfo=UTC)


def test_news_without_headline_or_url_is_skipped() -> None:
    rows = [
        {"id": 1, "headline": "", "url": "https://a", "datetime": 1, "source": "X"},
        {"id": 2, "headline": "Apple news", "url": "", "datetime": 1, "source": "X"},
    ]
    assert parse_news("AAPL", rows) == []


def test_earnings_parsing() -> None:
    rows = parse_earnings(load("earnings_calendar.json"))
    assert len(rows) == 40
    azo = next(r for r in rows if r.symbol == "AZO")
    assert azo.report_date == date(2026, 12, 8)
    assert azo.hour == "bmo"
    assert (azo.year, azo.quarter) == (2027, 1)
    assert azo.eps_actual == Decimal("37.51")
    assert azo.eps_estimate == Decimal("35.58")
    assert azo.revenue_actual == Decimal("4961540000")
    pl = next(r for r in rows if r.symbol == "PL")
    assert pl.eps_actual is None
    assert pl.eps_estimate == Decimal("-0.0262")


def test_recommendations_newest_first() -> None:
    recs = parse_recommendations(load("recommendation_AAPL.json"))
    assert [r.period for r in recs][:2] == [date(2026, 12, 1), date(2026, 11, 1)]
    dec = recs[0]
    assert (dec.strong_buy, dec.buy, dec.hold, dec.sell, dec.strong_sell) == (12, 21, 13, 3, 2)


# --- rate limiter ------------------------------------------------------------------------


class FakeClock:
    def __init__(self) -> None:
        self.t = 0.0
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.slept.append(s)
        self.t += s


def test_limiter_lets_n_calls_through_then_waits() -> None:
    clock = FakeClock()
    lim = RateLimiter(3, 60.0, clock=clock, sleep=clock.sleep)
    for _ in range(3):
        lim.wait()
    assert clock.slept == []
    clock.t = 10.0
    lim.wait()  # 4th call 10 s in: the first call leaves the window at 60 s
    assert clock.slept == [50.0]


def test_limiter_does_not_wait_after_the_window_passes() -> None:
    clock = FakeClock()
    lim = RateLimiter(2, 1.0, clock=clock, sleep=clock.sleep)
    lim.wait()
    lim.wait()
    clock.t = 1.0
    lim.wait()
    assert clock.slept == []


# --- client ------------------------------------------------------------------------------


def _finnhub(answers: dict[str, Any], seen: list[httpx.Request]) -> Finnhub:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=answers[request.url.path])

    client = httpx.Client(
        base_url="https://finnhub.test/api/v1",
        headers={"X-Finnhub-Token": "secret-key"},
        transport=httpx.MockTransport(handler),
    )
    clock = FakeClock()
    return Finnhub(client, clock=clock, sleep=clock.sleep)


def test_key_goes_in_header_not_url() -> None:
    seen: list[httpx.Request] = []
    fh = _finnhub({"/api/v1/quote": load("quote_AAPL.json")}, seen)
    assert fh.quote("AAPL") is not None
    assert seen[0].headers["X-Finnhub-Token"] == "secret-key"
    assert "secret-key" not in str(seen[0].url)
    assert seen[0].url.params["symbol"] == "AAPL"


def test_news_is_cached_within_ten_minutes() -> None:
    seen: list[httpx.Request] = []
    fh = _finnhub({"/api/v1/company-news": load("news_AAPL.json")}, seen)
    d = date(2026, 12, 8)
    first = fh.company_news("AAPL", d, d)
    second = fh.company_news("AAPL", d, d)
    assert first == second
    assert len(seen) == 1
    assert fh.calls == 1
    assert seen[0].url.params["from"] == "2026-12-08"
