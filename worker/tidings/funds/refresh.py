"""Refresh the fund data the check-up needs (SPEC 19.3), as a step of the Sunday sync job.

For every fund someone owns, plus SPY (the S&P 500's sector weights come from it):

1. Find the fund's newest N-PORT. If its accession is already stored, nothing to do.
2. Give each stock position a ticker: first from earlier filings (CUSIP -> ticker already
   worked out), then OpenFIGI by CUSIP or ISIN, then an exact company-name match against
   the securities table. A ticker counts only if Tidings lists that security; anything
   else stays unmatched and the check-up counts it as Other.
3. Replace the fund's stored positions with the new ones, and store the Other share.
4. Store the newest expense ratio from the fund's prospectus, when one is tagged.

This reads which funds are owned, never who owns them, and logs only fund tickers and
counts. One fund failing (a missing filing, a parse error) is logged and skipped; the
others and the rest of the sync job still run.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Protocol

import psycopg

from tidings.funds import FundFilingSource
from tidings.funds.fees import latest_fee
from tidings.funds.nport import FundId, Holdings, fund_ids, latest_holdings, single_fund_id

log = logging.getLogger(__name__)

BENCHMARK = "SPY"


class FundSource(FundFilingSource, Protocol):
    """SEC EDGAR as the refresh needs it. `tidings.sec.edgar.Edgar` is the real one."""

    def company_tickers_mf(self, now: datetime) -> dict[str, Any]: ...


class TickerLookup(Protocol):
    """CUSIP or ISIN -> ticker. `tidings.funds.figi.OpenFigi` is the real one."""

    def tickers(self, ids: list[tuple[str, str]]) -> dict[tuple[str, str], str | None]: ...


@dataclass
class Securities:
    """What the securities table says, for matching positions and finding fund CIKs."""

    symbols: set[str]  # every active symbol
    by_name: dict[str, str]  # normalized company name -> symbol, only names used once
    ciks: dict[str, str]  # symbol -> CIK, for unit trusts like SPY


# Words that end a company's legal name and say nothing about which company it is.
LEGAL_WORDS = frozenset(
    [
        "inc",
        "incorporated",
        "corp",
        "corporation",
        "co",
        "company",
        "ltd",
        "limited",
        "plc",
        "sa",
        "nv",
        "ag",
        "the",
        "class",
        "a",
        "b",
        "c",
        "com",
        "common",
        "stock",
    ]
)


def normalize_name(name: str) -> str:
    """ "NVIDIA Corp." and "Nvidia Corporation" both become "nvidia": lower case, no
    punctuation, without a trailing legal word (inc, corp, co, ltd, plc, the class)."""
    words = re.sub(r"[^a-z0-9 ]", " ", name.lower()).split()
    legal = LEGAL_WORDS
    while words and words[-1] in legal:
        words.pop()
    while words and words[0] == "the":
        words.pop(0)
    return " ".join(words)


def load_securities(conn: psycopg.Connection[Any]) -> Securities:
    rows = conn.execute("select symbol, name, cik from public.securities where active").fetchall()
    symbols = {r[0] for r in rows}
    seen: dict[str, str | None] = {}
    for symbol, name, _ in rows:
        key = normalize_name(name or "")
        if not key:
            continue
        # A name shared by two symbols (share classes) is not safe to match on.
        seen[key] = None if key in seen and seen[key] != symbol else symbol
    by_name = {k: v for k, v in seen.items() if v is not None}
    ciks = {r[0]: r[2] for r in rows if r[2]}
    return Securities(symbols, by_name, ciks)


def funds_to_refresh(conn: psycopg.Connection[Any]) -> list[str]:
    """Funds anyone owns, plus SPY. Only symbols, never user ids."""
    owned = conn.execute(
        """
        select distinct h.symbol from public.holdings h
        join public.securities s on s.symbol = h.symbol
        where s.kind = 'etf'
        """
    ).fetchall()
    return sorted({r[0] for r in owned} | {BENCHMARK})


def known_tickers(conn: psycopg.Connection[Any]) -> dict[str, str]:
    """CUSIP -> ticker from positions already matched in earlier filings."""
    rows = conn.execute(
        """
        select distinct on (cusip) cusip, holding_symbol from public.fund_holdings
        where cusip is not null and holding_symbol is not null
        order by cusip, as_of desc
        """
    ).fetchall()
    return {r[0]: r[1] for r in rows}


def match_positions(
    holdings: Holdings, securities: Securities, known: dict[str, str], figi: TickerLookup | None
) -> list[str | None]:
    """A ticker (or None) for each position, in the same order."""
    out: list[str | None] = []
    ask: list[tuple[str, str]] = []
    for p in holdings.positions:
        ticker = known.get(p.cusip) if p.cusip else None
        out.append(ticker if ticker in securities.symbols else None)
        if out[-1] is None:
            if p.cusip:
                ask.append(("ID_CUSIP", p.cusip))
            elif p.isin:
                ask.append(("ID_ISIN", p.isin))
    answers = figi.tickers(ask) if figi is not None and ask else {}
    for i, p in enumerate(holdings.positions):
        if out[i] is not None:
            continue
        key = ("ID_CUSIP", p.cusip) if p.cusip else ("ID_ISIN", p.isin) if p.isin else None
        ticker = answers.get(key) if key else None
        if ticker not in securities.symbols:
            ticker = securities.by_name.get(normalize_name(p.name))
        out[i] = ticker
    return out


def fund_id_for(symbol: str, mf: dict[str, FundId], securities: Securities) -> FundId | None:
    """The fund's SEC ids: from the fund list, else as a unit trust with its own CIK."""
    if symbol in mf:
        return mf[symbol]
    cik = securities.ciks.get(symbol)
    return single_fund_id(symbol, cik) if cik else None


