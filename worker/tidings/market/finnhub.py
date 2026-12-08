"""Finnhub client (SPEC 8.1).

Rules:
- One shared limit of 55 calls a minute for the whole worker run.
- 429 and 5xx answers are retried with backoff, 3 tries (tidings.http.get_with_retry).
- Company news is kept for 10 minutes per symbol and date range, so asking twice in one run
  costs one call.
- The key goes in the X-Finnhub-Token header, never in the URL, so it can never show up in a
  log line that prints a URL.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import httpx

from tidings.http import get_with_retry
from tidings.market.base import EarningsRow, NewsItem, Quote, Recommendation
from tidings.market.ratelimit import RateLimiter

BASE_URL = "https://finnhub.io/api/v1"
CALLS_PER_MINUTE = 55
NEWS_CACHE_SECONDS = 600


def make_client(api_key: str) -> httpx.Client:
    return httpx.Client(
        base_url=BASE_URL,
        headers={"X-Finnhub-Token": api_key},
        timeout=30.0,
    )


def _dec(value: Any) -> Decimal | None:
    """Turn a JSON number into a Decimal without float rounding noise (0.1 stays 0.1)."""
    if value is None:
        return None
    return Decimal(str(value))


def parse_quote(symbol: str, data: dict[str, Any]) -> Quote | None:
    """Finnhub answers an unknown symbol with zeros instead of an error."""
    price, prev = _dec(data.get("c")), _dec(data.get("pc"))
    if not price or not prev or not data.get("t"):
        return None
    return Quote(
        symbol=symbol,
        price=price,
        prev_close=prev,
        at=datetime.fromtimestamp(int(data["t"]), tz=UTC),
    )


def parse_news(symbol: str, data: list[dict[str, Any]]) -> list[NewsItem]:
    items = []
    for row in data:
        headline = (row.get("headline") or "").strip()
        url = row.get("url") or ""
        if not headline or not url or not row.get("datetime"):
            continue  # nothing to show or link to
        items.append(
            NewsItem(
                symbol=symbol,
                vendor_id=str(row.get("id")),
                headline=headline,
                source=(row.get("source") or "").strip(),
                url=url,
                published_at=datetime.fromtimestamp(int(row["datetime"]), tz=UTC),
            )
        )
    return items


def parse_earnings(data: dict[str, Any]) -> list[EarningsRow]:
    rows = []
    for row in data.get("earningsCalendar") or []:
        if not row.get("symbol") or not row.get("date"):
            continue
        rows.append(
            EarningsRow(
                symbol=row["symbol"],
                report_date=date.fromisoformat(row["date"]),
                hour=row.get("hour") or "",
                year=int(row.get("year") or 0),
                quarter=int(row.get("quarter") or 0),
                eps_estimate=_dec(row.get("epsEstimate")),
                eps_actual=_dec(row.get("epsActual")),
                revenue_estimate=_dec(row.get("revenueEstimate")),
                revenue_actual=_dec(row.get("revenueActual")),
            )
        )
    return rows


def parse_recommendations(data: list[dict[str, Any]]) -> list[Recommendation]:
    recs = [
        Recommendation(
            symbol=row["symbol"],
            period=date.fromisoformat(row["period"]),
            strong_buy=int(row.get("strongBuy") or 0),
            buy=int(row.get("buy") or 0),
            hold=int(row.get("hold") or 0),
            sell=int(row.get("sell") or 0),
            strong_sell=int(row.get("strongSell") or 0),
        )
        for row in data
        if row.get("symbol") and row.get("period")
    ]
    return sorted(recs, key=lambda r: r.period, reverse=True)


class Finnhub:
    """The live MarketData provider."""

    def __init__(
        self,
        client: httpx.Client,
        *,
        limiter: RateLimiter | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._client = client
        self._limiter = limiter or RateLimiter(CALLS_PER_MINUTE, 60.0, clock=clock, sleep=sleep)
        self._clock = clock
        self._sleep = sleep
        self._news_cache: dict[tuple[str, date, date], tuple[float, list[NewsItem]]] = {}
        self.calls = 0  # how many requests this run made, for the job's stats

    def _get(self, path: str, **params: str) -> Any:
        self._limiter.wait()
        self.calls += 1
        url = httpx.URL(path, params=params)
        return get_with_retry(self._client, str(url), sleep=self._sleep).json()

    def quote(self, symbol: str) -> Quote | None:
        return parse_quote(symbol, self._get("/quote", symbol=symbol))

    def company_news(self, symbol: str, start: date, end: date) -> list[NewsItem]:
        key = (symbol, start, end)
        cached = self._news_cache.get(key)
        if cached and self._clock() - cached[0] < NEWS_CACHE_SECONDS:
            return cached[1]
        data = self._get(
            "/company-news", symbol=symbol, **{"from": start.isoformat(), "to": end.isoformat()}
        )
        items = parse_news(symbol, data)
        self._news_cache[key] = (self._clock(), items)
        return items

    def earnings_calendar(
        self, start: date, end: date, symbol: str | None = None
    ) -> list[EarningsRow]:
        params = {"from": start.isoformat(), "to": end.isoformat()}
        if symbol:
            params["symbol"] = symbol
        data = self._get("/calendar/earnings", **params)
        return parse_earnings(data)

    def recommendations(self, symbol: str) -> list[Recommendation]:
        return parse_recommendations(self._get("/stock/recommendation", symbol=symbol))
