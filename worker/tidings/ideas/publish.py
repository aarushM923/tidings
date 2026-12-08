"""Monthly publication of the ideas (SPEC 11.5, 11.6).

`publish` takes only market data: the month's factor table, company names and sectors,
prices, risk inputs and context. It has no parameter through which a user's watchlist,
activity or any personal data could reach it, so the ideas are the same for every reader
(SPEC 11.6). A test checks its parameters and that this module never names a user table.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import date
from typing import Any

import pandas as pd

from tidings.ideas.evidence import (
    Card,
    Context,
    RiskInputs,
    context_lines,
    factor_lines,
    reason,
    risks,
)
from tidings.ideas.portfolio import pick
from tidings.llm.client import LLM
from tidings.llm.grounding import Rules
from tidings.llm.prompts import numbered
from tidings.llm.summarize import summarize

log = logging.getLogger(__name__)

IDEA_SUMMARY_V1 = "IDEA_SUMMARY_V1"
IDEA_SUMMARY_TEMPLATE = (
    "Explain to an investor in at most 2 sentences and 45 words why {name} ({symbol}) ranks"
    " {rank} of 10 in a rules-based stock list this month. Use only the numbered facts below"
    " and include at least one number from them. Describe it as an idea to research. Never"
    " write buy, sell, you should, guaranteed, or a price target. No predictions. Return JSON"
    " with fields text and source_ids, where source_ids are the fact numbers you used."
)
SUMMARY_RULES = Rules(max_words=45)
# SPEC 11.6: copy never says these. Checked on top of the usual grounding rules.
ADVICE_RE = re.compile(r"\b(buy|buying|sell|selling|you should|guaranteed?|price target)\b", re.I)


@dataclass(frozen=True)
class PickRow:
    month: date  # first day of the publication month
    published_on: date
    symbol: str
    rank: int
    entry_price: float
    composite: float
    evidence: dict[str, Any]
    explanation: str


def fallback_summary(card: Card) -> str:
    best = max(card.factors, key=lambda f: f["percentile"])
    return (
        f"{card.name} ranks {card.rank} of 10 this month with a combined score of "
        f"{card.composite:.2f}. Its strongest factor is {best['name'].lower()}, where it ranks "
        f"above {best['percentile']}% of the list."
    )


def write_summary(card: Card, llm: LLM | None) -> tuple[str, dict[str, Any]]:
    """Two sentences from the card's numbers, checked by the grounding rules (SPEC 9.4),
    with a template when the LLM fails twice or is not set up."""
    facts = [f"Rank {card.rank} of 10, combined score {card.composite:.2f}"]
    facts += [f["text"] for f in card.factors] + card.context + card.risks
    prompt = (
        IDEA_SUMMARY_TEMPLATE.format(name=card.name, symbol=card.symbol, rank=card.rank)
        + "\n\n"
        + numbered(facts)
    )
    result = summarize(
        llm,
        prompt,
        prompt_version=IDEA_SUMMARY_V1,
        sources=facts,
        facts=[],
        rules=SUMMARY_RULES,
        fallback=fallback_summary(card),
    )
    if not result.fallback and ADVICE_RE.search(result.text):
        log.warning("idea summary for %s used advice words; using the template", card.symbol)
        return fallback_summary(card), {**result.meta, "fallback": True, "error": "advice words"}
    return result.text, result.meta


def publish(
    month: date,
    published_on: date,
    as_of: date,
    table: pd.DataFrame,
    names: dict[str, str],
    sectors: dict[str, str],
    entry_prices: dict[str, float],
    risk_inputs: dict[str, RiskInputs],
    contexts: dict[str, Context],
    llm: LLM | None,
) -> list[PickRow]:
    """The month's 10 ideas from the factor table scored at `as_of` (the last month-end)."""
    chosen = pick(table["composite"], sectors)
    composite = table["composite"].to_dict()
    rows = []
    for rank, symbol in enumerate(chosen, start=1):
        lines = factor_lines(symbol, table, as_of)
        ctx = contexts.get(symbol, Context(None, None, None))
        card = Card(
            rank=rank,
            symbol=symbol,
            name=names.get(symbol, symbol),
            sector=sectors.get(symbol, ""),
            composite=round(float(composite[symbol]), 2),
            reason=reason(lines),
            factors=lines,
            context=context_lines(ctx, published_on),
            risks=risks(
                risk_inputs.get(symbol, RiskInputs(None, None, None, None, None, None)),
                published_on,
            ),
        )
        card.summary, meta = write_summary(card, llm)
        evidence = card.as_evidence()
        evidence["llm_meta"] = meta
        rows.append(
            PickRow(
                month=month,
                published_on=published_on,
                symbol=symbol,
                rank=rank,
                entry_price=entry_prices[symbol],
                composite=float(composite[symbol]),
                evidence=evidence,
                explanation=card.summary,
            )
        )
    return rows


def first_monday(year: int, month: int) -> date:
    d = date(year, month, 1)
    return d + pd.Timedelta(days=(7 - d.weekday()) % 7).to_pytimedelta()
