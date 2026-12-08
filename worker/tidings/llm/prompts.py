"""Prompts, word for word from SPEC 9.4, plus how sources are numbered.

The version name is stored with every summary (events.llm_meta.prompt_version), so a change
to a prompt gets a new name (PRICE_WHY_V2) instead of silently changing old results.
"""

from __future__ import annotations

PRICE_WHY_V1 = "PRICE_WHY_V1"
FILING_SUMMARY_V1 = "FILING_SUMMARY_V1"
RISK_FACTORS_V1 = "RISK_FACTORS_V1"

NO_NEWS = "No clear news explains this move yet."

PRICE_WHY_TEMPLATE = (
    "You explain stock moves to busy investors. {name} ({symbol}) is {direction} {pct}% today."
    " Below are numbered news headlines from the last 36 hours. If one or more clearly"
    " explains the move, write one sentence under 25 words naming the cause, and list the"
    " headline numbers you used. If none clearly explains it, return the text"
    f' "{NO_NEWS}" and an empty list. Use only the headlines. No predictions,'
    " no advice, no words like soared or plunged. Return JSON with fields text and"
    " source_ids."
)

FILING_SUMMARY_TEMPLATE = (
    "Summarize this SEC filing for an investor in at most 2 sentences and 45 words. Say what"
    " happened and include any number that matters: dollar amounts, dates, names of"
    " executives. The filing is split into numbered paragraphs. Use only those paragraphs."
    " No opinions and no predictions. Return JSON with fields text and source_ids, where"
    " source_ids are the paragraph numbers you used."
)

# Phase 10. Not in SPEC 9.4; written in the same style as the filing summary.
RISK_FACTORS_TEMPLATE = (
    "Below are numbered paragraphs that changed in the risk factors section of a company's"
    " new SEC filing, compared with its previous filing. Each starts with Added or Removed."
    " In at most 2 sentences and 45 words, say which risks were added or removed. Use only"
    " these paragraphs. No opinions, no predictions and no judgment of how serious a risk is."
    " Return JSON with fields text and source_ids, where source_ids are the paragraph numbers"
    " you used."
)


def numbered(sources: list[str]) -> str:
    """'[1] first\\n[2] second'. Numbers start at 1, matching source_ids."""
    return "\n".join(f"[{i}] {s}" for i, s in enumerate(sources, start=1))


def price_why_prompt(name: str, symbol: str, direction: str, pct: str, headlines: list[str]) -> str:
    head = PRICE_WHY_TEMPLATE.format(name=name, symbol=symbol, direction=direction, pct=pct)
    body = numbered(headlines) if headlines else "(no headlines)"
    return f"{head}\n\nHeadlines:\n{body}"


def filing_summary_prompt(form: str, company: str, paragraphs: list[str]) -> str:
    return f"{FILING_SUMMARY_TEMPLATE}\n\nForm {form} from {company}.\n\n{numbered(paragraphs)}"


def risk_factors_prompt(form: str, company: str, paragraphs: list[str]) -> str:
    return f"{RISK_FACTORS_TEMPLATE}\n\nForm {form} from {company}.\n\n{numbered(paragraphs)}"
