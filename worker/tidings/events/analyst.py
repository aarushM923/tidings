"""Analyst recommendation trends (SPEC 9.1): a tier 3 event when a new month's counts arrive.

Text: "Analysts: 32 buy, 8 hold, 1 sell (last month 30, 9, 2)". Strong buy is counted as buy
and strong sell as sell, so the line stays short.
"""

from __future__ import annotations

from datetime import datetime

from tidings.events.model import EventDraft, Source
from tidings.market.base import Recommendation

SOURCE = Source(
    "Finnhub recommendation trends", "https://finnhub.io/docs/api/recommendation-trends"
)


def counts(r: Recommendation) -> tuple[int, int, int]:
    """(buy, hold, sell) with strong buy and strong sell folded in."""
    return r.strong_buy + r.buy, r.hold, r.sell + r.strong_sell


def build_analyst_event(recs: list[Recommendation], now: datetime) -> EventDraft | None:
    """The event for the newest month, compared with the month before. `recs` is newest
    first. Needs two months to compare."""
    if len(recs) < 2:
        return None
    this, last = recs[0], recs[1]
    b, h, s = counts(this)
    lb, lh, ls = counts(last)
    line = f"Analysts: {b} buy, {h} hold, {s} sell"
    return EventDraft(
        symbol=this.symbol,
        kind="analyst_trend",
        tier=3,
        occurred_at=now,
        title=line,
        summary=f"{line} (last month {lb}, {lh}, {ls}).",
        dedupe_key=f"analyst_trend:{this.symbol}:{this.period.isoformat()}",
        sources=[SOURCE],
        numbers=[
            ("This month", f"{b} buy, {h} hold, {s} sell"),
            ("Last month", f"{lb} buy, {lh} hold, {ls} sell"),
        ],
        extra={
            "period": this.period.isoformat(),
            "this_month": {"buy": b, "hold": h, "sell": s},
            "last_month": {"buy": lb, "hold": lh, "sell": ls},
        },
    )
