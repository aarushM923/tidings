"""The market data interface (SPEC 8).

Prices and news come from vendors whose licenses may change (gate H7), so the rest of the
worker only sees these types and the `MarketData` protocol. Swapping Finnhub for another
provider means writing one new file that returns the same types.

Money and prices are `Decimal`, never float, so cents never drift (SPEC 7).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True)
class Quote:
    symbol: str
    price: Decimal  # the latest trade price
    prev_close: Decimal  # yesterday's close
    at: datetime  # when the price was last updated (UTC)


@dataclass(frozen=True)
class NewsItem:
    symbol: str
    vendor_id: str  # the vendor's own id, used to avoid storing a headline twice
    headline: str
    source: str  # the publisher's name, shown next to the link
    url: str
    published_at: datetime  # UTC


@dataclass(frozen=True)
class EarningsRow:
    symbol: str
    report_date: date
    hour: str  # "bmo" before the open, "amc" after the close, "dmh" during, "" unknown
    year: int  # fiscal year
    quarter: int  # fiscal quarter, 1 to 4
    eps_estimate: Decimal | None
    eps_actual: Decimal | None
    revenue_estimate: Decimal | None
    revenue_actual: Decimal | None


@dataclass(frozen=True)
class Recommendation:
    """One month of analyst recommendation counts for one symbol."""

    symbol: str
    period: date  # first day of the month
    strong_buy: int
    buy: int
    hold: int
    sell: int
    strong_sell: int


class MarketData(Protocol):
    def quote(self, symbol: str) -> Quote | None:
        """The latest price, or None when the vendor has no price for the symbol."""
        ...

    def company_news(self, symbol: str, start: date, end: date) -> list[NewsItem]:
        """Headlines the vendor tagged to this symbol between two dates, inclusive."""
        ...

    def earnings_calendar(
        self, start: date, end: date, symbol: str | None = None
    ) -> list[EarningsRow]:
        """Earnings dates in the range, with estimates and actuals: every company's, or one
        company's when `symbol` is given."""
        ...

    def recommendations(self, symbol: str) -> list[Recommendation]:
        """Monthly analyst counts, newest month first."""
        ...
