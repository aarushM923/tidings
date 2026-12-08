"""What a fund holds, from its latest public Form N-PORT-P (SPEC 19.3).

Funds report their holdings to the SEC on Form N-PORT. The public version, "NPORT-P",
comes out about 60 days after the period it covers (for now, once a quarter). Its XML lists
every investment (`invstOrSec`) with a name, CUSIP, ISIN, asset category and percent of the
fund's net assets.

The check-up only looks through to companies, so only long positions in common stock (asset
category "EC") are kept. Everything else, such as cash, money market funds, bonds,
derivatives, short positions and preferred stock ("EP"), is added up as "Other". Preferred
shares are left out on purpose: they usually have no ticker of their own (ARKK's one
preferred holding is a private company), so they could never be matched to a stock anyway.

A trust (one CIK) can hold many funds, called series. Each series files its own N-PORT, and
the XML says which series it is in `genInfo/seriesId`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from lxml import etree

from tidings.funds import FundFilingSource, candidate_filings

NPORT_FORM = "NPORT-P"
# The XML inside every N-PORT filing has this name. The submissions list names SEC's
# formatted copy ("xslFormNPORT-P_X01/primary_doc.xml"); the raw XML is one folder up.
NPORT_DOCUMENT = "primary_doc.xml"
# A trust like ARK ETF Trust files a dozen N-PORTs on the same day, one per fund. If the
# filing list cannot be narrowed to one fund, at most this many are opened looking for it.
MAX_NPORT_OPENED = 40

_NS = {"n": "http://www.sec.gov/edgar/nport"}
# Placeholders filers write when a security has no CUSIP or ISIN.
_NO_ID = frozenset({"", "000000000", "N/A", "NONE"})
# Never fetch anything the XML points to and never expand entities: it comes from the
# internet. `huge_tree` allows the large files of funds with thousands of holdings.
_PARSER = etree.XMLParser(resolve_entities=False, no_network=True, recover=True, huge_tree=True)


@dataclass(frozen=True)
class FundId:
    symbol: str
    cik: str  # the trust's CIK, 10 digits, zero-padded
    series_id: str  # one fund inside the trust, like "S000002578"; "" for a unit trust
    class_id: str  # one share class of that fund, like "C000007266"; "" for a unit trust


@dataclass(frozen=True)
class Position:
    name: str
    cusip: str | None
    isin: str | None
    pct: Decimal  # fraction of net assets: 7.1% is Decimal("0.071")


@dataclass(frozen=True)
class Holdings:
    as_of: date  # the date the holdings were counted (end of the reporting period)
    accession: str
    positions: list[Position]  # long common stock only
    # 1 minus the kept positions: cash, bonds, derivatives, shorts, preferred, everything
    # else. Not clamped: a fund that borrows to hold more than 100% in stock shows a
    # negative number here, which is the truth about it.
    other_pct: Decimal


def fund_ids(tickers_mf: dict[str, Any]) -> dict[str, FundId]:
    """Ticker -> fund, from SEC's company_tickers_mf.json.

    That file is a table: "fields" names the columns (cik, seriesId, classId, symbol) and
    "data" holds one row per share class, in the same column order. Rows without a symbol
    are skipped; if a symbol appears twice, the first row wins.
    """
    fields: list[str] = tickers_mf["fields"]
    col = {name: i for i, name in enumerate(fields)}
    out: dict[str, FundId] = {}
    for row in tickers_mf["data"]:
        symbol = str(row[col["symbol"]] or "").strip().upper()
        if not symbol or symbol in out:
            continue
        out[symbol] = FundId(
            symbol=symbol,
            cik=str(row[col["cik"]]).zfill(10),
            series_id=str(row[col["seriesId"]] or ""),
            class_id=str(row[col["classId"]] or ""),
        )
    return out


def single_fund_id(symbol: str, cik: str | int) -> FundId:
    """A fund that is its own registrant, with no series or class ids.

    Unit investment trusts such as SPY are not in company_tickers_mf.json at all. Their
    N-PORT has no series id, and they have no share classes. Their CIK comes from the
    ordinary ticker list (company_tickers_exchange.json).
    """
    return FundId(symbol=symbol.upper(), cik=str(cik).zfill(10), series_id="", class_id="")


def _root(xml: str) -> etree._Element:
    # lxml refuses a text string that still carries its <?xml encoding=...?> line, and the
    # text is already decoded, so that line is removed first.
    text = re.sub(r"^\s*<\?xml[^>]*\?>", "", xml, count=1)
    root = etree.fromstring(text, _PARSER)
    if root is None:
        raise ValueError("N-PORT XML could not be read")
    return root


def _text(node: etree._Element, path: str) -> str:
    found = node.find(path, _NS)
    if found is None or found.text is None:
        return ""
    return found.text.strip()


def _series_id(root: etree._Element) -> str:
    """The series the filing is for, or "" when it names none (a unit trust)."""
    found = _text(root, "n:formData/n:genInfo/n:seriesId") or _text(
        root, "n:headerData/n:filerInfo/n:seriesClassInfo/n:seriesId"
    )
    return "" if found.upper() in ("", "N/A") else found


def _identifier(value: str) -> str | None:
    value = value.strip()
    return None if value.upper() in _NO_ID else value


def _parse(root: etree._Element, accession: str) -> Holdings:
    period = _text(root, "n:formData/n:genInfo/n:repPdDate") or _text(
        root, "n:formData/n:genInfo/n:repPdEnd"
    )
    positions: list[Position] = []
    # Only direct children of each <invstOrSec> are read: a derivative row also has an
    # <identifiers> block deeper down, describing what the derivative is based on.
    for row in root.iterfind("n:formData/n:invstOrSecs/n:invstOrSec", _NS):
        if _text(row, "n:assetCat") != "EC" or _text(row, "n:payoffProfile") != "Long":
            continue
        try:
            percent = Decimal(_text(row, "n:pctVal"))
        except InvalidOperation:
            continue  # no usable percent: it stays in "Other"
        isin_node = row.find("n:identifiers/n:isin", _NS)
        positions.append(
            Position(
                name=_text(row, "n:name"),
                cusip=_identifier(_text(row, "n:cusip")),
                isin=_identifier(isin_node.get("value", "")) if isin_node is not None else None,
                pct=percent / 100,  # N-PORT writes 7.12 for 7.12%
            )
        )
    kept = sum((p.pct for p in positions), Decimal(0))
    return Holdings(
        as_of=date.fromisoformat(period),
        accession=accession,
        positions=positions,
        other_pct=Decimal(1) - kept,
    )


def parse_nport(xml: str, accession: str) -> Holdings:
    """The long common-stock positions in one N-PORT-P primary_doc.xml."""
    return _parse(_root(xml), accession)


def latest_holdings(sec: FundFilingSource, fund: FundId, now: datetime) -> Holdings | None:
    """The fund's newest public N-PORT, or None when none is found.

    Filings are opened newest first until one names this fund's series (or, for a unit
    trust, names no series at all), up to MAX_NPORT_OPENED of them.
    """
    refs = candidate_filings(sec, fund.cik, fund.series_id, NPORT_FORM, now)
    for ref in refs[:MAX_NPORT_OPENED]:
        root = _root(sec.document(ref, NPORT_DOCUMENT, now))
        if _series_id(root) == fund.series_id:
            return _parse(root, ref.accession)
    return None
