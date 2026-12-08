"""Tiingo client for daily closes (SPEC 8.1), used to fill a year of chart history.

Finnhub's free plan gives only the latest quote, so a stock's chart would start empty and
grow by one close a day. Tiingo gives past daily closes. The free plan allows 50 requests
an hour and is for personal use: fine while the owner is the only user. A plan that allows
display to other people is needed before invitees join (docs/DATA_LICENSING.md).

Rules:
- One shared limit of 45 calls an hour for the whole worker run, under Tiingo's 50.
- 429 and 5xx answers are retried with backoff (tidings.http.get_with_retry).
- The key goes in the Authorization header, never in the URL, so no log line can show it.
- The chart shows the raw close (what the price was that day), not the split-adjusted one,
  to match the closes Finnhub gives each day.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

import httpx

from tidings.http import get_with_retry
from tidings.market.ratelimit import RateLimiter

BASE_URL = "https://api.tiingo.com"
CALLS_PER_HOUR = 45


@dataclass(frozen=True)
class DailyClose:
    day: date
    close: Decimal


def make_client(api_key: str) -> httpx.Client:
    return httpx.Client(
        base_url=BASE_URL,
        headers={"Authorization": f"Token {api_key}", "Content-Type": "application/json"},
        timeout=30.0,
    )


def tiingo_ticker(symbol: str) -> str:
    """Tiingo writes share classes with a dash: BRK.B is BRK-B."""
    return symbol.replace(".", "-")


def parse_daily(data: list[dict[str, Any]]) -> list[DailyClose]:
    """Rows like {"date": "2025-12-08T00:00:00.000Z", "close": 250.2, ...}, oldest first.
    Rows without a positive close are skipped."""
    out = []
    for row in data:
        raw, when = row.get("close"), row.get("date")
        if raw is None or not when:
            continue
        close = Decimal(str(raw))  # str() first, so 0.1 stays 0.1
        if close > 0:
            out.append(DailyClose(date.fromisoformat(str(when)[:10]), close))
    return sorted(out, key=lambda r: r.day)


@dataclass(frozen=True)
class DailyBar:
    """One day for the backtest: the raw close (for market cap) and the adjusted close
    (for returns: splits and dividends folded in)."""

    day: date
    close: float
    adj_close: float


def parse_bars(data: list[dict[str, Any]]) -> list[DailyBar]:
    out = []
    for row in data:
        close, adj, when = row.get("close"), row.get("adjClose"), row.get("date")
        if close is None or adj is None or not when:
            continue
        if float(close) > 0 and float(adj) > 0:
            out.append(DailyBar(date.fromisoformat(str(when)[:10]), float(close), float(adj)))
    return sorted(out, key=lambda r: r.day)


class Tiingo:
    """The live history source."""

    def __init__(
        self,
        client: httpx.Client,
        *,
        limiter: RateLimiter | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._client = client
        self._limiter = limiter or RateLimiter(CALLS_PER_HOUR, 3600.0, sleep=sleep)
        self._sleep = sleep
        self.calls = 0

    def daily_closes(self, symbol: str, start: date, end: date) -> list[DailyClose]:
        self._limiter.wait()
        self.calls += 1
        url = httpx.URL(
            f"/tiingo/daily/{tiingo_ticker(symbol)}/prices",
            params={"startDate": start.isoformat(), "endDate": end.isoformat()},
        )
        response = get_with_retry(self._client, str(url), sleep=self._sleep)
        return parse_daily(response.json())

    def daily_bars(self, symbol: str, start: date, end: date) -> list[DailyBar]:
        """Raw and adjusted closes, for the Ideas backtest (one call per symbol)."""
        self._limiter.wait()
        self.calls += 1
        url = httpx.URL(
            f"/tiingo/daily/{tiingo_ticker(symbol)}/prices",
            params={"startDate": start.isoformat(), "endDate": end.isoformat()},
        )
        response = get_with_retry(self._client, str(url), sleep=self._sleep)
        return parse_bars(response.json())
