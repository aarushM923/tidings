"""The monthly LLM cap's arithmetic (SPEC 16) and the yearly SEC numbers kept for the ask
function. Expected values are worked out by hand."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from tidings.fundamentals import yearly_rows
from tidings.ideas.xbrl import Fact
from tidings.llm.budget import cost


def test_cost_by_hand() -> None:
    # 2,000 input tokens at $0.10 a million plus 100 output tokens at $0.50 a million:
    # 0.0002 + 0.00005 = $0.00025.
    assert cost("claude-haiku-5-5", 2000, 100) == Decimal("0.00025")
    # The $20 cap is about 80 million input tokens on that model.
    assert cost("claude-haiku-5-5", 200_000_000, 0) == Decimal(20)


def test_an_unknown_model_is_priced_high() -> None:
    assert cost("some-new-model", 1_000_000, 0) == Decimal(5)


def fact(concept: str, end: str, value: float, filed: str, *, start: str | None = "auto",
         form: str = "10-K", fp: str = "FY", acc: str = "a") -> Fact:  # fmt: skip
    e = date.fromisoformat(end)
    # "auto": a 52-week fiscal year ending on `end`.
    s = (
        e - timedelta(days=364)
        if start == "auto"
        else (date.fromisoformat(start) if start else None)
    )
    return Fact(concept, s, e, value, date.fromisoformat(filed), form, acc, fp)


REV = "RevenueFromContractWithCustomerExcludingAssessedTax"


def test_yearly_rows_keep_the_first_report_of_each_year() -> None:
    facts = {
        REV: [
            fact(REV, "2024-09-28", 391.0, "2024-11-01", acc="k24"),
            fact(REV, "2025-09-27", 416.0, "2025-10-31", acc="k25"),
            # The 2025 10-K repeats 2024 as a comparison: skipped, the 2024 filing wins.
            fact(REV, "2024-09-28", 391.0, "2025-10-31", acc="k25"),
            fact(REV, "2023-09-30", 383.0, "2023-11-03", acc="k23"),
            fact(REV, "2022-09-24", 394.0, "2022-10-28", acc="k22"),  # 4th year: dropped
            # A quarter from a 10-Q: not yearly.
            fact(REV, "2025-06-28", 94.0, "2025-08-01", start="2025-03-30", form="10-Q", fp="Q3"),
        ],
        "Revenues": [fact("Revenues", "2025-09-27", 999.0, "2025-10-31")],  # second name
        "Assets": [fact("Assets", "2025-09-27", 360.0, "2025-10-31", start=None, acc="k25")],
    }
    rows = yearly_rows("0000320193", facts)
    revenue = [
        (r.period_end.year, r.value, r.accession, r.concept) for r in rows if "Revenue" in r.concept
    ]
    # "Revenues" comes first in the list of names, so it wins for 2025, the only year it has.
    assert revenue == [
        (2025, 999.0, "a", "Revenues"),
        (2024, 391.0, "k24", REV),
        (2023, 383.0, "k23", REV),
    ]
    assets = [(r.concept, r.period_start, r.value) for r in rows if r.concept == "Assets"]
    assert assets == [("Assets", None, 360.0)]
