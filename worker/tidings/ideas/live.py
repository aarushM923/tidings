"""The two live Ideas jobs (SPEC 9.5, 11.5).

- `ideas`, first Monday of the month at 6:00 New York time: score every stock at the last
  month-end, publish the top 10 with their evidence cards. `--dry-run` stores them as a dry
  run, visible only to the user ids in settings.ideas_preview_users.
- `scoreboard`, trading days at 17:30: set entry prices (the close on the publication day),
  retire last month's picks at the new publication's close, and rebuild the index of the
  portfolio against SPY.

Neither reads anything about users (SPEC 11.6).
"""

from __future__ import annotations

import itertools
import logging
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any, Protocol

import pandas as pd

from tidings.clock import MONDAY, due_slot, to_ny
from tidings.events.analyst import counts
from tidings.ideas import data
from tidings.ideas.evidence import Context, RiskInputs, high_52w, percentile, volatility
from tidings.ideas.factors import factor_table
from tidings.ideas.portfolio import pick
from tidings.ideas.publish import publish
from tidings.ideas.scoreboard import index_series
from tidings.ideas.store import PgIdeasStore, publications
from tidings.ideas.xbrl import ASSETS, LIABILITIES, CompanyFacts
from tidings.llm.client import LLM
from tidings.market.base import EarningsRow, Recommendation
from tidings.sec.form4 import parse_form4
from tidings.sec.submissions import FilingRef

log = logging.getLogger(__name__)

IDEAS_SLOTS = (time(6, 0),)
SCOREBOARD_SLOTS = (time(17, 30),)


def ideas_due(now: datetime) -> bool:
    """6:00 New York time on the first Monday of the month."""
    return due_slot(now, IDEAS_SLOTS, MONDAY) is not None and to_ny(now).day <= 7


class Market(Protocol):
    def recommendations(self, symbol: str) -> list[Recommendation]: ...
    def earnings_calendar(
        self, start: date, end: date, symbol: str | None = None
    ) -> list[EarningsRow]: ...


class Filings(Protocol):
    def submissions(self, cik: str, now: datetime) -> list[FilingRef]: ...
    def document(self, ref: FilingRef, name: str, now: datetime) -> str: ...


def insider_buys(sec: Filings, cik: str, now: datetime, days: int = 90) -> int:
    """Form 4s filed in the last 90 days that include an open-market purchase (code P)."""
    since = now - timedelta(days=days)
    refs = [r for r in sec.submissions(cik, now) if r.form == "4" and r.filed_at >= since]
    found = 0
    for ref in refs[:60]:  # a busy company files dozens; 60 covers 90 days for nearly all
        form = parse_form4(sec.document(ref, ref.form4_xml_name, now))
        found += any(t.code == "P" for t in form.trades)
    return found


def context_for(symbol: str, cik: str, market: Market, sec: Filings, now: datetime) -> Context:
    day = to_ny(now).date()
    analysts = None
    recs = sorted(market.recommendations(symbol), key=lambda r: r.period)
    if recs:
        analysts = counts(recs[-1])
    rows = market.earnings_calendar(day, day + timedelta(days=120), symbol)
    upcoming = sorted(r.report_date for r in rows if r.symbol == symbol and r.report_date >= day)
    try:
        buys: int | None = insider_buys(sec, cik, now)
    except Exception:  # one company's odd filing must not stop the publication
        log.warning("insider purchases for %s could not be read", symbol)
        buys = None
    return Context(analysts, buys, upcoming[0] if upcoming else None)


def last_close(daily: pd.DataFrame, symbol: str, day: date) -> float | None:
    if symbol not in daily.columns:
        return None
    s = daily[symbol].loc[: pd.Timestamp(day)].dropna()
    return float(s.iloc[-1]) if not s.empty else None


@dataclass(frozen=True)
class IdeasRun:
    month: date
    as_of: date
    picks: list[str]
    stored: int


