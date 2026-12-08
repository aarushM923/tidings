"""A MarketData provider for tests and `make tick` without keys.

It answers from plain Python data that a test sets up, and records every call so a test can
check, for example, that news was only fetched for symbols that moved.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from tidings.market.base import EarningsRow, NewsItem, Quote, Recommendation


@dataclass
class FakeMarket:
    quotes: dict[str, Quote] = field(default_factory=dict)
    news: dict[str, list[NewsItem]] = field(default_factory=dict)
    earnings: list[EarningsRow] = field(default_factory=list)
    recs: dict[str, list[Recommendation]] = field(default_factory=dict)
    calls: list[tuple[str, str]] = field(default_factory=list)  # (method, symbol or "")

    def quote(self, symbol: str) -> Quote | None:
        self.calls.append(("quote", symbol))
        return self.quotes.get(symbol)

    def company_news(self, symbol: str, start: date, end: date) -> list[NewsItem]:
        self.calls.append(("company_news", symbol))
        return [n for n in self.news.get(symbol, []) if start <= n.published_at.date() <= end]

    def earnings_calendar(
        self, start: date, end: date, symbol: str | None = None
    ) -> list[EarningsRow]:
        self.calls.append(("earnings_calendar", symbol or ""))
        return [
            e
            for e in self.earnings
            if start <= e.report_date <= end and (symbol is None or e.symbol == symbol)
        ]

    def recommendations(self, symbol: str) -> list[Recommendation]:
        self.calls.append(("recommendations", symbol))
        return sorted(self.recs.get(symbol, []), key=lambda r: r.period, reverse=True)
