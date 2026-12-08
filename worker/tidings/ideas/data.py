"""Inputs for the Ideas model and backtest, kept on disk under worker/data/backtest/.

- prices/<SYMBOL>.parquet: daily raw and adjusted closes from Tiingo since 2010 (SPEC 8,
  H8). 15 years of ~400 stocks is too big for Supabase's free storage, so it stays local.
- SEC company facts: cached by the SEC client under worker/data/cache/sec/companyfacts/.
- dtb3.csv: the 3-month Treasury bill rate from FRED (no key needed for the CSV download).
- universe.csv: the stocks in the model and their GICS sectors, saved once so a rerun
  uses the same list.

Fetching is resumable: a symbol already on disk is not fetched again, so a run stopped by
a rate limit carries on where it left off.
"""

from __future__ import annotations

import csv
import io
import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Protocol

import httpx
import pandas as pd

from tidings.config import DATA_DIR
from tidings.ideas.xbrl import CompanyFacts, parse_companyfacts
from tidings.market.tiingo import DailyBar

log = logging.getLogger(__name__)

BACKTEST_DIR = DATA_DIR / "backtest"
PRICE_START = date(2010, 1, 1)  # 2 years before the sample, for 12-month momentum
EXCLUDED_SECTORS = frozenset({"Financials", "Real Estate"})  # SPEC 11.2
BENCHMARK = "SPY"
FRED_DTB3 = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3"


@dataclass(frozen=True)
class Member:
    symbol: str
    cik: str
    sector: str


class BarSource(Protocol):
    def daily_bars(self, symbol: str, start: date, end: date) -> list[DailyBar]: ...


class FactSource(Protocol):
    def companyfacts(self, cik: str, now: datetime) -> dict[str, Any]: ...


def model_universe(rows: Sequence[tuple[str, str | None, str | None]]) -> list[Member]:
    """S&P 500 members minus Financials and Real Estate (SPEC 11.2). Rows are
    (symbol, cik, sector) for current members; ones without a CIK or sector are dropped."""
    return sorted(
        (Member(s, c, sec) for s, c, sec in rows if c and sec and sec not in EXCLUDED_SECTORS),
        key=lambda m: m.symbol,
    )


def save_universe(members: list[Member], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["symbol", "cik", "sector"])
        w.writerows((m.symbol, m.cik, m.sector) for m in members)


def read_universe(path: Path) -> list[Member]:
    with path.open() as f:
        return [Member(r["symbol"], r["cik"], r["sector"]) for r in csv.DictReader(f)]


def price_file(directory: Path, symbol: str) -> Path:
    return directory / "prices" / f"{symbol}.parquet"


def fetch_prices(
    source: BarSource, symbols: list[str], directory: Path, end: date, *, refresh: bool = False
) -> int:
    """Download every symbol not yet on disk. Returns how many were fetched."""
    fetched = 0
    for symbol in symbols:
        path = price_file(directory, symbol)
        if path.exists() and not refresh:
            continue
        bars = source.daily_bars(symbol, PRICE_START, end)
        frame = pd.DataFrame(
            {
                "date": [pd.Timestamp(b.day) for b in bars],
                "close": [b.close for b in bars],
                "adj_close": [b.adj_close for b in bars],
            }
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_parquet(path, index=False)
        fetched += 1
        log.info("prices for %s: %d days", symbol, len(bars))
    return fetched


def update_prices(source: BarSource, symbols: list[str], directory: Path, end: date) -> int:
    """Add the days since each file's last date (a full fetch for new symbols)."""
    calls = 0
    for symbol in symbols:
        path = price_file(directory, symbol)
        if not path.exists():
            calls += fetch_prices(source, [symbol], directory, end)
            continue
        old = pd.read_parquet(path)
        last = pd.Timestamp(old["date"].max()).date()
        if last >= end:
            continue
        bars = [b for b in source.daily_bars(symbol, last, end) if b.day > last]
        calls += 1
        if not bars:
            continue
        new = pd.DataFrame(
            {
                "date": [pd.Timestamp(b.day) for b in bars],
                "close": [b.close for b in bars],
                "adj_close": [b.adj_close for b in bars],
            }
        )
        # Adjusted closes are re-based after every dividend, so a full refetch would differ
        # slightly from appending; appending keeps returns right within each file.
        pd.concat([old, new], ignore_index=True).to_parquet(path, index=False)
    return calls


def load_prices(directory: Path, symbols: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Daily raw closes and adjusted closes, one column per symbol (missing ones skipped)."""
    close, adj = {}, {}
    for symbol in symbols:
        path = price_file(directory, symbol)
        if not path.exists():
            continue
        frame = pd.read_parquet(path).set_index("date")
        close[symbol] = frame["close"]
        adj[symbol] = frame["adj_close"]
    return pd.DataFrame(close).sort_index(), pd.DataFrame(adj).sort_index()


def month_ends(daily: pd.DataFrame) -> pd.DataFrame:
    """The last trading day's row of each month, indexed by that day."""
    if daily.empty:
        return daily
    index = pd.DatetimeIndex(daily.index)
    # True on the last row of each calendar month.
    last = pd.Series(index.to_period("M"), index=index)
    keep = (last != last.shift(-1)).to_numpy()
    return daily.iloc[keep.nonzero()[0]]


def load_facts(source: FactSource, members: list[Member], now: datetime) -> dict[str, CompanyFacts]:
    out = {}
    for m in members:
        try:
            out[m.symbol] = parse_companyfacts(source.companyfacts(m.cik, now))
        except httpx.HTTPStatusError as exc:
            log.warning("no company facts for %s (HTTP %s)", m.symbol, exc.response.status_code)
    return out


def parse_dtb3(text: str) -> pd.Series:
    """FRED's CSV: a date column and DTB3 in percent; holidays are "." and are skipped."""
    rows = csv.reader(io.StringIO(text))
    next(rows, None)  # header
    days, values = [], []
    for row in rows:
        if len(row) < 2 or row[1] in ("", "."):
            continue
        days.append(pd.Timestamp(row[0]))
        values.append(float(row[1]))
    return pd.Series(values, index=pd.DatetimeIndex(days), name="DTB3")


def monthly_risk_free(dtb3: pd.Series, months: pd.DatetimeIndex) -> pd.Series:
    """The monthly risk-free return earned over the month after each month-end: the T-bill
    rate known on that day (the last one published on or before it) divided by 12."""
    known = dtb3.sort_index().reindex(dtb3.index.union(months)).ffill()
    return (known.loc[months] / 100 / 12).rename("rf")


def fetch_dtb3(
    client: httpx.Client, path: Path, get: Callable[..., httpx.Response] | None = None
) -> str:
    response = (get or client.get)(FRED_DTB3)
    response.raise_for_status()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(response.text)
    return response.text
