"""The fund refresh (tidings/funds/refresh.py) against a real database, with ARKK's saved
N-PORT and prospectus. Made-up Z symbols stand in for the companies, so each of the three
ways to match a position is used once. Rolled back at the end. Skipped when no database
runs."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import psycopg
import pytest

from tidings import db
from tidings.funds.refresh import normalize_name, refresh_funds
from tidings.sec.filing_text import FilingDoc, parse_index
from tidings.sec.submissions import FilingRef

pytestmark = pytest.mark.integration

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "sec"
NOW = datetime(2026, 12, 8, 15, 0, tzinfo=UTC)
USER = "00000000-0000-0000-0000-00000000f0f0"
CIK, SERIES, CLASS = "0001579982", "S000042977", "C000133121"  # ARK Innovation ETF
NPORT = "0000940400-26-037955"
PROSPECTUS = "0001213900-26-123611"


def ref(accession: str, form: str, day: datetime) -> FilingRef:
    return FilingRef(accession, CIK, form, day, (), "", "")


class FakeSec:
    """ARKK's saved filings in place of SEC EDGAR."""

    def __init__(self) -> None:
        self.nport = ref(NPORT, "NPORT-P", datetime(2026, 9, 26, 20, tzinfo=UTC))
        self.prospectus = ref(PROSPECTUS, "485BPOS", datetime(2026, 11, 24, 20, tzinfo=UTC))

    def company_tickers_mf(self, now: datetime) -> dict[str, Any]:
        return {
            "fields": ["cik", "seriesId", "classId", "symbol"],
            "data": [[int(CIK), SERIES, CLASS, "ZARK"]],
        }

    def series_filings(self, series_id: str, form: str, now: datetime) -> list[FilingRef]:
        if series_id != SERIES:
            return []
        return [self.nport] if form == "NPORT-P" else [self.prospectus]

    def fund_filings(self, cik: str, now: datetime, forms: frozenset[str]) -> list[FilingRef]:
        return []

    def filing_index(self, ref: FilingRef, now: datetime) -> list[FilingDoc]:
        return parse_index((FIX / "485bpos" / f"{ref.accession}-index.html").read_text())

    def document(self, ref: FilingRef, name: str, now: datetime) -> str:
        if ref.accession == NPORT:
            return (FIX / "nport" / f"ARKK_{NPORT}.xml").read_text()
        return (FIX / "485bpos" / f"ARKK_{PROSPECTUS}.htm").read_text()


class FakeFigi:
    """Knows one CUSIP (Eli Lilly's) and records what it was asked."""

    def __init__(self) -> None:
        self.asked: list[tuple[str, str]] = []

    def tickers(self, ids: list[tuple[str, str]]) -> dict[tuple[str, str], str | None]:
        self.asked += ids
        return {i: ("ZLLY" if i == ("ID_CUSIP", "532457108") else None) for i in ids}


@pytest.fixture
def conn() -> Iterator[psycopg.Connection[Any]]:
    try:
        connection = psycopg.connect(db.LOCAL_DATABASE_URL, connect_timeout=2)
    except psycopg.OperationalError:
        pytest.skip("local Supabase is not running (start it with make dev)")
    try:
        yield connection
    finally:
        connection.rollback()
        connection.close()


def seed(conn: psycopg.Connection[Any]) -> None:
    run = conn.execute
    for table in ("holdings", "fund_holdings", "fund_other", "fund_fees"):
        run(f"delete from public.{table}")
    # Only the made-up securities are active, so real ones (and SPY) never match.
    run("update public.securities set active = false")
    for sym, name, kind in [
        ("ZARK", "ARK Innovation ETF", "etf"),
        ("ZKTO", "Kratos Defense & Security Solutions, Inc.", "stock"),
        ("ZLLY", "Lilly (Eli) & Co", "stock"),
        ("ZAVG", "Broadcom Inc.", "stock"),
        ("ZOLD", "Old Fund", "etf"),
    ]:
        run(
            """
            insert into public.securities (symbol, name, short_name, kind, active)
            values (%s, %s, %s, %s, true)
            on conflict (symbol) do update set name = excluded.name, kind = excluded.kind,
              active = true
            """,
            (sym, name, name, kind),
        )
    # An earlier filing of another fund already matched Broadcom's CUSIP.
    run(
        """
        insert into public.fund_holdings (fund_symbol, as_of, accession, holding_symbol,
          holding_name, cusip, pct)
        values ('ZOLD', '2026-06-30', 'old', 'ZAVG', 'BROADCOM INC', '11135F101', 0.1)
        """
    )
    run("insert into auth.users (id, email) values (%s, 'f@example.test') on conflict do nothing",
        (USER,))  # fmt: skip
    run("insert into public.holdings (user_id, symbol, shares) values (%s, 'ZARK', 10)", (USER,))


def test_refresh_stores_holdings_and_fee(conn: psycopg.Connection[Any]) -> None:
    seed(conn)
    figi = FakeFigi()
    stats = refresh_funds(conn, FakeSec(), figi, NOW)

    # SPY is always asked for, but it is not an active security here, so it is skipped.
    assert stats == {
        "funds": 1,
        "fund_filings_new": 1,
        "fund_positions": 8,
        "fund_positions_unmatched": 5,  # Lilly by OpenFIGI, Broadcom known, Kratos by name
        "fund_fees_new": 1,
        "fund_errors": 0,
    }
    # Broadcom's CUSIP was known, so OpenFIGI was asked about the other 7 only.
    assert len(figi.asked) == 7 and ("ID_CUSIP", "11135F101") not in figi.asked

    matched = dict(
        conn.execute(
            """
            select holding_name, holding_symbol from public.fund_holdings
            where fund_symbol = 'ZARK' and holding_symbol is not null
            """
        ).fetchall()
    )
    assert matched == {
        "ELI LILLY & COMPANY": "ZLLY",
        "BROADCOM INC": "ZAVG",
        "KRATOS DEFENSE & SECURITY SOLUTIONS INC": "ZKTO",
    }
    other = conn.execute(
        "select as_of, accession, other_pct from public.fund_other where fund_symbol = 'ZARK'"
    ).fetchone()
    assert other == (date(2026, 7, 31), NPORT, Decimal("0.88249517771914"))
    fee = conn.execute(
        "select expense_ratio, as_of, accession from public.fund_fees where symbol = 'ZARK'"
    ).fetchone()
    assert fee == (Decimal("0.0075"), date(2026, 11, 24), PROSPECTUS)


def test_refresh_skips_a_filing_already_stored(conn: psycopg.Connection[Any]) -> None:
    seed(conn)
    refresh_funds(conn, FakeSec(), FakeFigi(), NOW)
    figi = FakeFigi()
    again = refresh_funds(conn, FakeSec(), figi, NOW)
    assert again["fund_filings_new"] == 0 and again["fund_fees_new"] == 0
    assert figi.asked == []
    count = conn.execute(
        "select count(*) from public.fund_holdings where fund_symbol = 'ZARK'"
    ).fetchone()
    assert count == (8,)


def test_normalize_name() -> None:
    assert normalize_name("NVIDIA Corp.") == normalize_name("Nvidia Corporation") == "nvidia"
    assert normalize_name("The Walt Disney Company") == "walt disney"
    assert normalize_name("Kratos Defense & Security Solutions, Inc.") == (
        "kratos defense security solutions"
    )
