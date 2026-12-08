"""Parsing the SEC and S&P 500 lists and merging them into the securities table.

Fixtures (saved 2026-12-08):
- tests/fixtures/sec/company_tickers_exchange.json: 34 hand-picked rows of the SEC list,
  one for each case the parser handles.
- tests/fixtures/wikipedia/sp500.html: the full constituents table, 503 rows.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

from tidings.universe.securities import (
    SecRow,
    Security,
    build_universe,
    is_common_listing,
    parse_sec_tickers,
)
from tidings.universe.sp500 import Sp500Member, normalize_symbol, parse_sp500

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


@pytest.fixture(scope="module")
def sec_rows() -> list[SecRow]:
    data = json.loads((FIXTURES / "sec" / "company_tickers_exchange.json").read_text())
    return parse_sec_tickers(data)


@pytest.fixture(scope="module")
def sp500() -> list[Sp500Member]:
    return parse_sp500((FIXTURES / "wikipedia" / "sp500.html").read_text())


@pytest.fixture(scope="module")
def universe(sec_rows: list[SecRow], sp500: list[Sp500Member]) -> dict[str, Security]:
    return {s.symbol: s for s in build_universe(sec_rows, sp500)}


# --- SEC list --------------------------------------------------------------------------
def test_sec_rows_parse(sec_rows: list[SecRow]) -> None:
    assert len(sec_rows) == 34
    apple = sec_rows[0]
    assert (apple.cik, apple.name, apple.ticker, apple.exchange) == (
        "0000320193",  # 320193 padded to 10 digits
        "Apple Inc.",
        "AAPL",
        "Nasdaq",
    )


@pytest.mark.parametrize(
    ("ticker", "exchange", "kept"),
    [
        ("AAPL", "Nasdaq", True),
        ("BRK-B", "NYSE", True),  # class B shares
        ("MOG-A", "NYSE", True),
        ("CBOE", "CBOE", True),
        ("ET", "TXSE", True),
        ("GOOGL", "Nasdaq", True),  # five letters, but L is not a share-type letter
        ("BAC-PB", "NYSE", False),  # preferred
        ("ETI-P", "NYSE", False),  # preferred
        ("OXY-WT", "NYSE", False),  # warrant
        ("TONT-UN", "NYSE", False),  # unit
        ("PSNYW", "Nasdaq", False),  # Nasdaq warrant
        ("HCACU", "Nasdaq", False),  # Nasdaq unit
        ("GENVR", "Nasdaq", False),  # Nasdaq right
        ("CYATY", "OTC", False),  # over the counter only
        ("CORE", None, False),  # no exchange listed
        ("TOOLONGSYMBOL", "NYSE", False),  # the database would reject it
    ],
)
def test_is_common_listing(ticker: str, exchange: str | None, kept: bool) -> None:
    assert is_common_listing(ticker, exchange) is kept


# --- S&P 500 list -----------------------------------------------------------------------
def test_sp500_has_every_member_and_eleven_sectors(sp500: list[Sp500Member]) -> None:
    assert len(sp500) == 503
    assert len({m.symbol for m in sp500}) == 503
    sectors = Counter(m.sector for m in sp500)
    assert len(sectors) == 11
    assert sectors["Information Technology"] == 76
    assert sectors["Financials"] == 77


def test_sp500_rows(sp500: list[Sp500Member]) -> None:
    by_symbol = {m.symbol: m for m in sp500}
    assert by_symbol["AAPL"] == Sp500Member(
        "AAPL", "Apple Inc.", "Information Technology", "0000320193"
    )
    # Wikipedia writes BRK.B; the parser stores the SEC form.
    assert by_symbol["BRK-B"].name == "Berkshire Hathaway"
    assert "BRK.B" not in by_symbol


def test_normalize_symbol() -> None:
    assert normalize_symbol(" brk.b ") == "BRK-B"


def test_missing_table_is_an_error() -> None:
    with pytest.raises(ValueError, match="constituents"):
        parse_sp500("<html><body><table id='other'></table></body></html>")


# --- merged universe --------------------------------------------------------------------
def test_universe_size(universe: dict[str, Security]) -> None:
    # 34 SEC rows - 9 dropped = 25 kept. 12 S&P members are among them (AAPL NVDA MSFT
    # GOOGL GOOG AMZN BRK-B BF-B JPM KO MMM CBOE), so 503 - 12 = 491 more come from the
    # S&P list. 38 popular ETFs minus the 3 already in the SEC fixture (SPY DIA GLD) = 35.
    # Total 25 + 491 + 35 = 551.
    assert len(universe) == 551


def test_sp500_member_uses_wikipedia_name_and_sector(universe: dict[str, Security]) -> None:
    assert universe["AAPL"] == Security(
        symbol="AAPL",
        name="Apple Inc.",
        short_name="Apple",
        cik="0000320193",
        kind="stock",
        exchange="Nasdaq",
        sector="Information Technology",
        in_sp500=True,
    )
    assert universe["GOOG"].name == "Alphabet Inc. (Class C)"
    assert universe["GOOG"].short_name == "Alphabet"


def test_other_class_of_a_member_is_not_flagged(universe: dict[str, Security]) -> None:
    # Only class B Berkshire is in the index.
    assert universe["BRK-B"].in_sp500 is True
    assert universe["BRK-A"].in_sp500 is False
    assert universe["BRK-A"].name == "Berkshire Hathaway Inc"


def test_adrs(universe: dict[str, Security]) -> None:
    for symbol, name in [("INFY", "Infosys"), ("HDB", "HDFC Bank"), ("MMYT", "MakeMyTrip")]:
        assert universe[symbol].kind == "adr"
        assert universe[symbol].name == name
    assert universe["RDY"].name == "Dr. Reddy's Laboratories"
    # Other foreign companies stay plain stocks until a filing parser says otherwise.
    assert universe["TSM"].kind == "stock"
    assert universe["TSM"].name == "Taiwan Semiconductor Manufacturing Co Ltd"


def test_etfs(universe: dict[str, Security]) -> None:
    assert universe["SPY"].kind == "etf"
    assert universe["SPY"].name == "SPDR S&P 500 ETF"
    assert universe["SPY"].cik == "0000884394"
    # Found by the word ETF in the SEC name.
    assert universe["MDY"].kind == "etf"
    # GLD has no "ETF" in its SEC name but is on the popular list.
    assert universe["GLD"].kind == "etf"
    assert universe["GLD"].name == "SPDR Gold Shares"
    # Not in the SEC list at all: added from the popular list.
    assert universe["QQQ"] == Security(
        symbol="QQQ",
        name="Invesco QQQ Trust",
        short_name="Invesco QQQ Trust",
        cik=None,
        kind="etf",
        exchange="Nasdaq",
        sector=None,
        in_sp500=False,
    )


def test_dropped_rows_are_absent(universe: dict[str, Security]) -> None:
    for symbol in ["BAC-PB", "JPM-PC", "PSNYW", "HCACU", "GENVR", "OXY-WT", "TONT-UN"]:
        assert symbol not in universe
    assert "CYATY" not in universe  # OTC
    assert "CORE" not in universe  # no exchange


def test_member_missing_from_sec_list_is_still_added(universe: dict[str, Security]) -> None:
    # XOM is not in the small SEC fixture, so it comes only from the S&P list.
    xom = universe["XOM"]
    assert xom.in_sp500 is True
    assert xom.sector == "Energy"
    assert xom.exchange is None
    # The CIK as the saved table lists it (fixture line 1659).
    assert xom.cik == "0002115436"


def test_every_symbol_fits_the_database_check(universe: dict[str, Security]) -> None:
    import re

    assert all(re.fullmatch(r"[A-Z0-9.\-]{1,10}", s) for s in universe)
