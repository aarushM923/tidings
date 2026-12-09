"""Catch up a newly watched stock (owner's request, 2026-12-09).

The scheduled jobs fill a stock's data bit by bit: closes on the next tick, analyst
ratings on Sunday, its next earnings date in the 7:00 earnings run, yearly SEC numbers on
Sunday. A stock added in the evening showed almost nothing until the next morning, and some
of it not until Sunday. The catch-up does all of it at once, with the same code those jobs
use, the first time anyone watches a stock:

1. A year of daily closes (Tiingo), when fewer than the backfill minimum are stored.
2. The analyst rating counts for this month against last month (Finnhub), tier 3.
3. Its next earnings date, up to about 4 months ahead (Finnhub).
4. Three fiscal years of revenue, profit, assets and liabilities (SEC), for Ask.
5. Its filings from the last 7 days, exactly as the tick reads them.

Two things start it: every tick catches up any watched stock that never had it, and the app
asks the `stock-added` Edge Function right after an add, which starts the `catchup`
workflow so the new stock is filled within a couple of minutes. `securities.caught_up_at`
records that it was done, so each stock is caught up once.

Funds get only the closes: they have no analyst ratings, earnings or company filings.
One step failing is logged and the others still run. Nothing here sends a message; any new
tier 1 filing is sent by the next tick's dispatch, as it would be anyway.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from datetime import datetime
from typing import Any

import psycopg

from tidings.backfill import HistorySource, backfill_closes
from tidings.clock import to_ny
from tidings.earnings_job import NEXT_DATE_AHEAD, RESULTS_LOOKBACK
from tidings.events.analyst import build_analyst_event
from tidings.fundamentals import FactsSource, sync_fundamentals
from tidings.llm.client import LLM
from tidings.market.base import MarketData
from tidings.store import Store
from tidings.tick import FilingSource, TickStats, _filings_step

log = logging.getLogger(__name__)

MAX_SYMBOLS = 10  # per run; any left over are caught up by the next run


def run_catchup(
    store: Store,
    market: MarketData,
    sec: FilingSource,
    now: datetime,
    symbols: Sequence[str] | None = None,
    *,
    history: HistorySource | None = None,
    llm: LLM | None = None,
    facts: FactsSource | None = None,
    conn: psycopg.Connection[Any] | None = None,
) -> dict[str, Any]:
    """Catch up watched stocks that never had it: all of them when `symbols` is None (the
    tick), or only those named (the app's request after an add). A symbol nobody watches is
    skipped, so the request cannot be used to fetch anything for anyone. Returns counts for
    job_runs."""
    watched = {w.symbol: w for w in store.watched()}
    asked = list(watched) if symbols is None else [s.upper() for s in symbols]
    todo = store.not_caught_up([s for s in asked if s in watched])[:MAX_SYMBOLS]
    companies = [watched[s] for s in todo]
    errors: list[str] = []
    failed: set[str] = set()
    stats: dict[str, Any] = {"symbols": todo, "errors": errors}
    if not companies:
        return stats
    today = to_ny(now).date()

    def fail(step: str, symbol: str, exc: Exception) -> None:
        log.warning("catchup: %s for %s failed", step, symbol, exc_info=True)
        errors.append(f"{step} {symbol}: {exc}"[:200])
        failed.add(symbol)

    if history is not None:
        stats["closes"] = backfill_closes(store, history, todo, today)

    stocks = [w for w in companies if w.kind != "etf"]  # funds: closes only
    analyst = earnings = 0
    for w in stocks:
        try:
            event = build_analyst_event(market.recommendations(w.symbol), now)
            if event is not None:
                event.symbol = w.symbol
                analyst += store.save_event(event) == "new"
        except Exception as exc:  # one failed call must not stop the rest
            fail("analyst", w.symbol, exc)
        try:
            rows = market.earnings_calendar(
                today - RESULTS_LOOKBACK, today + NEXT_DATE_AHEAD, symbol=w.symbol
            )
            earnings += store.save_earnings(rows)
        except Exception as exc:
            fail("earnings", w.symbol, exc)
    stats["analyst_events"] = analyst
    stats["earnings_rows"] = earnings

    if facts is not None and conn is not None:
        try:
            stats |= sync_fundamentals(conn, facts, stocks, now)
        except Exception as exc:  # the Sunday sync tries again
            log.warning("catchup: yearly SEC numbers failed", exc_info=True)
            errors.append(f"fundamentals: {exc}"[:200])

    tick = TickStats()
    for w in stocks:
        if not w.cik:
            continue
        try:
            _filings_step(store, sec, llm, w, now, tick)
        except Exception as exc:
            fail("filings", w.symbol, exc)
    stats["filings"] = tick.filings
    stats["events"] = tick.as_dict()["events"]
    stats["llm_calls"] = tick.llm_calls

    # A symbol with a failed step is tried again next run; the rest are done for good.
    store.mark_caught_up([s for s in todo if s not in failed], now)
    return stats
