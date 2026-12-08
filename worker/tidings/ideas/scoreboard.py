"""The live scoreboard (SPEC 11.5): every published pick's price return against SPY.

- A pick's entry price is the close on its publication day.
- The portfolio holds equal amounts of the month's picks. Its index starts at 100 on the
  first publication day; each month's picks carry on from where the last month ended.
- SPY's index starts at 100 on the same day and follows SPY's price.
- A pick that drops out keeps its final return, measured to the close of the next
  publication day.
Price returns only (no dividends), as the spec says.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd


@dataclass(frozen=True)
class Publication:
    published_on: date
    symbols: tuple[str, ...]


def index_series(
    pubs: list[Publication], closes: pd.DataFrame, benchmark: str = "SPY"
) -> pd.DataFrame:
    """Daily portfolio and SPY index values from the first publication day.

    `closes` has one row per trading day and one column per symbol (picks and SPY). A
    missing close (a holiday for one listing, a late quote) carries the last one forward."""
    pubs = sorted(pubs, key=lambda p: p.published_on)
    if not pubs:
        return pd.DataFrame(columns=["portfolio", "spy"])
    filled = closes.sort_index().ffill()
    days = filled.loc[pd.Timestamp(pubs[0].published_on) :].index
    spy0 = float(filled.loc[days[0], benchmark])
    out = []
    level = 100.0  # the portfolio index at the start of the current publication
    current: Publication | None = None
    entry: dict[str, float] = {}
    for day in days:
        starting = [p for p in pubs if pd.Timestamp(p.published_on) == day]
        if starting:
            # The old picks end at today's close (their value is the level so far); the new
            # ones start at today's close, so the index does not jump.
            if current is not None:
                level = _value(level, entry, filled.loc[day])
            current = starting[0]
            entry = {s: float(filled.loc[day, s]) for s in current.symbols if s in filled.columns}
        value = _value(level, entry, filled.loc[day])
        out.append(
            {
                "date": day.date(),
                "portfolio": value,
                "spy": 100 * float(filled.loc[day, benchmark]) / spy0,
            }
        )
    return pd.DataFrame(out).set_index("date")


def _value(level: float, entry: dict[str, float], today: pd.Series) -> float:
    parts = [float(today[s]) / e for s, e in entry.items() if e > 0 and pd.notna(today[s])]
    return level * sum(parts) / len(parts) if parts else level


def pick_return(entry: float, last: float) -> float:
    return last / entry - 1
