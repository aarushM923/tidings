"""Portfolio rules (SPEC 11.3): the top 10 by composite score, at most 2 per GICS sector,
equal weight, formed at the close of each month's last trading day and held one month.
Trading cost: 10 basis points per side, charged on turnover.
"""

from __future__ import annotations

from collections import Counter

import pandas as pd

SIZE = 10
SECTOR_CAP = 2
COST_PER_SIDE = 0.0010  # 10 basis points


def pick(
    scores: pd.Series, sectors: dict[str, str], size: int = SIZE, cap: int | None = SECTOR_CAP
) -> list[str]:
    """Walk down the ranking and take each stock unless its sector already has `cap`.
    Ties in the score are broken by ticker so a rerun picks the same stocks."""
    ranked = scores.dropna().reset_index()
    ranked.columns = ["symbol", "score"]
    ranked = ranked.sort_values(["score", "symbol"], ascending=[False, True])
    chosen: list[str] = []
    per_sector: Counter[str] = Counter()
    for symbol in ranked["symbol"]:
        sector = sectors.get(symbol, "Unknown")
        if cap is not None and per_sector[sector] >= cap:
            continue
        chosen.append(symbol)
        per_sector[sector] += 1
        if len(chosen) == size:
            break
    return chosen


def turnover(old: dict[str, float], new: dict[str, float]) -> float:
    """Sum of absolute weight changes: buying 10% of one stock and selling 10% of another is
    0.2. Starting from cash, it is 1.0."""
    names = set(old) | set(new)
    return sum(abs(new.get(s, 0.0) - old.get(s, 0.0)) for s in names)


def drift(weights: dict[str, float], returns: dict[str, float]) -> dict[str, float]:
    """Weights at the end of a month, after each holding moved by its own return."""
    grown = {s: w * (1 + returns.get(s, 0.0)) for s, w in weights.items()}
    total = sum(grown.values())
    return {s: g / total for s, g in grown.items()} if total else {}


def equal_weights(symbols: list[str]) -> dict[str, float]:
    return {s: 1 / len(symbols) for s in symbols} if symbols else {}
