"""8-K and 6-K events (SPEC 9.1).

The tier and title come from the filing's items (tiers.py). The summary comes from the LLM
(llm/summarize.py); when the LLM fails twice, the fallback below is used instead, for example
"Filed an 8-K covering Item 5.02 (officer or director change)."
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from tidings.clock import to_ny
from tidings.events.model import EventDraft, Source
from tidings.events.tiers import (
    EXHIBITS_ONLY,
    ITEM_LABELS,
    OFFICER_CHANGE,
    filing_tier,
    lead_item,
    top_roles_named,
)
from tidings.sec.filing_text import ITEM_RE
from tidings.sec.submissions import FilingRef

GENERIC_6K = {"", "6-K", "FORM 6-K", "6K"}


def section_text(paras: list[str], item: str) -> str:
    """The paragraphs under one Item heading, up to the next Item heading."""
    out, inside = [], False
    for p in paras:
        m = ITEM_RE.match(p)
        if m:
            inside = m.group(1) == item
            continue
        if inside:
            out.append(p)
    return " ".join(out)


def filed_label(at: datetime) -> str:
    """'Dec 7, 5:15 PM' in New York time."""
    ny = to_ny(at)
    hour = ny.strftime("%I").lstrip("0")
    return f"{ny:%b} {ny.day}, {hour}:{ny:%M} {ny:%p}"


def join_words(words: list[str]) -> str:
    """'CEO', 'CEO and CFO', 'CEO, CFO and President'."""
    if len(words) <= 2:
        return " and ".join(words)
    return ", ".join(words[:-1]) + " and " + words[-1]


def _label(item: str) -> str:
    return ITEM_LABELS.get(item, "other")


def _cap(text: str) -> str:
    """First letter upper case, so a label can start a title."""
    return text[:1].upper() + text[1:]


def _sentence_case(text: str) -> str:
    text = " ".join(text.split())
    return text[:1].upper() + text[1:].lower() if text.isupper() else text


def describe_8k(ref: FilingRef, paras: list[str]) -> tuple[int, str, str]:
    """(tier, title, fallback summary) for an 8-K."""
    items = [i for i in ref.items if i != EXHIBITS_ONLY]
    officer_text = section_text(paras, OFFICER_CHANGE)
    tier = filing_tier(items, officer_text)
    lead = lead_item(items, officer_text)
    if lead is None:
        return 3, "Filed exhibits to an earlier report", "Filed an 8-K with exhibits only."
    # Titles name what happened; the form name stays in the summary and the sources, so
    # rows don't start with "8-K:".
    if lead == OFFICER_CHANGE and tier == 1:
        roles = top_roles_named(officer_text)
        title = f"Change involving the {join_words(roles)}"
    elif _label(lead) == "other":
        title = "New 8-K filing"
    else:
        title = _cap(_label(lead))
    listed = join_words([f"Item {i} ({_label(i)})" for i in items])
    return tier, title, f"Filed an 8-K covering {listed}."


def describe_6k(ref: FilingRef) -> tuple[int, str, str]:
    """(tier, title, fallback summary) for a 6-K. Always tier 2."""
    desc = ref.description.strip()
    if desc.upper() in GENERIC_6K:
        return 2, "Report to investors", "Filed a 6-K report to investors."
    text = _sentence_case(desc)
    return 2, _cap(text), f'Filed a 6-K report titled "{text}".'


def build_filing_event(
    ref: FilingRef,
    symbol: str,
    paras: list[str],
    summary: str | None,
    llm_meta: dict[str, Any] | None,
) -> EventDraft:
    """The filing_8k or filing_6k event. `summary` is the checked LLM summary, or None to use
    the fallback text."""
    if ref.form == "6-K":
        tier, title, fallback = describe_6k(ref)
        kind = "filing_6k"
        numbers = [("Form", "6-K")]
    else:
        tier, title, fallback = describe_8k(ref, paras)
        kind = "filing_8k"
        items = [i for i in ref.items if i != EXHIBITS_ONLY]
        numbers = [("Form", "8-K")]
        numbers += [("Item", f"{i} {_label(i)}") for i in items]
    numbers.append(("Filed", filed_label(ref.filed_at)))
    return EventDraft(
        symbol=symbol,
        kind=kind,
        tier=tier,
        occurred_at=ref.filed_at,
        title=title,
        summary=summary or fallback,
        dedupe_key=f"{kind}:{ref.accession}",
        sources=[Source(f"SEC EDGAR ({ref.form})", ref.index_url)],
        numbers=numbers,
        extra={"accession": ref.accession, "items": list(ref.items)},
        llm_meta=llm_meta,
    )
