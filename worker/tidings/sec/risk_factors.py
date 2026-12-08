"""Risk factor changes (SPEC 9.1, Phase 10): Item 1A of a new 10-K or 10-Q against the
company's previous filing of the same form, compared paragraph by paragraph.

How it works:
1. `risk_paragraphs` turns the filing into paragraphs and keeps the Item 1A section. The
   heading appears twice, once in the contents and once above the text, so the longest
   stretch between an "Item 1A" heading and the next Item heading is the real one.
2. `compare` cuts each paragraph into overlapping five-word phrases ("shingles"). A new
   paragraph counts as added when fewer than half of its phrases appear anywhere in the old
   section; an old paragraph counts as removed when fewer than half of its phrases appear
   anywhere in the new one. Comparing against the whole section, not paragraph against
   paragraph, means a paragraph split in two by a page break, merged with its neighbour,
   or lightly edited (a year updated, a clause added) is not reported as a change.
3. Short lines (under 40 characters: "Risk Factors", "General Risks", page numbers) are
   ignored, so a moved heading is not a change.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from tidings.sec.filing_text import html_to_paragraphs

# "Item 1A." or "ITEM 1A - RISK FACTORS", at the start of a paragraph.
ITEM_1A_RE = re.compile(r"^item\s*1a\b", re.IGNORECASE)
# The next section: 1B (unresolved staff comments), 1C (cybersecurity), 2, 3 ...
NEXT_ITEM_RE = re.compile(r"^item\s*(1[bc]|[2-9])\b", re.IGNORECASE)
# Running page headers and footers: "Apple Inc. | 2025 Form 10-K | 12".
PAGE_FOOTER_RE = re.compile(r"form 10-[kq]\s*\|\s*\d{1,3}$|^\d{1,3}\s*\|", re.IGNORECASE)

MIN_CHARS = 40  # shorter lines are headings or page furniture
SHINGLE_WORDS = 5  # phrase length for the comparison
NEW_BELOW = 0.5  # a paragraph with less than this share of its phrases elsewhere is a change
MAX_PARAGRAPHS = 30  # at most this many changed paragraphs go to the summary


def risk_paragraphs(html: str) -> list[str]:
    """The paragraphs of Item 1A, without its heading. Empty if there is none."""
    paras = [
        p for p in html_to_paragraphs(html, drop_repeats=False) if not PAGE_FOOTER_RE.search(p)
    ]
    best: list[str] = []
    for i, p in enumerate(paras):
        if not ITEM_1A_RE.match(p):
            continue
        end = next(
            (j for j in range(i + 1, len(paras)) if NEXT_ITEM_RE.match(paras[j])), len(paras)
        )
        section = paras[i + 1 : end]
        if sum(map(len, section)) > sum(map(len, best)):
            best = section
    return best


def _words(text: str) -> list[str]:
    text = text.replace("\u2019", "'").replace("\u2018", "'").lower()
    return re.findall(r"[a-z0-9']+", text)


def shingles(text: str) -> set[tuple[str, ...]]:
    """Every run of five words in a row. A paragraph shorter than that is one shingle."""
    w = _words(text)
    if len(w) <= SHINGLE_WORDS:
        return {tuple(w)}
    return {tuple(w[i : i + SHINGLE_WORDS]) for i in range(len(w) - SHINGLE_WORDS + 1)}


def share_found(paragraph: str, section: set[tuple[str, ...]]) -> float:
    own = shingles(paragraph)
    return len(own & section) / len(own) if own else 1.0


@dataclass(frozen=True)
class RiskDiff:
    added: list[str]
    removed: list[str]
    kept: int  # new paragraphs that were already there, maybe with small edits

    @property
    def changed(self) -> bool:
        return bool(self.added or self.removed)


def compare(old: list[str], new: list[str]) -> RiskDiff:
    old_c = [p for p in old if len(p) >= MIN_CHARS]
    new_c = [p for p in new if len(p) >= MIN_CHARS]
    old_all: set[tuple[str, ...]] = set().union(*(shingles(p) for p in old_c))
    new_all: set[tuple[str, ...]] = set().union(*(shingles(p) for p in new_c))
    added = [p for p in new_c if share_found(p, old_all) < NEW_BELOW]
    removed = [p for p in old_c if share_found(p, new_all) < NEW_BELOW]
    return RiskDiff(added, removed, len(new_c) - len(added))


def summary_sources(diff: RiskDiff, max_chars: int = 1500) -> list[str]:
    """Numbered sources for the summary: "Added: ..." and "Removed: ...", each cut short so
    a long section stays a reasonable size."""
    out = [f"Added: {p[:max_chars]}" for p in diff.added]
    out += [f"Removed: {p[:max_chars]}" for p in diff.removed]
    return out[:MAX_PARAGRAPHS]
