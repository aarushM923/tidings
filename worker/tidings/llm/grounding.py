"""The grounding check (SPEC 9.4): an LLM answer is used only if it is true to its sources.

1. source_ids is non-empty and every id exists in the input. The one exception is the exact
   no-news sentence, which may cite nothing.
2. Every number in the text (plain numbers, percents, dollar amounts) appears in a cited
   source or in the structured facts passed in (for a price move: the percent and prices).
3. The text is within its word limit, and follows the copy rules (SPEC 12.4): no banned
   words, no exclamation marks, no em dashes.

"$13 billion" in the text matches "$13,000,000,000" or "$13 billion" in a source, so the
model may shorten big numbers. Rounding is not allowed: "6%" does not match "6.2%".
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel, ValidationError

# A number that is not part of a name. "Q1", "8-K" and "10b5-1" are labels, not amounts, so a
# number glued to a letter (or to "letter-digit-") on either side is skipped.
# Groups: 1 whole part, 2 decimals, 3 short scale ("$4.5M"), 4 scale word ("$4.5 million").
NUMBER_RE = re.compile(
    r"(?<![A-Za-z0-9.])(?<![A-Za-z0-9]-)\$?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?"
    r"(?:([KMBT])\b|(?![0-9A-Za-z]|-[A-Za-z])\s*%?(?:\s*(trillion|billion|million|thousand)\b)?)",
    re.IGNORECASE,
)
SCALES = {
    "thousand": Decimal(10) ** 3,
    "million": Decimal(10) ** 6,
    "billion": Decimal(10) ** 9,
    "trillion": Decimal(10) ** 12,
    "k": Decimal(10) ** 3,
    "m": Decimal(10) ** 6,
    "b": Decimal(10) ** 9,
    "t": Decimal(10) ** 12,
}
# SPEC 9.4 bans dramatic verbs; SPEC 12.4 bans these words in anything a user reads.
BANNED_WORDS = (
    "soared", "soars", "plunged", "plunges", "skyrocketed", "tanked", "crashed",
    "smart", "insights", "unlock", "supercharge", "seamless", "game-changer", "crucial",
    "delve", "enhance", "foster", "leverage", "empower", "vibrant", "robust",
)  # fmt: skip
BANNED_RE = re.compile(r"\b(" + "|".join(re.escape(w) for w in BANNED_WORDS) + r")\b", re.I)


class Answer(BaseModel):
    text: str
    source_ids: list[int]


@dataclass(frozen=True)
class Rules:
    max_words: int
    allow_empty_for: str | None = None  # the exact sentence that may cite nothing


class GroundingError(ValueError):
    pass


class TooLongError(GroundingError):
    """Over the word limit. Kept apart so the retry can ask for a clear margin."""


def _scale(m: re.Match[str]) -> Decimal | None:
    """The multiplier for "M" or "million" after a number, or None when there is none."""
    word = m.group(3) or m.group(4)
    return SCALES[word.lower()] if word else None


def numbers_in(text: str) -> set[Decimal]:
    """Every number in the text, with big-number words applied: "$13 billion" gives both 13
    and 13,000,000,000, so either form in a source can back it."""
    found: set[Decimal] = set()
    for m in NUMBER_RE.finditer(text):
        try:
            value = Decimal(m.group(1).replace(",", "") + (m.group(2) or ""))
        except InvalidOperation:
            continue
        found.add(value.normalize())
        scale = _scale(m)
        if scale is not None:
            found.add((value * scale).normalize())
    return found


def _text_numbers(text: str) -> list[tuple[Decimal, Decimal | None]]:
    """Numbers in the answer as (as written, with its scale word applied or None)."""
    out = []
    for m in NUMBER_RE.finditer(text):
        value = Decimal(m.group(1).replace(",", "") + (m.group(2) or "")).normalize()
        scale = _scale(m)
        scaled = (value * scale).normalize() if scale is not None else None
        out.append((value, scaled))
    return out


def parse_answer(raw: str) -> Answer:
    try:
        return Answer.model_validate_json(raw)
    except ValidationError as e:
        raise GroundingError(f"The answer was not valid JSON with text and source_ids: {e}") from e


def check(answer: Answer, sources: list[str], facts: list[str], rules: Rules) -> None:
    """Raise GroundingError with a plain reason when the answer fails any rule."""
    text = answer.text.strip()
    if not text:
        raise GroundingError("The text is empty.")

    exempt = rules.allow_empty_for is not None and text == rules.allow_empty_for
    if not answer.source_ids and not exempt:
        raise GroundingError("source_ids is empty; cite the numbered sources you used.")
    missing = [i for i in answer.source_ids if not 1 <= i <= len(sources)]
    if missing:
        raise GroundingError(f"source_ids {missing} do not exist; use 1 to {len(sources)}.")

    allowed: set[Decimal] = set()
    for i in answer.source_ids:
        allowed |= numbers_in(sources[i - 1])
    for fact in facts:
        allowed |= numbers_in(fact)
    for value, scaled in _text_numbers(text):
        if value not in allowed and (scaled is None or scaled not in allowed):
            raise GroundingError(f"The number {value} is not in the cited sources.")

    words = len(text.split())
    if words > rules.max_words:
        raise TooLongError(f"The text has {words} words; the limit is {rules.max_words}.")
    if banned := BANNED_RE.search(text):
        raise GroundingError(f"Do not use the word {banned.group(0)!r}.")
    if "!" in text or "—" in text:
        raise GroundingError("Do not use exclamation marks or em dashes.")
