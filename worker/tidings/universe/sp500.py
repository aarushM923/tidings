"""S&P 500 members and their GICS sectors, from Wikipedia's list (SPEC 8.0 sources table).

The page has one table with id "constituents". Columns are found by their header text, so
a reordered table still parses. A saved copy lives in tests/fixtures/wikipedia/sp500.html.
"""

from __future__ import annotations

from dataclasses import dataclass

from bs4 import BeautifulSoup, Tag

SP500_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"

# The index has about 503 lines (some companies have two share classes). Fewer than this
# means the page changed or was cut short, and the sync stops rather than wipe the flags.
MIN_MEMBERS = 490


@dataclass(frozen=True)
class Sp500Member:
    symbol: str  # in SEC style: BRK-B, not BRK.B
    name: str  # "Alphabet Inc. (Class A)"
    sector: str  # GICS sector, e.g. "Information Technology"
    cik: str | None  # 10 digits, zero-padded


def normalize_symbol(symbol: str) -> str:
    """Wikipedia writes class shares with a dot (BRK.B); the SEC and the app use a dash."""
    return symbol.strip().upper().replace(".", "-")


def _cell_text(cell: Tag) -> str:
    return " ".join(cell.get_text(" ", strip=True).split())


def parse_sp500(html: str) -> list[Sp500Member]:
    """Read every row of the constituents table."""
    soup = BeautifulSoup(html, "lxml")
    table = soup.find("table", id="constituents")
    if not isinstance(table, Tag):
        raise ValueError("No table with id 'constituents' on the S&P 500 page")

    rows = table.find_all("tr")
    headers = [_cell_text(th) for th in rows[0].find_all("th")]

    def column(title: str) -> int:
        for i, header in enumerate(headers):
            if header.lower() == title.lower():
                return i
        raise ValueError(f"S&P 500 table has no {title!r} column (found {headers})")

    i_symbol, i_name = column("Symbol"), column("Security")
    i_sector, i_cik = column("GICS Sector"), column("CIK")

    members = []
    for row in rows[1:]:
        cells = row.find_all("td")
        if len(cells) < len(headers):
            continue  # a spacer or footnote row
        cik = _cell_text(cells[i_cik])
        members.append(
            Sp500Member(
                symbol=normalize_symbol(_cell_text(cells[i_symbol])),
                name=_cell_text(cells[i_name]),
                sector=_cell_text(cells[i_sector]),
                cik=cik.zfill(10) if cik.isdigit() else None,
            )
        )
    return members