def run_ideas(
    store: PgIdeasStore,
    members: list[data.Member],
    price_dir: Path,
    facts: dict[str, CompanyFacts],
    market: Market,
    sec: Filings,
    llm: LLM | None,
    now: datetime,
    dry_run: bool,
) -> IdeasRun:
    day = to_ny(now).date()
    month = day.replace(day=1)
    symbols = [m.symbol for m in members]
    close, adj = data.load_prices(price_dir, symbols)
    if adj.empty:
        raise RuntimeError("No price history on disk; run the backtest data fetch first (gate H8)")
    monthly_close, monthly_adj = data.month_ends(close), data.month_ends(adj)
    ends = [t for t in monthly_adj.index if t.date() < month]
    if not ends:
        raise RuntimeError("No month-end before this month in the price history")
    t = ends[-1]
    universe = [s for s in symbols if s in monthly_adj.columns]
    table = factor_table(t, universe, facts, monthly_close, monthly_adj)
    sectors = {m.symbol: m.sector for m in members}
    chosen = pick(table["composite"], sectors)
    ciks = {m.symbol: m.cik for m in members}

    vols = pd.Series({s: volatility(adj[s], t.date()) for s in universe}, dtype=float)
    risk_inputs: dict[str, RiskInputs] = {}
    contexts: dict[str, Context] = {}
    for s in chosen:
        contexts[s] = context_for(s, ciks[s], market, sec, now)
        cf = facts.get(s)
        v = vols.get(s)
        risk_inputs[s] = RiskInputs(
            volatility_percentile=None
            if v is None or pd.isna(v)
            else percentile(float(v), vols.drop(s)),
            close=last_close(close, s, day),
            high_52w=high_52w(close[s], day) if s in close.columns else None,
            next_earnings=contexts[s].next_earnings,
            liabilities=cf.latest_instant(LIABILITIES, day) if cf else None,
            assets=cf.latest_instant(ASSETS, day) if cf else None,
        )
    entry = {s: last_close(close, s, day) or 0.0 for s in chosen}
    rows = publish(
        month=month,
        published_on=day,
        as_of=t.date(),
        table=table,
        names=store.names(chosen),
        sectors=sectors,
        entry_prices=entry,
        risk_inputs=risk_inputs,
        contexts=contexts,
        llm=llm,
    )
    store.save_scores(t.date(), table)
    stored = store.save_picks(rows, dry_run)
    return IdeasRun(month, t.date(), [r.symbol for r in rows], stored)


def run_scoreboard(store: PgIdeasStore, benchmark: str = data.BENCHMARK) -> dict[str, Any]:
    picks = store.picks()
    if not picks:
        return {"picks": 0}
    pubs = publications(picks)
    symbols = sorted({p.symbol for p in picks} | {benchmark})
    closes = store.closes(symbols, pubs[0].published_on)
    if closes.empty or benchmark not in closes.columns:
        return {"waiting_for_closes": 1}
    # Closes as plain {day: {symbol: price}} so every lookup is a simple float.
    by_day: dict[date, dict[str, float]] = {
        pd.Timestamp(str(d)).date(): {str(k): float(v) for k, v in row.items() if pd.notna(v)}
        for d, row in closes.to_dict(orient="index").items()
    }
    # Entry price: the close on the publication day, once it is known.
    for p in picks:
        price = by_day.get(p.published_on, {}).get(p.symbol)
        if price is not None:
            store.set_entry(p.published_on, p.symbol, price)
    # Last month's picks end at the next publication day's close.
    month_of = {p.published_on: p.month for p in picks}
    for prev, nxt in itertools.pairwise(pubs):
        row = by_day.get(nxt.published_on)
        if row:
            exits = {s: row[s] for s in prev.symbols if s in row}
            store.retire(month_of[prev.published_on], nxt.published_on, exits)
    index = index_series(pubs, closes, benchmark)
    return {"days": store.save_index(index)}


def utc_now() -> datetime:
    return datetime.now(UTC)
