"""The risk_factors_changed event (SPEC 9.1, Phase 10), tier 2: it waits for the digest.

Which filing it is compared with:
- A 10-K with the company's previous 10-K. Both new and removed paragraphs are reported.
- A 10-Q with the latest earlier 10-K or 10-Q. Only new paragraphs are reported: many
  companies' 10-Qs list just the risks that changed and point back to earlier filings for
  the rest, so a paragraph missing from a 10-Q has not been dropped.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from tidings.clock import to_ny
from tidings.events.model import EventDraft, Source
from tidings.sec.risk_factors import RiskDiff
from tidings.sec.submissions import FilingRef

KIND = "risk_factors_changed"
TIER = 2


def previous_filing(ref: FilingRef, refs: list[FilingRef]) -> FilingRef | None:
    """The filing a new 10-K or 10-Q is compared with (see the module note)."""
    forms = {"10-K"} if ref.form == "10-K" else {"10-K", "10-Q"}
    earlier = [r for r in refs if r.form in forms and r.filed_at < ref.filed_at]
    return max(earlier, key=lambda r: r.filed_at, default=None)


def reported(ref: FilingRef, diff: RiskDiff) -> RiskDiff:
    """What is reported: a 10-Q's removed paragraphs are dropped (see the module note)."""
    if ref.form == "10-K":
        return diff
    return RiskDiff(diff.added, [], diff.kept)


def day_label(at: datetime) -> str:
    """'Nov 3, 2026' in New York time."""
    ny = to_ny(at)
    return f"{ny:%b} {ny.day}, {ny.year}"


def count(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def title(diff: RiskDiff) -> str:
    """'Risk factors changed: 24 new paragraphs, 2 removed'."""
    parts = [f"{count(len(diff.added), 'new paragraph')}"] if diff.added else []
    if diff.removed:
        parts.append(
            f"{len(diff.removed)} removed"
            if parts
            else count(len(diff.removed), "paragraph") + " removed"
        )
    return "Risk factors changed: " + ", ".join(parts)


def fallback_summary(ref: FilingRef, previous: FilingRef, diff: RiskDiff) -> str:
    """Used when the LLM is off or its summary fails the checks. Only counts and dates."""
    changes = []
    if diff.added:
        changes.append(f"{count(len(diff.added), 'new paragraph')}")
    if diff.removed:
        changes.append(f"{len(diff.removed)} removed")
    return (
        f"The risk factors section of the {ref.form} filed {day_label(ref.filed_at)} has "
        f"{' and '.join(changes)}, compared with the {previous.form} filed "
        f"{day_label(previous.filed_at)}."
    )


def build_risk_event(
    ref: FilingRef,
    previous: FilingRef,
    symbol: str,
    diff: RiskDiff,
    summary: str | None,
    llm_meta: dict[str, Any] | None,
) -> EventDraft:
    numbers = [("Form", ref.form), ("New paragraphs", str(len(diff.added)))]
    if ref.form == "10-K":
        numbers.append(("Removed paragraphs", str(len(diff.removed))))
    numbers.append(("Compared with", f"{previous.form} filed {day_label(previous.filed_at)}"))
    return EventDraft(
        symbol=symbol,
        kind=KIND,
        tier=TIER,
        occurred_at=ref.filed_at,
        title=title(diff),
        summary=summary or fallback_summary(ref, previous, diff),
        dedupe_key=f"{KIND}:{ref.accession}",
        sources=[
            Source(f"SEC EDGAR ({ref.form})", ref.index_url),
            Source(f"Previous {previous.form}", previous.index_url),
        ],
        numbers=numbers,
        extra={
            "accession": ref.accession,
            "previous_accession": previous.accession,
            "added": len(diff.added),
            "removed": len(diff.removed),
        },
        llm_meta=llm_meta,
    )
