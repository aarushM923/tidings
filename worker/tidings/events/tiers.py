"""How urgent an 8-K is, by its items (SPEC 9.1).

A filing's tier is the most urgent tier among its items (1 is most urgent). Item 9.01 only
lists exhibits and is ignored. Item 5.02 (officer or director change) is tier 1 only when its
text names the CEO, CFO or President; a director leaving the board is tier 2.

Items the spec's table does not list (for example 1.05, a cybersecurity incident, or 3.02,
an unregistered share sale) get tier 2, so they reach the daily digest instead of being lost.
"""

from __future__ import annotations

import re

ITEM_TIERS: dict[str, int] = {
    "1.03": 1,
    "2.01": 1,
    "2.05": 1,
    "3.01": 1,
    "4.02": 1,
    "1.01": 2,
    "1.02": 2,
    "2.06": 2,
    "4.01": 2,
    "8.01": 2,
    "2.02": 3,
    "2.03": 3,
    "5.03": 3,
    "5.07": 3,
    "7.01": 3,
}
OFFICER_CHANGE = "5.02"
EXHIBITS_ONLY = "9.01"
UNLISTED_TIER = 2

# Plain-English names, used in titles and in the "numbers" table.
ITEM_LABELS: dict[str, str] = {
    "1.01": "signed a material agreement",
    "1.02": "ended a material agreement",
    "1.03": "bankruptcy or receivership",
    "1.05": "cybersecurity incident",
    "2.01": "completed an acquisition or sale of assets",
    "2.02": "results of operations",
    "2.03": "new debt or obligation",
    "2.04": "debt payments sped up",
    "2.05": "restructuring or layoffs",
    "2.06": "impairment",
    "3.01": "delisting notice",
    "3.02": "unregistered share sale",
    "3.03": "change to shareholder rights",
    "4.01": "auditor change",
    "4.02": "past financial statements can no longer be relied on",
    "5.01": "change in control",
    "5.02": "officer or director change",
    "5.03": "bylaws or fiscal year change",
    "5.07": "shareholder vote results",
    "7.01": "Regulation FD disclosure",
    "8.01": "other events",
    "9.01": "exhibits",
}

# "Vice President" is not the President, so it is removed before searching.
_VICE = re.compile(r"\b(senior |executive |group )*vice[- ]presidents?\b", re.IGNORECASE)
_ROLES = {
    "CEO": re.compile(r"\b(chief executive officer|CEO)\b", re.IGNORECASE),
    "CFO": re.compile(r"\b(chief financial officer|CFO)\b", re.IGNORECASE),
    "President": re.compile(r"\bpresident\b", re.IGNORECASE),
}


def top_roles_named(text: str) -> list[str]:
    """Which of CEO, CFO and President the text mentions, in that order."""
    cleaned = _VICE.sub(" ", text)
    return [role for role, pattern in _ROLES.items() if pattern.search(cleaned)]


def item_tier(item: str, officer_text: str = "") -> int | None:
    """The tier of one item, or None for 9.01."""
    if item == EXHIBITS_ONLY:
        return None
    if item == OFFICER_CHANGE:
        return 1 if top_roles_named(officer_text) else 2
    return ITEM_TIERS.get(item, UNLISTED_TIER)


def filing_tier(items: list[str] | tuple[str, ...], officer_text: str = "") -> int:
    """The most urgent tier among the items. A filing with only 9.01 is tier 3."""
    tiers = [t for item in items if (t := item_tier(item, officer_text)) is not None]
    return min(tiers, default=3)


def lead_item(items: list[str] | tuple[str, ...], officer_text: str = "") -> str | None:
    """The item that sets the tier, used for the title. Ties go to the first listed."""
    best: tuple[int, str] | None = None
    for item in items:
        t = item_tier(item, officer_text)
        if t is not None and (best is None or t < best[0]):
            best = (t, item)
    return best[1] if best else None
