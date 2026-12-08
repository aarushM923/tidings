"""The three factors and the composite score (SPEC 11.3). Pre-registered on 2026-12-05.

- Quality: trailing 12-month gross profit / total assets (Novy-Marx, 2013).
- Value: trailing 12-month net income / market cap, where market cap = the close at t times
  the latest shares outstanding. This is the earnings yield (the inverse of the P/E).
- Momentum: total return from 12 months before t to 1 month before t (Jegadeesh and Titman,
  1993). Skipping the latest month avoids its short-term reversal.

Each factor is winsorized at the 1st and 99th percentile across the stocks at t, then turned
into a z-score. The composite is the average of the three z-scores, for stocks with all three.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

from tidings.ideas.xbrl import ASSETS, NET_INCOME, SHARES, CompanyFacts

FACTORS = ("quality", "value", "momentum")


def winsorize(x: pd.Series, lower: float = 1.0, upper: float = 99.0) -> pd.Series:
    """Clip values to the 1st and 99th percentile (numpy's default linear interpolation),
    so one extreme company cannot dominate the z-scores. Missing values stay missing."""
    present = x.dropna()
    if present.empty:
        return x
    lo, hi = np.percentile(present.to_numpy(dtype=float), [lower, upper])
    return x.clip(lower=lo, upper=hi)


def zscore(x: pd.Series) -> pd.Series:
    """(x - mean) / standard deviation across stocks. The standard deviation is the sample
    one (divides by n - 1), as pandas computes it."""
    sd = x.std(ddof=1)
    if not sd or np.isnan(sd):
        return x * np.nan
    return (x - x.mean()) / sd


def momentum(monthly_adj: pd.DataFrame, t: pd.Timestamp) -> pd.Series:
    """Return from the month-end 12 months before t to the month-end 1 month before t.

    `monthly_adj` has one row per month-end (adjusted closes, so dividends and splits count)
    and one column per stock."""
    i = monthly_adj.index.get_loc(t)
    assert isinstance(i, int)
    if i < 12:
        return pd.Series(np.nan, index=monthly_adj.columns)
    return monthly_adj.iloc[i - 1] / monthly_adj.iloc[i - 12] - 1


@dataclass(frozen=True)
class RawFactors:
    quality: float | None
    value: float | None


def fundamentals(facts: CompanyFacts, t: date, close: float | None) -> RawFactors:
    """Quality and value for one company at t, using only facts filed on or before t."""
    gross_profit = facts.gross_profit_ttm(t)
    assets = facts.latest_instant(ASSETS, t)
    quality = gross_profit / assets if gross_profit is not None and assets else None
    earnings = facts.ttm(NET_INCOME, t)
    shares = facts.latest_instant(SHARES, t)
    value = None
    if earnings is not None and shares and close and close > 0:
        value = earnings / (close * shares)
    return RawFactors(quality, value)


def score(raw: pd.DataFrame) -> pd.DataFrame:
    """Add z_quality, z_value, z_momentum and composite to a table with one row per stock
    and the raw columns quality, value and momentum. Stocks missing any factor get no
    composite (and are never picked)."""
    out = raw.copy()
    for f in FACTORS:
        out[f"z_{f}"] = zscore(winsorize(out[f].astype(float)))
    z = out[[f"z_{f}" for f in FACTORS]]
    out["composite"] = z.mean(axis=1).where(z.notna().all(axis=1))
    return out


def factor_table(
    t: pd.Timestamp,
    universe: list[str],
    facts: dict[str, CompanyFacts],
    monthly_close: pd.DataFrame,
    monthly_adj: pd.DataFrame,
) -> pd.DataFrame:
    """Raw factors at month-end t for every stock in the universe, then scored."""
    mom = momentum(monthly_adj, t)
    row = monthly_close.loc[[t]].to_numpy(dtype=float)[0]  # the closes at t, as plain floats
    closes = dict(zip(map(str, monthly_close.columns), row.tolist(), strict=True))
    rows = []
    for symbol in universe:
        c = closes.get(symbol, math.nan)
        close = None if math.isnan(c) else c
        cf = facts.get(symbol)
        raw = fundamentals(cf, t.date(), close) if cf else RawFactors(None, None)
        rows.append(
            {
                "symbol": symbol,
                "quality": raw.quality,
                "value": raw.value,
                "momentum": mom.get(symbol, np.nan),
            }
        )
    table = pd.DataFrame(rows).set_index("symbol")
    return score(table.astype(float))
