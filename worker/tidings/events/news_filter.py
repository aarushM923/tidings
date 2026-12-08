"""News filter (SPEC 9.3), adapted from Eshita's app.

Vendors tag sector stories to every company in the sector, so most "Apple news" is about
other companies. A headline is kept only if it names the company or its ticker:

- the short name as whole words ("Apple", "Apple's"; not "Pineapple"), or
- the ticker as a whole word when it has 3 or more letters ("AAPL"), or
- "$T" or "(T)" for tickers shorter than 3 letters, so "IT" or "ON" in an ordinary sentence
  does not count.

Then near-duplicates are dropped (Jaccard similarity of word sets >= 0.8, keeping the
earliest), and at most 5 headlines per symbol per New York day are kept.

Name matching is case-sensitive: "Target" the company, not "price target".
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable

from tidings.clock import to_ny
from tidings.market.base import NewsItem

SIMILAR = 0.8
PER_DAY = 5


def _whole(word: str) -> re.Pattern[str]:
    # Not preceded or followed by a letter or digit. An apostrophe after the name is fine,
    # so "Apple's" matches "Apple".
    return re.compile(rf"(?<![A-Za-z0-9]){re.escape(word)}(?![A-Za-z0-9])")


def names_company(headline: str, symbol: str, short_name: str) -> bool:
    if short_name and _whole(short_name).search(headline):
        return True
    if len(symbol) >= 3:
        return bool(_whole(symbol).search(headline))
    return f"${symbol}" in headline or f"({symbol})" in headline


def words(headline: str) -> frozenset[str]:
    """Lowercase words with punctuation removed."""
    return frozenset(re.sub(r"[^\w\s]", " ", headline.lower()).split())


def jaccard(a: frozenset[str], b: frozenset[str]) -> float:
    """Shared words divided by all words. 1.0 means the same set of words."""
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def dedupe(items: Iterable[NewsItem]) -> list[NewsItem]:
    """Drop a headline too similar to an earlier one. Keeps the earliest of each group."""
    kept: list[tuple[NewsItem, frozenset[str]]] = []
    for item in sorted(items, key=lambda n: n.published_at):
        w = words(item.headline)
        if all(jaccard(w, seen) < SIMILAR for _, seen in kept):
            kept.append((item, w))
    return [item for item, _ in kept]


def cap_per_day(items: Iterable[NewsItem], per_day: int = PER_DAY) -> list[NewsItem]:
    """At most `per_day` headlines per symbol per New York day, keeping the most recent ones
    (a move late in the day is more likely explained by the latest news)."""
    by_day: dict[tuple[str, object], list[NewsItem]] = defaultdict(list)
    for item in items:
        by_day[(item.symbol, to_ny(item.published_at).date())].append(item)
    out: list[NewsItem] = []
    for group in by_day.values():
        out.extend(sorted(group, key=lambda n: n.published_at)[-per_day:])
    return sorted(out, key=lambda n: n.published_at)


def filter_news(items: Iterable[NewsItem], symbol: str, short_name: str) -> list[NewsItem]:
    """The whole 9.3 filter: name match, then dedupe, then the daily cap. Oldest first."""
    named = [n for n in items if names_company(n.headline, symbol, short_name)]
    return cap_per_day(dedupe(named))
