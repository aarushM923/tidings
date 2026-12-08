"""`python -m tidings backtest`: fetch what is missing, run the backtest, write the report.

Steps:
1. The universe: current S&P 500 members minus Financials and Real Estate, read from the
   `securities` table once and saved to worker/data/backtest/universe.csv.
2. Prices: daily raw and adjusted closes since 2010 from Tiingo, one Parquet file per stock
   (gate H8). Already-saved stocks are skipped, so a run cut short by the rate limit
   resumes. `--offline` uses only what is on disk.
3. Fundamentals: SEC company facts (cached for 20 days).
4. The T-bill rate from FRED.
5. Run the published rules and the two robustness checks; write reports/backtest.md and
   reports/backtest.svg; store the run in `backtest_runs`.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from tidings.ideas import backtest, report
from tidings.ideas.data import (
    BENCHMARK,
    Member,
    load_prices,
    month_ends,
    monthly_risk_free,
    parse_dtb3,
)
from tidings.ideas.xbrl import CompanyFacts

log = logging.getLogger(__name__)

REPORTS_DIR = Path(__file__).resolve().parents[3] / "reports"


def build_inputs(
    members: list[Member], price_dir: Path, facts: dict[str, CompanyFacts], dtb3_text: str
) -> backtest.Inputs:
    symbols = [m.symbol for m in members]
    close, adj = load_prices(price_dir, [*symbols, BENCHMARK])
    if BENCHMARK not in adj.columns:
        raise RuntimeError(f"No {BENCHMARK} prices on disk; fetch them first")
    monthly_close, monthly_adj = month_ends(close), month_ends(adj)
    stocks = [s for s in symbols if s in monthly_adj.columns]
    missing = len(symbols) - len(stocks)
    if missing:
        log.warning(
            "%d of %d stocks have no prices on disk and are left out", missing, len(symbols)
        )
    months = pd.DatetimeIndex(monthly_adj.index)
    return backtest.Inputs(
        monthly_close=monthly_close[stocks],
        monthly_adj=monthly_adj[stocks],
        benchmark=monthly_adj[BENCHMARK],
        risk_free=monthly_risk_free(parse_dtb3(dtb3_text), months),
        sectors={m.symbol: m.sector for m in members},
        facts=facts,
        universe=stocks,
    )


@dataclass(frozen=True)
class Outcome:
    results: list[backtest.Result]
    markdown: str
    svg: str


def run_all(inputs: backtest.Inputs) -> Outcome:
    # The last month-end may be today, before its close is final; it is still a month-end
    # row only once the next month has begun, so every row is complete here.
    results = []
    for variant in backtest.VARIANTS:
        months = backtest.run(inputs, variant)
        results.append(backtest.evaluate(variant, months))
        log.info("%s: %d months", variant.name, len(months))
    return Outcome(
        results, report.render(results, len(inputs.universe)), report.chart_svg(results[0])
    )


def write_reports(outcome: Outcome, directory: Path = REPORTS_DIR) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / report.CHART_NAME).write_text(outcome.svg)
    path = directory / "backtest.md"
    path.write_text(outcome.markdown)
    return path


def run_record(outcome: Outcome) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    """What goes in `backtest_runs`: the rules, the metrics, and every month's holdings."""
    base = outcome.results[0]
    params = {
        "registered": "2026-12-05",
        "variants": [
            {"name": r.variant.name, "size": r.variant.size, "cap": r.variant.cap}
            for r in outcome.results
        ],
        "holdout_start": "2020-01-01",
        "cost_per_side": 0.001,
    }
    metrics = {
        r.variant.name: {
            "full": r.full.as_dict(),
            "design": r.design.as_dict(),
            "holdout": r.holdout.as_dict() if r.holdout else None,
        }
        for r in outcome.results
    }
    monthly = [
        {
            "month": f"{m.month:%Y-%m-%d}",
            "holdings": list(m.holdings),
            "net": round(m.net, 6),
            "spy": round(m.benchmark, 6),
            "rf": round(m.risk_free, 6),
            "turnover": round(m.turnover, 4),
        }
        for m in base.months
    ]
    return params, metrics, monthly


def save_run(conn: Any, outcome: Outcome, now: datetime) -> None:
    params, metrics, monthly = run_record(outcome)
    conn.execute(
        """
        insert into public.backtest_runs (run_at, params, metrics, monthly)
        values (%s, %s, %s, %s)
        """,
        (now, json.dumps(params), json.dumps(metrics), json.dumps(monthly)),
    )
