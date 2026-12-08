"""What a fund share class costs a year, from its prospectus (SPEC 19.3).

Mutual funds and ETFs registered on Form N-1A must tag the fee table at the front of their
prospectus with inline XBRL: numbers inside the web page carry hidden labels. A 485BPOS is
the filing that makes a new or updated prospectus effective. Tags checked on real filings
in December 2026 (taxonomy "oef", the SEC's open-end fund taxonomy):

- `oef:ExpensesOverAssets`: total annual fund operating expenses (the gross ratio).
- `oef:FeeWaiverOrReimbursementOverAssets`: what the adviser gives back, if anything.
- `oef:NetExpensesOverAssets`: the ratio after that waiver. Only funds with a waiver tag it.

The net ratio is what the holder pays, so it wins when tagged; otherwise the gross ratio is
the net ratio. Each number is tagged with a "context" that says which fund (series) and which
share class it is for. Under SEC filing rules the class is named by its EDGAR class id, for
example `ck0001579982:C000133121Member` for ARKK, which is how the right class is picked.

Unit investment trusts such as SPY are registered on Form S-6, not N-1A, so their
prospectus has no fee XBRL at all; for them the answer is None ("Cost not found").
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from lxml import etree

from tidings.clock import to_ny
from tidings.funds import FundFilingSource, candidate_filings
from tidings.funds.nport import FundId

PROSPECTUS_FORM = "485BPOS"
# Funds usually file one 485BPOS a year, so the newest few cover every live fund. Each one
# costs a download of its index page; the prospectus itself is opened only if it has XBRL.
MAX_FEE_FILINGS = 6

NET_TAG = "NetExpensesOverAssets"
GROSS_TAG = "ExpensesOverAssets"

_IX = "{http://www.xbrl.org/2013/inlineXBRL}"
_XBRLI = "{http://www.xbrl.org/2003/instance}"
_XBRLDI = "{http://xbrl.org/2006/xbrldi}"
# Dimensions that every fee fact has. A context with any other dimension (for example a
# "restated" scenario) is a less direct match and is only used when nothing else is found.
_PLAIN_AXES = ("LegalEntityAxis", "ClassAxis")
# Never fetch anything the file points to and never expand entities: it comes from the
# internet. `recover` reads past small mistakes in the HTML; `huge_tree` allows the 9 MB
# prospectus of a trust with a dozen funds.
_PARSER = etree.XMLParser(resolve_entities=False, no_network=True, recover=True, huge_tree=True)


@dataclass(frozen=True)
class Fee:
    symbol: str
    expense_ratio: Decimal  # fraction a year: 0.75% is Decimal("0.0075")
    as_of: date  # the day the prospectus was filed
    accession: str
    source_url: str  # SEC's page for the filing


def _class_contexts(root: etree._Element, class_id: str) -> dict[str, int]:
    """Context id -> number of extra dimensions, for every context about this class."""
    member = f"{class_id}Member"
    out: dict[str, int] = {}
    for ctx in root.iter(f"{_XBRLI}context"):
        is_class = False
        extra = 0
        for m in ctx.iter(f"{_XBRLDI}explicitMember"):
            axis = (m.get("dimension") or "").split(":")[-1]
            # The member is written with a prefix, like "ck0001579982:C000133121Member".
            value = (m.text or "").strip().split(":")[-1]
            if axis == "ClassAxis" and value == member:
                is_class = True
            elif axis not in _PLAIN_AXES:
                extra += 1
        if is_class:
            out[ctx.get("id") or ""] = extra
    return out


def _fact_value(fact: etree._Element) -> Decimal | None:
    """The number an ix:nonFraction stands for, or None if it cannot be read.

    The page shows "0.75" and the tag says scale="-2", so the value is 0.75 x 10^-2 = 0.0075.
    Some filers write a dash or the word "None" for zero, which the format attribute says.
    """
    text = "".join(str(t) for t in fact.itertext()).strip()
    fmt = (fact.get("format") or "").lower()
    if "zero" in fmt or (fmt.endswith("numwordsen") and text.lower() in ("none", "no", "zero")):
        return Decimal(0)
    try:
        number = Decimal(re.sub(r"[,\s]", "", text))
        scale = int(fact.get("scale") or 0)
    except (InvalidOperation, ValueError):
        return None
    value = number.scaleb(scale)  # scaleb(-2) moves the decimal point 2 places left
    return -value if fact.get("sign") == "-" else value


def parse_expense_ratio(ixbrl_html: str, class_id: str) -> Decimal | None:
    """The net expense ratio of one share class, as a fraction, or None if not tagged."""
    if not class_id:
        return None
    # lxml refuses a text string that still carries its <?xml encoding=...?> line.
    text = re.sub(r"^\s*<\?xml[^>]*\?>", "", ixbrl_html, count=1)
    root = etree.fromstring(text, _PARSER)
    if root is None:
        return None
    contexts = _class_contexts(root, class_id)
    if not contexts:
        return None
    # Each candidate is (rank, page order, value). Rank 0 is a net ratio in a plain context,
    # 1 a gross ratio in a plain context; each extra dimension adds 2. The smallest tuple,
    # so the best rank and then the first on the page, is the answer.
    found: list[tuple[int, int, Decimal]] = []
    for order, fact in enumerate(root.iter(f"{_IX}nonFraction")):
        name = (fact.get("name") or "").split(":")[-1]
        context = fact.get("contextRef") or ""
        if name not in (NET_TAG, GROSS_TAG) or context not in contexts:
            continue
        value = _fact_value(fact)
        if value is None:
            continue
        net_first = 0 if name == NET_TAG else 1
        found.append((contexts[context] * 2 + net_first, order, value))
    if not found:
        return None
    return min(found)[2]


def latest_fee(sec: FundFilingSource, fund: FundId, now: datetime) -> Fee | None:
    """The expense ratio from the newest 485BPOS that tags one for the fund's share class.

    Only 485BPOS is read: it is the prospectus in force. A 485APOS is a draft that is not
    yet effective, and its fee table can still change before it is.
    """
    refs = candidate_filings(sec, fund.cik, fund.series_id, PROSPECTUS_FORM, now)
    for ref in refs[:MAX_FEE_FILINGS]:
        docs = sec.filing_index(ref, now)
        # A filing with XBRL lists its taxonomy files as EX-101.SCH, EX-101.LAB and so on.
        # Without them there is nothing to read, so the large prospectus is not downloaded.
        if not any(d.type.upper().startswith("EX-101") for d in docs):
            continue
        for doc in docs:
            if not doc.type.upper().startswith("485"):
                continue
            if not doc.document.lower().endswith((".htm", ".html")):
                continue
            ratio = parse_expense_ratio(sec.document(ref, doc.document, now), fund.class_id)
            if ratio is not None:
                return Fee(
                    symbol=fund.symbol,
                    expense_ratio=ratio,
                    as_of=to_ny(ref.filed_at).date(),
                    accession=ref.accession,
                    source_url=ref.index_url,
                )
    return None
