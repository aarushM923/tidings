"""The weekly `sync` job (SPEC 9.5, Sunday 3:00 New York time).

1. Download the SEC ticker list and the S&P 500 list (or read them from the cache).
2. Build the list of securities and make the database match it.
3. Delete deliveries and app_events older than 180 days.
4. Record the run in job_runs.

With a market data provider it also writes analyst trends, and with an SEC client the
yearly SEC numbers of watched companies (tidings/fundamentals.py) and the holdings and
fees of funds people own, for the check-up (tidings/funds/refresh.py).

All steps run in one transaction: if any step fails, nothing is written except the failed
job_runs row, so a half-downloaded list can never wipe the table.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Protocol

import httpx
import psycopg

from tidings import db
from tidings.config import DATA_DIR
from tidings.earnings_job import run_analyst_trends
from tidings.fundamentals import FactsSource, sync_fundamentals
from tidings.funds.refresh import FundSource, TickerLookup, refresh_funds
from tidings.http import cached_get_text
from tidings.market.base import MarketData
from tidings.sec.edgar import Edgar
from tidings.store import PgStore
from tidings.universe.securities import build_universe, parse_sec_tickers
from tidings.universe.sp500 import MIN_MEMBERS, SP500_URL, parse_sp500

log = logging.getLogger(__name__)

# If the new list is much shorter than what is active now, something went wrong upstream
# (a truncated download, a changed format). Stop instead of deactivating thousands of rows.
MIN_KEEP_FRACTION = 0.8

WIKI_CACHE = DATA_DIR / "cache" / "wiki" / "sp500.html"
WIKI_USER_AGENT = "Tidings-worker/0.1 (weekly S&P 500 list refresh)"


class SyncSources(Protocol):
    """Where the sync job gets its inputs. Tests pass saved fixtures instead."""

    def sec_tickers(self, now: datetime) -> dict[str, Any]: ...

    def sp500_html(self, now: datetime) -> str: ...


class LiveSources:
    """The real SEC and Wikipedia downloads, each cached on disk for about a day."""

    def __init__(
        self,
        edgar: Edgar,
        wiki_client: httpx.Client,
        *,
        wiki_cache: Path = WIKI_CACHE,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._edgar = edgar
        self._wiki = wiki_client
        self._wiki_cache = wiki_cache
        self._sleep = sleep

    def sec_tickers(self, now: datetime) -> dict[str, Any]:
        return self._edgar.company_tickers_exchange(now)

    def sp500_html(self, now: datetime) -> str:
        return cached_get_text(
            self._wiki,
            SP500_URL,
            self._wiki_cache,
            max_age=timedelta(hours=20),
            now=now,
            sleep=self._sleep,
        )


class SyncError(RuntimeError):
    """The inputs failed a sanity check; nothing was changed."""


def sync_steps(
    conn: psycopg.Connection[Any], sources: SyncSources, now: datetime
) -> dict[str, Any]:
    """The work of the job, inside the caller's transaction. Returns stats for job_runs."""
    sec_rows = parse_sec_tickers(sources.sec_tickers(now))
    members = parse_sp500(sources.sp500_html(now))
    if len(members) < MIN_MEMBERS:
        raise SyncError(f"S&P 500 list has only {len(members)} rows (expected {MIN_MEMBERS}+)")

    universe = build_universe(sec_rows, members)
    active_now = db.active_security_count(conn)
    if len(universe) < MIN_KEEP_FRACTION * active_now:
        raise SyncError(f"New list has {len(universe)} securities but {active_now} are active now")

    stats: dict[str, Any] = {
        "sec_rows": len(sec_rows),
        "sp500_members": len(members),
        "securities": len(universe),
    }
    stats |= db.sync_securities(conn, universe)
    stats |= db.delete_old_rows(conn, now)
    return stats


def run_sync(
    conn: psycopg.Connection[Any],
    sources: SyncSources,
    now: datetime,
    market: MarketData | None = None,
    facts: FactsSource | None = None,
    funds: FundSource | None = None,
    figi: TickerLookup | None = None,
) -> dict[str, Any]:
    """Run the job as one transaction, logged in job_runs. With a market data provider, it
    also writes the month's analyst trend events for watched stocks; with an SEC client, the
    yearly SEC numbers of watched companies; with `funds`, the check-up's fund data."""

    def work() -> dict[str, Any]:
        stats = sync_steps(conn, sources, now)
        if market is not None:
            stats |= run_analyst_trends(PgStore(conn), market, now)
        if facts is not None:
            stats |= sync_fundamentals(conn, facts, PgStore(conn).watched(), now)
        if funds is not None:
            stats |= refresh_funds(conn, funds, figi, now)
        return stats

    stats = db.run_job(conn, "sync", now, work)
    log.info("sync finished: %s", stats)
    return stats
