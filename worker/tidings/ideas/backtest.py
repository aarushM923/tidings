"""The Ideas backtest (SPEC 11.4): rebuild the portfolio at every month-end from January 2012
and record what it earned the following month, after trading costs.

Pre-registered on 2026-12-05: the factors and rules in factors.py and portfolio.py, the
design period 2012 to 2019, the holdout from 2020, and the two robustness checks (a top-20
portfolio, and the top 10 with no sector cap). Nothing here is tuned on results.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import numpy as np
import pandas as pd

from tidings.ideas.factors import factor_table
from tidings.ideas.portfolio import COST_PER_SIDE, drift, equal_weights, pick, turnover
from tidings.ideas.stats import Summary, summarize
from tidings.ideas.xbrl import CompanyFacts

FIRST_RETURN_MONTH = pd.Timestamp(2012, 1, 1)
HOLDOUT_START = pd.Timestamp(2020, 1, 1)


@dataclass(frozen=True)
class Variant:
    name: str
    size: int
    cap: int | None


BASE = Variant("Top 10, at most 2 per sector", 10, 2)
# Robustness (pre-registered). 20 stocks with 2 per sector would need 10 sectors and the
# universe has 9, so the top-20 check keeps the same share per sector: at most 4 (DECISIONS).
VARIANTS = (
    BASE,
    Variant("Top 20, at most 4 per sector", 20, 4),
    Variant("Top 10, no sector cap", 10, None),
)


@dataclass
class Inputs:
    """Month-end data. Every frame has one row per month-end and one column per stock."""

    monthly_close: pd.DataFrame  # raw closes, for market cap
    monthly_adj: pd.DataFrame  # adjusted closes, for returns
    benchmark: pd.Series  # SPY adjusted closes at the same month-ends
    risk_free: pd.Series  # monthly T-bill return earned over the next month
    sectors: dict[str, str]
    facts: dict[str, CompanyFacts]
    universe: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Month:
    formed: pd.Timestamp  # the month-end the portfolio was picked
    month: pd.Timestamp  # the month-end the return is measured to
    holdings: tuple[str, ...]
    gross: float
    cost: float
    net: float
    benchmark: float
    risk_free: float
    turnover: float  # one-way: half the sum of absolute weight changes
    scored: int = 0  # stocks with all three factors that month (the rest cannot be picked)


def run(inputs: Inputs, variant: Variant = BASE, last: pd.Timestamp | None = None) -> list[Month]:
    months = inputs.monthly_adj.index
    out: list[Month] = []
    held: dict[str, float] = {}  # weights at the end of the previous month, after drift
    for i in range(len(months) - 1):
        t, nxt = months[i], months[i + 1]
        if nxt < FIRST_RETURN_MONTH or (last is not None and nxt > last):
            continue
        table = factor_table(
            t, inputs.universe, inputs.facts, inputs.monthly_close, inputs.monthly_adj
        )
        chosen = pick(table["composite"], inputs.sectors, variant.size, variant.cap)
        weights = equal_weights(chosen)
        traded = turnover(held, weights)
        cost = COST_PER_SIDE * traded
        returns = _returns(inputs.monthly_adj, t, nxt, chosen)
        # A stock with no price at the next month-end (rare: a merger) is dropped and the
        # rest are reweighted; its absence is visible in `holdings`.
        live = {s: w for s, w in weights.items() if s in returns}
        total = sum(live.values())
        gross = sum(w / total * returns[s] for s, w in live.items()) if total else 0.0
        net = (1 - cost) * (1 + gross) - 1  # the cost is paid out of the money invested
        held = drift({s: w / total for s, w in live.items()}, returns) if total else {}
        out.append(
            Month(
                formed=t,
                month=nxt,
                holdings=tuple(chosen),
                gross=gross,
                cost=cost,
                net=net,
                benchmark=float(inputs.benchmark.loc[nxt] / inputs.benchmark.loc[t] - 1),
                risk_free=float(inputs.risk_free.loc[t]),
                turnover=traded / 2,
                scored=int(table["composite"].notna().sum()),
            )
        )
    return out


def _returns(
    adj: pd.DataFrame, t: pd.Timestamp, nxt: pd.Timestamp, symbols: list[str]
) -> dict[str, float]:
    """Each stock's return from month-end t to the next, from adjusted closes."""
    cols = [s for s in symbols if s in adj.columns]
    pair = adj[cols].loc[[t, nxt]].to_numpy(dtype=float)  # two rows: t and the next month-end
    out = {}
    for j, s in enumerate(cols):
        a, b = pair[0, j], pair[1, j]
        if not (np.isnan(a) or np.isnan(b)) and a > 0:
            out[s] = float(b / a - 1)
    return out


@dataclass(frozen=True)
class Result:
    variant: Variant
    months: list[Month]
    full: Summary
    design: Summary
    holdout: Summary | None


def evaluate(variant: Variant, months: list[Month]) -> Result:
    def stretch(ms: list[Month]) -> Summary:
        return summarize(
            np.array([m.net for m in ms]),
            np.array([m.benchmark for m in ms]),
            np.array([m.risk_free for m in ms]),
            np.array([m.turnover for m in ms]),
        )

    design = [m for m in months if m.month < HOLDOUT_START]
    holdout = [m for m in months if m.month >= HOLDOUT_START]
    return Result(
        variant,
        months,
        stretch(months),
        stretch(design),
        stretch(holdout) if len(holdout) > 2 else None,
    )


def growth(returns: list[float], start: float = 1.0) -> list[float]:
    """The value of `start` invested, after each month's return."""
    out, v = [], start
    for r in returns:
        v *= 1 + r
        out.append(v)
    return out


def as_of(months: list[Month]) -> date | None:
    return months[-1].month.date() if months else None
