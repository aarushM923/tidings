"""Yearly SEC numbers for watched companies, stored in `fundamentals` (SPEC 7) during the
Sunday sync. The ask function reads them to answer questions like "what was revenue last
year?" (Phase 10).

For each company: revenue, gross profit, net income, total assets and total liabilities for
its last 3 fiscal years, each from the 10-K (or 20-F) that first reported it. A later 10-K
repeats earlier years as comparisons; those copies are skipped.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Protocol

import psycopg

from tidings.ideas.xbrl import (
    ASSETS,
    GROSS_PROFIT,
    LIABILITIES,
    NET_INCOME,
    REVENUE,
    YEAR_DAYS,
    Fact,
    parse_companyfacts,
)
from tidings.store import Watched

YEARS = 3
ANNUAL_FORMS = ("10-K", "20-F")
# Each line of the stored table, in order. Revenue has two concept names (the second is the
# ASC 606 name most companies switched to in 2018); the first one found for a year is kept.
LINES: tuple[tuple[str, ...], ...] = (REVENUE, GROSS_PROFIT, NET_INCOME, ASSETS, LIABILITIES)


class FactsSource(Protocol):
    def companyfacts(self, cik: str, now: datetime) -> dict[str, Any]: ...


@dataclass(frozen=True)
class Row:
    cik: str
    concept: str
    period_start: date | None
    period_end: date
    value: float
    form: str
    filed_at: date
    accession: str


def _yearly(f: Fact) -> bool:
    """A full fiscal year (or a balance at a year end) from an annual report."""
    if f.form not in ANNUAL_FORMS or f.fiscal_period != "FY":
        return False
    return f.start is None or f.days in YEAR_DAYS


def yearly_rows(cik: str, facts: dict[str, list[Fact]]) -> list[Row]:
    out: list[Row] = []
    for concepts in LINES:
        chosen: dict[date, Fact] = {}  # period end -> the first filing that reported it
        for concept in concepts:
            firsts: dict[date, Fact] = {}
            for f in facts.get(concept, []):
                if _yearly(f) and (f.end not in firsts or f.filed < firsts[f.end].filed):
                    firsts[f.end] = f
            for end, f in firsts.items():
                chosen.setdefault(end, f)  # an earlier concept name wins for the same year
        for end in sorted(chosen, reverse=True)[:YEARS]:
            f = chosen[end]
            out.append(Row(cik, f.concept, f.start, f.end, f.value, f.form, f.filed, f.accession))
    return out


def save(conn: psycopg.Connection[Any], rows: list[Row]) -> int:
    added = 0
    for r in rows:
        cur = conn.execute(
            """
            insert into public.fundamentals
              (cik, concept, period_start, period_end, fiscal_period, value, form, filed_at,
               accession)
            values (%s, %s, %s, %s, 'FY', %s, %s, %s, %s)
            on conflict (cik, concept, period_end, accession) do nothing
            """,
            (r.cik, r.concept, r.period_start, r.period_end, r.value, r.form, r.filed_at,
             r.accession),
        )  # fmt: skip
        added += cur.rowcount
    return added


def sync_fundamentals(
    conn: psycopg.Connection[Any], source: FactsSource, watched: list[Watched], now: datetime
) -> dict[str, int]:
    """Refresh the yearly numbers for every watched company with a CIK (funds have none)."""
    companies = {w.cik for w in watched if w.cik and w.kind != "etf"}
    added = 0
    for cik in sorted(companies):
        cf = parse_companyfacts(source.companyfacts(cik, now))
        added += save(conn, yearly_rows(cik, cf.facts))
    return {"fundamentals_companies": len(companies), "fundamentals_added": added}
