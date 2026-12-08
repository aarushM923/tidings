"""The earnings job (SPEC 9.5): 7:00, 17:00 and 20:30 New York time on weekdays.

1. One market-wide calendar call for the last few days and the next month. Every row for a
   known security is saved to earnings_calendar.
2. For watched companies: an earnings_result event once the actual EPS is in, and an
   earnings_upcoming event 1 or 2 trading days before the report.
3. In the 7:00 run only: a per-company call for watched stocks with no future date saved
   yet, so the Company screen can show a report date further out than a month.

Also here: the analyst trend step, which the weekly sync job runs.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import Any

from tidings.clock import to_ny
from tidings.events.analyst import build_analyst_event
from tidings.events.earnings import build_result_event, build_upcoming_event
from tidings.market.base import MarketData
from tidings.store import Store

log = logging.getLogger(__name__)

RESULTS_LOOKBACK = timedelta(days=4)  # a result found later than this is old news
CALENDAR_AHEAD = timedelta(days=30)
NEXT_DATE_AHEAD = timedelta(days=120)  # one quarter and a bit
NEXT_DATE_BEFORE_HOUR = 12  # the per-company lookup runs in the 7:00 run only


def run_earnings(store: Store, market: MarketData, now: datetime) -> dict[str, Any]:
    today = to_ny(now).date()
    if today.weekday() >= 5:
        return {"skipped": "weekend"}
    watched = {w.symbol: w for w in store.watched() if w.kind != "etf"}

    rows = market.earnings_calendar(*upcoming_window(today))
    saved = store.save_earnings(rows)
    counts = {"new": 0, "updated": 0, "same": 0}
    for row in rows:
        company = watched.get(row.symbol)
        if company is None:
            continue
        result = build_result_event(row, company.cik, now)
        if result is not None:
            counts[store.save_event(result)] += 1
        upcoming = build_upcoming_event(row, company.short_name, company.cik, today, now)
        if upcoming is not None:
            counts[store.save_event(upcoming)] += 1

    # Watched stocks whose next report is further out than the market-wide call reaches.
    # Only in the morning run: a company that just reported often has no next date for
    # weeks, and asking three times a day would waste calls.
    if to_ny(now).hour >= NEXT_DATE_BEFORE_HOUR:
        return {"calendar_rows": len(rows), "rows_saved": saved, "events": counts}
    known = store.symbols_with_upcoming_earnings(today)
    for symbol in sorted(set(watched) - known):
        saved += store.save_earnings(
            market.earnings_calendar(today, today + NEXT_DATE_AHEAD, symbol=symbol)
        )
    return {"calendar_rows": len(rows), "rows_saved": saved, "events": counts}


def run_analyst_trends(store: Store, market: MarketData, now: datetime) -> dict[str, Any]:
    """One analyst_trend event per watched stock per month (SPEC 9.1). Finnhub updates the
    counts monthly, so a weekly run finds each new month within a week."""
    counts = {"new": 0, "updated": 0, "same": 0}
    for company in store.watched():
        if company.kind == "etf":
            continue  # funds have no analyst ratings
        event = build_analyst_event(market.recommendations(company.symbol), now)
        if event is not None:
            event.symbol = company.symbol
            counts[store.save_event(event)] += 1
    return {"analyst_events": counts}


def upcoming_window(today: date) -> tuple[date, date]:
    """The calendar range the market-wide call asks for."""
    return today - RESULTS_LOOKBACK, today + CALENDAR_AHEAD
