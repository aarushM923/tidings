"""Insider trades from Form 4 (SPEC 9.1).

- insider_buy: open-market purchases (code P) totalling $100,000 or more. Tier 2, or tier 1
  when the total is $1,000,000 or more or the buyer is the CEO or CFO.
- insider_sell: open-market sales (code S) totalling $1,000,000 or more. Tier 3. The text
  says when the sale was under a 10b5-1 plan, which sets sale dates in advance.

Smaller trades make no event. One Form 4 can hold both a purchase and a sale; each side is
its own event. Insiders are described by role, not by name.
"""

from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal

from tidings.events.fmt import big_money, money, shares
from tidings.events.model import EventDraft, Source
from tidings.sec.form4 import Form4

BUY_MIN = Decimal(100_000)
BUY_TIER1 = Decimal(1_000_000)
SELL_MIN = Decimal(1_000_000)

_CEO = re.compile(r"\b(ceo|chief executive)\b", re.IGNORECASE)
_CFO = re.compile(r"\b(cfo|chief financial)\b", re.IGNORECASE)


def role(f: Form4) -> str:
    """CEO, CFO, executive, director, 10% owner or insider."""
    if f.is_officer and _CEO.search(f.officer_title):
        return "CEO"
    if f.is_officer and _CFO.search(f.officer_title):
        return "CFO"
    if f.is_officer:
        return "executive"
    if f.is_director:
        return "director"
    if f.is_ten_percent:
        return "10% owner"
    return "insider"


def _article(word: str) -> str:
    return "An" if word[:1].lower() in "aeiou" else "A"


def title_subject(r: str) -> str:
    """'The CEO', 'A director', 'An executive'."""
    return f"The {r}" if r in ("CEO", "CFO") else f"{_article(r)} {r}"


def text_subject(r: str, company: str) -> str:
    """ "Intel's CEO", "A JPMorgan Chase director", "An Amazon executive"."""
    if r in ("CEO", "CFO"):
        return f"{company}'s {r}"
    if r == "10% owner":
        return f"A 10% owner of {company}"
    return f"{_article(company)} {company} {r}"


def totals(f: Form4, code: str) -> tuple[Decimal, Decimal]:
    """(shares, dollars) over the rows with this transaction code. Rows without a price
    count toward shares but not dollars."""
    rows = [t for t in f.trades if t.code == code]
    n = sum((t.shares for t in rows), Decimal(0))
    value = sum((t.shares * t.price for t in rows if t.price is not None), Decimal(0))
    return n, value


def build_insider_events(
    f: Form4, company: str, accession: str, filed_at: datetime, filing_url: str
) -> list[EventDraft]:
    out: list[EventDraft] = []
    r = role(f)
    for code, side, kind in (("P", "buy", "insider_buy"), ("S", "sell", "insider_sell")):
        n, value = totals(f, code)
        if n == 0 or value == 0:
            continue
        if side == "buy":
            if value < BUY_MIN:
                continue
            tier = 1 if value >= BUY_TIER1 or r in ("CEO", "CFO") else 2
        else:
            if value < SELL_MIN:
                continue
            tier = 3
        avg = value / n
        verb = "bought" if side == "buy" else "sold"
        plan = side == "sell" and f.plan_10b5_1
        title = f"{title_subject(r)} {verb} {big_money(value)} of shares"
        if plan:
            title += " under a 10b5-1 plan"
        summary = (
            f"{text_subject(r, company)} {verb} {shares(n)} shares at an average of {money(avg)}"
        )
        if plan:
            summary += " under a 10b5-1 plan, which sets the sale dates in advance."
        else:
            summary += " on the open market."
        numbers = [
            ("Form", "4"),
            ("Role", r if r in ("CEO", "CFO") else r.capitalize()),
            ("Shares", shares(n)),
            ("Average price", money(avg)),
            ("Total", money(value)),
        ]
        if side == "sell":
            numbers.append(("Planned sale (10b5-1)", "Yes" if plan else "No"))
        out.append(
            EventDraft(
                symbol=f.symbol,
                kind=kind,
                tier=tier,
                occurred_at=filed_at,
                title=title,
                summary=summary,
                dedupe_key=f"{kind}:{accession}",
                sources=[Source("SEC EDGAR (Form 4)", filing_url)],
                numbers=numbers,
                extra={
                    "role": r,
                    "officer_title": f.officer_title,
                    "side": side,
                    "shares": str(n),
                    "value": str(value),
                    "plan_10b5_1": plan,
                    "accession": accession,
                },
            )
        )
    return out
