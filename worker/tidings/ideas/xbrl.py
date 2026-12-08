"""Point-in-time fundamentals from SEC XBRL company facts (SPEC 11.3).

SEC's companyfacts file lists every number a company has reported in its filings, each with
the period it covers (start and end) and the date the filing was made (`filed`). The model
may only use what was public at the time, so every lookup takes a date t and ignores facts
filed after it.

Trailing 12 months (TTM) of an income-statement number = the sum of the last 4 quarters.
Companies do not file a 10-Q for their fourth quarter; the 10-K reports the whole year. So
Q4 = the fiscal year minus Q1, Q2 and Q3.

A number whose period ended more than 15 months before t counts as missing.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

# Concepts the model reads. Where a concept has two names, the first wins when both report
# the same period. Companies moved from `Revenues` to the ASC 606 name in 2018, so both are
# needed for one continuous revenue series (DECISIONS, Phase 7).
GROSS_PROFIT = ("GrossProfit",)
REVENUE = ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax")
COST_OF_REVENUE = ("CostOfRevenue", "CostOfGoodsAndServicesSold")
NET_INCOME = ("NetIncomeLoss",)
ASSETS = ("Assets",)
LIABILITIES = ("Liabilities",)
SHARES = ("EntityCommonStockSharesOutstanding",)  # in the dei taxonomy

STALE_AFTER = timedelta(days=457)  # 15 months, counted as 15 * 30.4 days
QUARTER_DAYS = range(75, 106)  # a quarter's length in days (end minus start)
YEAR_DAYS = range(340, 391)  # a fiscal year, 52 or 53 weeks
NEXT_QUARTER_DAYS = range(75, 106)  # gap between two consecutive quarter ends


@dataclass(frozen=True)
class Fact:
    concept: str
    start: date | None  # None for balance-sheet numbers, which are as of a single date
    end: date
    value: float
    filed: date
    form: str
    accession: str
    fiscal_period: str | None = None

    @property
    def days(self) -> int:
        return (self.end - self.start).days if self.start else 0


@dataclass
class CompanyFacts:
    cik: str
    facts: dict[str, list[Fact]] = field(default_factory=dict)  # concept -> facts

    def known(self, concepts: tuple[str, ...], t: date) -> list[Fact]:
        """Facts for these concepts filed on or before t. For each period, the latest filing
        wins (a later 10-K can restate a number), and the first concept name wins a tie."""
        best: dict[tuple[date | None, date], tuple[tuple[int, date], Fact]] = {}
        for rank, concept in enumerate(concepts):
            for f in self.facts.get(concept, []):
                if f.filed > t:
                    continue  # not public yet at t
                key = (f.start, f.end)
                score = (-rank, f.filed)  # earlier concept name first, then the newest filing
                if key not in best or score > best[key][0]:
                    best[key] = (score, f)
        return [f for _, f in best.values()]

    def latest_instant(self, concepts: tuple[str, ...], t: date) -> float | None:
        """A balance-sheet number (assets, shares): the one with the latest period end known
        at t, or None if that is more than 15 months old."""
        facts = [f for f in self.known(concepts, t) if f.start is None]
        if not facts:
            return None
        newest = max(facts, key=lambda f: (f.end, f.filed))
        return None if t - newest.end > STALE_AFTER else newest.value

    def quarters(self, concepts: tuple[str, ...], t: date) -> dict[date, float]:
        """Three-month values known at t, keyed by quarter end, with Q4s derived from the
        fiscal year."""
        facts = self.known(concepts, t)
        quarters = {f.end: (f.start, f.value) for f in facts if f.days in QUARTER_DAYS}
        for year in (f for f in facts if f.days in YEAR_DAYS):
            assert year.start is not None
            if year.end in quarters:
                continue
            inside = sorted(
                (end, start, v)
                for end, (start, v) in quarters.items()
                if start is not None and start >= year.start - timedelta(days=7) and end < year.end
            )
            if len(inside) != 3:
                continue  # cannot derive Q4 without exactly Q1, Q2 and Q3
            q4 = year.value - sum(v for _, _, v in inside)
            quarters[year.end] = (inside[-1][0] + timedelta(days=1), q4)
        return {end: v for end, (_, v) in quarters.items()}

    def ttm(self, concepts: tuple[str, ...], t: date) -> float | None:
        """Sum of the last 4 consecutive quarters known at t, or None."""
        q = self.quarters(concepts, t)
        ends = sorted(q)[-4:]
        if len(ends) < 4 or t - ends[-1] > STALE_AFTER:
            return None
        for a, b in itertools.pairwise(ends):
            if (b - a).days not in NEXT_QUARTER_DAYS:
                return None  # a quarter is missing in between
        return sum(q[e] for e in ends)

    def gross_profit_ttm(self, t: date) -> float | None:
        """GrossProfit, or revenue minus cost of revenue when GrossProfit is missing."""
        direct = self.ttm(GROSS_PROFIT, t)
        if direct is not None:
            return direct
        revenue, cost = self.ttm(REVENUE, t), self.ttm(COST_OF_REVENUE, t)
        return None if revenue is None or cost is None else revenue - cost


def parse_companyfacts(data: dict[str, Any]) -> CompanyFacts:
    """Read SEC's companyfacts JSON, keeping only the concepts the model uses."""
    wanted = {
        "us-gaap": set(
            GROSS_PROFIT + REVENUE + COST_OF_REVENUE + NET_INCOME + ASSETS + LIABILITIES
        ),
        "dei": set(SHARES),
    }
    cik = str(data.get("cik", "")).zfill(10)
    out = CompanyFacts(cik)
    for taxonomy, names in wanted.items():
        for concept, body in (data.get("facts", {}).get(taxonomy) or {}).items():
            if concept not in names:
                continue
            unit = "shares" if taxonomy == "dei" else "USD"
            rows = (body.get("units") or {}).get(unit) or []
            facts = []
            for r in rows:
                try:
                    facts.append(
                        Fact(
                            concept=concept,
                            start=date.fromisoformat(r["start"]) if r.get("start") else None,
                            end=date.fromisoformat(r["end"]),
                            value=float(r["val"]),
                            filed=date.fromisoformat(r["filed"]),
                            form=str(r.get("form", "")),
                            accession=str(r.get("accn", "")),
                            fiscal_period=r.get("fp"),
                        )
                    )
                except (KeyError, ValueError, TypeError):
                    continue  # a malformed row is skipped, not fatal
            out.facts[concept] = facts
    return out
