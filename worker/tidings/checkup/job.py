"""The `checkup` job (SPEC 19.3): trading days at 17:30 New York time, after the closes are
stored. For every user who entered shares, it works out the check-up (math.py) from stored
closes, fund holdings and fees, and saves it in checkup_results.

Privacy (SPEC 19.5): logs carry only counts, never shares or dollar values next to a user
id. The check-up never feeds Ideas; nothing under tidings/ideas reads these tables, and a
test checks that.
"""

from __future__ import annotations

import json
import logging
from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import psycopg

from tidings.checkup.math import (
    FundData,
    FundPosition,
    Inputs,
    Result,
    compute,
    sp500_sectors,
)

log = logging.getLogger(__name__)

BENCHMARK = "SPY"  # the S&P 500's sector weights come from SPY's holdings


def _position_key(symbol: str | None, cusip: str | None, name: str) -> str:
    """How positions are matched across funds for overlap: ticker, else CUSIP, else name."""
    if symbol:
        return symbol
    if cusip:
        return f"cusip:{cusip}"
    return f"name:{name.lower()}"


def load_funds(conn: psycopg.Connection[Any], funds: set[str]) -> dict[str, FundData]:
    """Each fund's latest stored N-PORT positions and its Other share."""
    if not funds:
        return {}
    latest = conn.execute(
        """
        select distinct on (fund_symbol) fund_symbol, accession, as_of
        from public.fund_holdings where fund_symbol = any(%s)
        order by fund_symbol, as_of desc, accession desc
        """,
        (sorted(funds),),
    ).fetchall()
    out: dict[str, FundData] = {}
    for fund, accession, as_of in latest:
        rows = conn.execute(
            """
            select holding_symbol, cusip, holding_name, pct from public.fund_holdings
            where fund_symbol = %s and accession = %s
            """,
            (fund, accession),
        ).fetchall()
        other = conn.execute(
            "select other_pct from public.fund_other where fund_symbol = %s and accession = %s",
            (fund, accession),
        ).fetchone()
        positions = [
            FundPosition(_position_key(sym, cusip, name), sym, Decimal(pct))
            for sym, cusip, name, pct in rows
        ]
        out[fund] = FundData(positions, Decimal(other[0]) if other else Decimal(0), str(as_of))
    return out


def load_inputs(conn: psycopg.Connection[Any]) -> dict[str, Inputs]:
    """Inputs for every user with shares, keyed by user id."""
    owned: dict[str, dict[str, Decimal]] = defaultdict(dict)
    for user_id, symbol, shares in conn.execute(
        "select user_id::text, symbol, shares from public.holdings"
    ).fetchall():
        owned[user_id][symbol] = Decimal(shares)
    if not owned:
        return {}
    symbols = sorted({s for held in owned.values() for s in held})
    info = {
        sym: (kind, short_name, sector)
        for sym, kind, short_name, sector in conn.execute(
            """
            select symbol, kind, short_name, sector from public.securities
            where symbol = any(%s) or sector is not null
            """,
            (symbols,),
        ).fetchall()
    }
    closes = {
        sym: Decimal(close)
        for sym, close in conn.execute(
            """
            select distinct on (symbol) symbol, close from public.quotes_daily
            where symbol = any(%s) order by symbol, date desc
            """,
            (symbols,),
        ).fetchall()
    }
    is_fund = {s: info.get(s, ("stock", s, None))[0] == "etf" for s in symbols}
    owned_funds = {s for s in symbols if is_fund[s]}
    funds = load_funds(conn, owned_funds | {BENCHMARK})
    fees = {
        sym: Decimal(ratio)
        for sym, ratio in conn.execute(
            """
            select distinct on (symbol) symbol, expense_ratio from public.fund_fees
            where symbol = any(%s) order by symbol, as_of desc
            """,
            (sorted(owned_funds),),
        ).fetchall()
    }
    sectors = {sym: sector for sym, (_, _, sector) in info.items() if sector}
    names = {sym: short for sym, (_, short, _) in info.items()}
    spy = funds.get(BENCHMARK)
    index_sectors = sp500_sectors(spy, sectors) if spy else {}
    return {
        user_id: Inputs(
            shares=held,
            closes={s: closes[s] for s in held if s in closes},
            is_fund={s: is_fund[s] for s in held},
            names=names,
            sectors=sectors,
            funds={f: funds[f] for f in held if f in funds and is_fund[f]},
            fees={f: fees[f] for f in held if f in fees},
            sp500_sectors=index_sectors,
        )
        for user_id, held in owned.items()
    }


def _dec(value: Decimal | None) -> str | None:
    """Plain digits without trailing zeros: Decimal("22.50000000") -> "22.5"."""
    return None if value is None else format(value.normalize(), "f")


def result_row(r: Result) -> dict[str, Any]:
    """The stored form: numbers as strings, so nothing is lost to floating point."""
    return {
        "total_value": r.total_value,
        "findings": json.dumps(
            [
                {
                    "kind": f.kind,
                    "sentence": f.sentence,
                    "value": _dec(f.value),
                    "threshold": _dec(f.threshold),
                    **f.numbers,
                }
                for f in r.findings
            ]
        ),
        "funds": json.dumps(
            [
                {
                    "symbol": f.symbol,
                    "value": _dec(f.value),
                    "expense_ratio": _dec(f.expense_ratio),
                    "yearly_cost": _dec(f.yearly_cost),
                }
                for f in r.funds
            ]
        ),
        "other_pct": r.other_pct,
        "fund_holdings_as_of": r.fund_holdings_as_of,
    }


def run_checkup(conn: psycopg.Connection[Any], now: datetime | None = None) -> dict[str, int]:
    now = now or datetime.now(UTC)
    inputs = load_inputs(conn)
    saved = 0
    for user_id, x in inputs.items():
        row = result_row(compute(x))
        conn.execute(
            """
            insert into public.checkup_results
              (user_id, computed_at, total_value, findings, funds, other_pct, fund_holdings_as_of)
            values (%s, %s, %s, %s::jsonb, %s::jsonb, %s, %s)
            on conflict (user_id) do update set
              computed_at = excluded.computed_at, total_value = excluded.total_value,
              findings = excluded.findings, funds = excluded.funds,
              other_pct = excluded.other_pct, fund_holdings_as_of = excluded.fund_holdings_as_of
            """,
            (user_id, now, row["total_value"], row["findings"], row["funds"], row["other_pct"],
             row["fund_holdings_as_of"]),
        )  # fmt: skip
        saved += 1
    # A user who removed every share has no check-up left to show.
    removed = conn.execute(
        """
        delete from public.checkup_results
        where user_id not in (select user_id from public.holdings)
        """
    ).rowcount
    log.info("checkup: %d users worked out, %d old results removed", saved, removed)
    return {"users": saved, "removed": removed}
