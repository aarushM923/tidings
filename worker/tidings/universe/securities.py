"""Build the `securities` table: every US-listed stock and ETF users can follow (SPEC 8.3).

Inputs:
- SEC's company_tickers_exchange.json: ticker, name, CIK and exchange for every company
  that files with the SEC.
- The S&P 500 list from Wikipedia: membership, sector and a well-written name.
- The Indian ADRs and the popular ETFs kept in this package.

Rows that are not ordinary shares (preferred stock, warrants, units, rights) and rows that
trade only over the counter are left out: nobody follows them as a company.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Literal

from tidings.universe.adrs import INDIAN_ADRS
from tidings.universe.etfs import POPULAR_ETFS, looks_like_fund
from tidings.universe.names import display_name, short_name
from tidings.universe.sp500 import Sp500Member

Kind = Literal["stock", "etf", "adr"]

# Exchanges that count as US-listed. "OTC" and rows with no exchange are dropped.
LISTED_EXCHANGES = frozenset({"NYSE", "Nasdaq", "CBOE", "TXSE"})

# Must match the check on securities.symbol in the database.
_VALID_SYMBOL = re.compile(r"^[A-Z0-9.\-]{1,10}$")
# NYSE style: a dash and a suffix. -PA, -PB ... are preferred shares; -WT and -WS warrants;
# -U and -UN units; -R and -RI rights. Class shares like BRK-B are kept.
_NYSE_NOT_COMMON = re.compile(r"-(P[A-Z]?|WT|WS|U|UN|R|RI|RT)$")
# Nasdaq style: a fifth letter marks the share type. W = warrant, U = unit, R = right,
# P = preferred.
_NASDAQ_NOT_COMMON = re.compile(r"^[A-Z]{4}[WURP]$")


@dataclass(frozen=True)
class SecRow:
    cik: str  # 10 digits
    name: str
    ticker: str
    exchange: str | None


@dataclass(frozen=True)
class Security:
    """One row of the securities table, as the sync job writes it."""

    symbol: str
    name: str
    short_name: str
    cik: str | None
    kind: Kind
    exchange: str | None
    sector: str | None
    in_sp500: bool


def parse_sec_tickers(data: Mapping[str, Any]) -> list[SecRow]:
    """Parse company_tickers_exchange.json, which looks like
    {"fields": ["cik", "name", "ticker", "exchange"], "data": [[320193, "Apple Inc.", ...]]}.
    """
    fields = list(data["fields"])
    i_cik, i_name = fields.index("cik"), fields.index("name")
    i_ticker, i_exchange = fields.index("ticker"), fields.index("exchange")
    rows = []
    for raw in data["data"]:
        ticker = str(raw[i_ticker] or "").strip().upper()
        if not ticker:
            continue
        rows.append(
            SecRow(
                cik=str(raw[i_cik]).zfill(10),
                name=str(raw[i_name] or "").strip(),
                ticker=ticker,
                exchange=raw[i_exchange],
            )
        )
    return rows


def is_common_listing(ticker: str, exchange: str | None) -> bool:
    """True for ordinary shares on a US exchange. False for OTC, preferreds, warrants, units,
    rights and tickers the database would reject."""
    if exchange not in LISTED_EXCHANGES or not _VALID_SYMBOL.match(ticker):
        return False
    if _NYSE_NOT_COMMON.search(ticker):
        return False
    return not (exchange == "Nasdaq" and _NASDAQ_NOT_COMMON.match(ticker))


def build_universe(
    sec_rows: Iterable[SecRow],
    sp500: Iterable[Sp500Member],
    *,
    adrs: Mapping[str, str] = INDIAN_ADRS,
    etfs: Mapping[str, tuple[str, str]] = POPULAR_ETFS,
) -> list[Security]:
    """Merge the sources into one row per symbol, sorted by symbol.

    Name priority: the S&P 500 list, then the ADR and ETF lists here, then the SEC name
    tidied by display_name().
    """
    members = {m.symbol: m for m in sp500}
    out: dict[str, Security] = {}

    for row in sec_rows:
        if not is_common_listing(row.ticker, row.exchange):
            continue
        symbol = row.ticker
        member = members.get(symbol)
        kind: Kind = "stock"
        if symbol in adrs:
            kind = "adr"
        elif symbol in etfs or looks_like_fund(row.name):
            kind = "etf"
        if member:
            name = member.name
        elif symbol in adrs:
            name = adrs[symbol]
        elif symbol in etfs:
            name = etfs[symbol][0]
        else:
            name = display_name(row.name)
        out[symbol] = Security(
            symbol=symbol,
            name=name,
            short_name=short_name(name),
            cik=row.cik,
            kind=kind,
            exchange=row.exchange,
            sector=member.sector if member else None,
            in_sp500=member is not None,
        )

    # S&P 500 members missing from the SEC list (rare, usually just after a ticker change).
    for symbol, member in members.items():
        if symbol not in out and _VALID_SYMBOL.match(symbol):
            out[symbol] = Security(
                symbol=symbol,
                name=member.name,
                short_name=short_name(member.name),
                cik=member.cik,
                kind="stock",
                exchange=None,
                sector=member.sector,
                in_sp500=True,
            )

    # Popular ETFs the SEC list leaves out (QQQ, IWM, VOO ...).
    for symbol, (name, exchange) in etfs.items():
        if symbol not in out:
            out[symbol] = Security(
                symbol=symbol,
                name=name,
                short_name=short_name(name),
                cik=None,
                kind="etf",
                exchange=exchange,
                sector=None,
                in_sp500=False,
            )

    return [out[s] for s in sorted(out)]
