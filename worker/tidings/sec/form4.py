"""Form 4 parser: what an insider bought or sold (SPEC 8.2, 9.1).

A Form 4 lists transactions in two tables. The non-derivative table holds actual shares;
the derivative table holds options and similar rights. Only non-derivative rows with code P
(open-market purchase) or S (open-market sale) become events. Other codes, like M (option
exercise), F (shares withheld for tax), A (grant) and G (gift), are not trades on the market.

Rule 10b5-1 plans let insiders set sale dates in advance. Newer forms say so in the
<aff10b5One> box; older ones only in a footnote, so both are checked.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from lxml import etree

# Do not fetch anything the XML points to and do not expand entities: the file comes from
# the internet.
_PARSER = etree.XMLParser(resolve_entities=False, no_network=True, recover=True)


@dataclass(frozen=True)
class Trade:
    code: str  # P, S, M, F, A, G ...
    shares: Decimal
    price: Decimal | None
    day: date | None


@dataclass(frozen=True)
class Form4:
    issuer_cik: str
    symbol: str
    owner_name: str
    is_director: bool
    is_officer: bool
    is_ten_percent: bool
    officer_title: str
    plan_10b5_1: bool
    trades: tuple[Trade, ...]  # non-derivative rows only
    derivative_rows: int


def _text(node: etree._Element, path: str) -> str:
    found = node.find(path)
    if found is None or found.text is None:
        return ""
    return found.text.strip()


def _flag(node: etree._Element, path: str) -> bool:
    return _text(node, path).lower() in ("1", "true")


def _dec(text: str) -> Decimal | None:
    try:
        return Decimal(text) if text else None
    except InvalidOperation:
        return None


def parse_form4(xml: bytes | str) -> Form4:
    raw = xml.encode() if isinstance(xml, str) else xml
    root = etree.fromstring(raw, _PARSER)
    owner = root.find("reportingOwner")  # joint filings list several; the first is used
    rel = owner.find("reportingOwnerRelationship") if owner is not None else None

    trades = []
    for tx in root.findall("nonDerivativeTable/nonDerivativeTransaction"):
        day_text = _text(tx, "transactionDate/value")
        trades.append(
            Trade(
                code=_text(tx, "transactionCoding/transactionCode"),
                shares=_dec(_text(tx, "transactionAmounts/transactionShares/value")) or Decimal(0),
                price=_dec(_text(tx, "transactionAmounts/transactionPricePerShare/value")),
                day=date.fromisoformat(day_text[:10]) if day_text else None,
            )
        )

    footnotes = " ".join(fn.text or "" for fn in root.findall("footnotes/footnote"))
    plan = _flag(root, "aff10b5One") or "10b5-1" in footnotes

    return Form4(
        issuer_cik=_text(root, "issuer/issuerCik").zfill(10),
        symbol=_text(root, "issuer/issuerTradingSymbol").upper(),
        owner_name=_text(owner, "reportingOwnerId/rptOwnerName") if owner is not None else "",
        is_director=rel is not None and _flag(rel, "isDirector"),
        is_officer=rel is not None and _flag(rel, "isOfficer"),
        is_ten_percent=rel is not None and _flag(rel, "isTenPercentOwner"),
        officer_title=_text(rel, "officerTitle") if rel is not None else "",
        plan_10b5_1=plan,
        trades=tuple(trades),
        derivative_rows=len(root.findall("derivativeTable/derivativeTransaction")),
    )
