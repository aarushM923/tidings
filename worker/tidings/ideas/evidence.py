"""The evidence card for each idea (SPEC 11.5), built only from stored numbers.

- Rank and composite score.
- Each factor in plain words with its percentile: "Earns $0.42 of gross profit per $1 of
  assets, more than 84% of companies in the list."
- Context that is not part of the score: analyst counts, insider buys in the last 90 days,
  next earnings date.
- Risks, by rule: 1-year volatility in the top fifth, price 25% or more below its 52-week
  high, earnings within 14 days, liabilities over 70% of assets.

The card's JSON matches the app's `Idea` type (app/src/types.ts).
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any

import pandas as pd

from tidings.events.fmt import MINUS


def percentile(value: float, others: pd.Series) -> int:
    """The share of the other stocks with a lower value, in whole percent, rounded down:
    "more than N% of companies in the list"."""
    rest = others.dropna()
    if rest.empty:
        return 0
    return math.floor(100 * float((rest < value).sum()) / len(rest))


def _month(d: date) -> str:
    return f"{d:%b} {d.year}"


def factor_lines(symbol: str, table: pd.DataFrame, t: date) -> list[dict[str, Any]]:
    """The three factor lines, in the order quality, value, momentum."""

    def num(col: str) -> float:
        return float(table[col].to_dict()[symbol])

    others = table.drop(index=symbol)
    q, v, m = num("quality"), num("value"), num("momentum")
    pq = percentile(q, others["quality"])
    pv = percentile(v, others["value"])
    pm = percentile(m, others["momentum"])
    start = (pd.Timestamp(t) - pd.DateOffset(months=12)).date()
    end = (pd.Timestamp(t) - pd.DateOffset(months=1)).date()
    went = "rose" if m >= 0 else "fell"
    move = (
        f"Price {went} {abs(m) * 100:.0f}% from {_month(start)} to {_month(end)}, a better "
        f"trend than {pm}%"
    )
    return [
        {
            "name": "Quality",
            "text": f"Earns ${q:.2f} of gross profit per $1 of assets, more than {pq}% of "
            "companies in the list.",
            "percentile": pq,
        },
        {
            "name": "Value",
            "text": f"Earns {v * 100:.1f} cents of profit per $1 of market value, more than "
            f"{pv}% of companies in the list.".replace("-", MINUS),
            "percentile": pv,
        },
        {
            "name": "Momentum",
            "text": f"{move} of companies in the list.",
            "percentile": pm,
        },
    ]


STRENGTHS = {
    "Quality": "high profit on its assets",
    "Value": "a low price for its earnings",
    "Momentum": "a strong 12-month price trend",
}


def reason(lines: list[dict[str, Any]]) -> str:
    """One line from the factors in the top quarter (75th percentile or more), strongest
    first; when none is, "Above average on all three"."""
    strong = sorted(
        (ln for ln in lines if ln["percentile"] >= 75), key=lambda ln: -ln["percentile"]
    )
    if not strong:
        return "Above average on profit, price and price trend combined"
    words = [STRENGTHS[ln["name"]] for ln in strong[:2]]
    text = " and ".join(words)
    return text[0].upper() + text[1:]


@dataclass(frozen=True)
class RiskInputs:
    volatility_percentile: int | None  # 1-year daily volatility, against the list
    close: float | None
    high_52w: float | None
    next_earnings: date | None
    liabilities: float | None
    assets: float | None


def risks(r: RiskInputs, published_on: date) -> list[str]:
    out = []
    if r.volatility_percentile is not None and r.volatility_percentile >= 80:
        out.append("Price swings more than most stocks")
    if r.close and r.high_52w and r.close <= 0.75 * r.high_52w:
        out.append("Price 25% or more below its 52-week high")
    if r.next_earnings and 0 <= (r.next_earnings - published_on).days <= 14:
        out.append("Earnings within 14 days")
    if r.liabilities and r.assets and r.liabilities / r.assets > 0.70:
        out.append("Liabilities over 70% of assets")
    return out


@dataclass(frozen=True)
class Context:
    analysts: tuple[int, int, int] | None  # buy, hold, sell this month
    insider_buys_90d: int | None  # open-market purchases filed in the last 90 days
    next_earnings: date | None


def context_lines(c: Context, published_on: date) -> list[str]:
    out = []
    if c.analysts:
        b, h, s = c.analysts
        out.append(f"Analyst ratings: {b} buy, {h} hold, {s} sell")
    if c.insider_buys_90d is not None:
        n = c.insider_buys_90d
        out.append(
            "No insider purchases in the last 90 days"
            if n == 0
            else f"{n} insider purchase{'s' if n != 1 else ''} in the last 90 days"
        )
    if c.next_earnings:
        same_year = c.next_earnings.year == published_on.year
        when = f"{c.next_earnings:%b} {c.next_earnings.day}" + (
            "" if same_year else f", {c.next_earnings.year}"
        )
        out.append(f"Next earnings {when}")
    return out


def volatility(adj_daily: pd.Series, t: date) -> float | None:
    """Standard deviation of the last 252 daily returns up to t, times the square root of
    252 (a year of trading days)."""
    s = adj_daily.loc[: pd.Timestamp(t)].dropna().tail(253)
    if len(s) < 200:
        return None
    return float(s.pct_change().dropna().std(ddof=1) * math.sqrt(252))


def high_52w(close_daily: pd.Series, t: date) -> float | None:
    s = close_daily.loc[pd.Timestamp(t) - pd.DateOffset(weeks=52) : pd.Timestamp(t)].dropna()
    return float(s.max()) if not s.empty else None


@dataclass
class Card:
    rank: int
    symbol: str
    name: str
    sector: str
    composite: float
    reason: str
    factors: list[dict[str, Any]]
    context: list[str]
    risks: list[str]
    summary: str = ""
    numbers: list[str] = field(default_factory=list)  # every fact the summary may use

    def as_evidence(self) -> dict[str, Any]:
        return asdict(self)