def save_holdings(
    conn: psycopg.Connection[Any], symbol: str, holdings: Holdings, tickers: list[str | None]
) -> None:
    """Replace the fund's stored positions with this filing's."""
    conn.execute("delete from public.fund_holdings where fund_symbol = %s", (symbol,))
    conn.execute("delete from public.fund_other where fund_symbol = %s", (symbol,))
    with conn.cursor() as cur:
        cur.executemany(
            """
            insert into public.fund_holdings
              (fund_symbol, as_of, accession, holding_symbol, holding_name, cusip, isin, pct)
            values (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            [
                (symbol, holdings.as_of, holdings.accession, t, p.name, p.cusip, p.isin, p.pct)
                for p, t in zip(holdings.positions, tickers, strict=True)
            ],
        )
    # A fund that borrows to hold more than 100% in stock has a negative Other share; the
    # check-up treats that as no Other money, so it is stored as 0.
    conn.execute(
        """
        insert into public.fund_other (fund_symbol, as_of, accession, other_pct)
        values (%s, %s, %s, %s)
        """,
        (symbol, holdings.as_of, holdings.accession, max(holdings.other_pct, Decimal(0))),
    )


def refresh_funds(
    conn: psycopg.Connection[Any], sec: FundSource, figi: TickerLookup | None, now: datetime
) -> dict[str, Any]:
    """Run the refresh inside the caller's transaction. Returns counts for job_runs."""
    stats = {"funds": 0, "fund_filings_new": 0, "fund_positions": 0,
             "fund_positions_unmatched": 0, "fund_fees_new": 0, "fund_errors": 0}  # fmt: skip
    symbols = funds_to_refresh(conn)
    if not symbols:
        return stats
    securities = load_securities(conn)
    mf = fund_ids(sec.company_tickers_mf(now))
    stored = {
        r[0]: r[1]
        for r in conn.execute("select fund_symbol, accession from public.fund_other").fetchall()
    }
    for symbol in symbols:
        fund = fund_id_for(symbol, mf, securities)
        if fund is None:
            log.warning("no SEC ids for fund %s", symbol)
            continue
        stats["funds"] += 1
        try:
            # A savepoint: a failure here undoes only this fund's writes.
            with conn.transaction():
                holdings = latest_holdings(sec, fund, now)
                if holdings is not None and stored.get(symbol) != holdings.accession:
                    tickers = match_positions(holdings, securities, known_tickers(conn), figi)
                    save_holdings(conn, symbol, holdings, tickers)
                    stats["fund_filings_new"] += 1
                    stats["fund_positions"] += len(tickers)
                    stats["fund_positions_unmatched"] += sum(t is None for t in tickers)
                fee = latest_fee(sec, fund, now)
                if fee is not None:
                    added = conn.execute(
                        """
                        insert into public.fund_fees
                          (symbol, expense_ratio, as_of, accession, source_url)
                        values (%s, %s, %s, %s, %s)
                        on conflict (symbol, accession) do nothing
                        """,
                        (symbol, fee.expense_ratio, fee.as_of, fee.accession, fee.source_url),
                    ).rowcount
                    stats["fund_fees_new"] += added
        except Exception:
            stats["fund_errors"] += 1
            log.warning("fund data for %s could not be refreshed", symbol, exc_info=True)
    return stats
