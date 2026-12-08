"""Fill a year of daily closes for watched stocks that have little chart history.

A stock gets a full year from Tiingo the first time the tick sees it with fewer than
MIN_CLOSES closes stored; after that, Finnhub adds one close a day. Closes already stored
are never overwritten. Each tick fills at most PER_RUN stocks so it stays within Tiingo's
hourly limit (4 ticks an hour times 3 is 12 requests).
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from typing import Protocol

from tidings.market.tiingo import DailyClose
from tidings.store import Store

log = logging.getLogger(__name__)

YEAR = timedelta(days=370)  # one year plus a few days, so 1Y starts a full year back
MIN_CLOSES = 200  # about 10 months of trading days; fewer means the history is missing
PER_RUN = 3


class HistorySource(Protocol):
    def daily_closes(self, symbol: str, start: date, end: date) -> list[DailyClose]: ...


def with_prev_close(rows: Sequence[DailyClose]) -> list[tuple[date, Decimal, Decimal | None]]:
    """(day, close, previous day's close). The first row has no previous close."""
    out: list[tuple[date, Decimal, Decimal | None]] = []
    prev: Decimal | None = None
    for r in rows:
        out.append((r.day, r.close, prev))
        prev = r.close
    return out


def backfill_closes(
    store: Store,
    source: HistorySource,
    symbols: Sequence[str],
    today: date,
    per_run: int = PER_RUN,
) -> dict[str, int]:
    """Fill history for up to `per_run` symbols that need it. Returns closes saved per symbol.
    One symbol failing (unknown to Tiingo, a timeout) does not stop the others."""
    counts = store.close_counts(symbols, today - YEAR)
    need = [s for s in symbols if counts.get(s, 0) < MIN_CLOSES][:per_run]
    saved: dict[str, int] = {}
    for symbol in need:
        try:
            rows = source.daily_closes(symbol, today - YEAR, today)
        except Exception:  # one bad symbol (unknown to Tiingo, a timeout) must not stop the tick
            log.warning("backfill: daily closes for %s failed", symbol, exc_info=True)
            saved[symbol] = -1
            continue
        saved[symbol] = store.save_closes(symbol, with_prev_close(rows))
    return saved
