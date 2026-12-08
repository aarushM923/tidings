"""Fund data for the portfolio check-up (SPEC 19.3).

- `nport`: which fund a ticker is, and what the fund holds (Form N-PORT-P).
- `fees`: what a fund share class costs a year (prospectus risk/return XBRL in a 485BPOS).
- `figi`: turning a holding's CUSIP or ISIN into a ticker (OpenFIGI).

None of this reads any user data. The check-up job combines it with a user's holdings.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from tidings.sec.filing_text import FilingDoc
from tidings.sec.submissions import FilingRef


class FundFilingSource(Protocol):
    """What the fund readers need from SEC EDGAR. `tidings.sec.edgar.Edgar` is the real one;
    tests pass a small fake that serves saved files."""

    def series_filings(self, series_id: str, form: str, now: datetime) -> list[FilingRef]: ...

    def fund_filings(self, cik: str, now: datetime, forms: frozenset[str]) -> list[FilingRef]: ...

    def filing_index(self, ref: FilingRef, now: datetime) -> list[FilingDoc]: ...

    def document(self, ref: FilingRef, name: str, now: datetime) -> str: ...


def candidate_filings(
    sec: FundFilingSource, cik: str, series_id: str, form: str, now: datetime
) -> list[FilingRef]:
    """Filings of `form` that may belong to the fund, newest first.

    Asking by series id gives only that fund's filings. A unit investment trust like SPY has
    no series id, and the series list can come back empty, so then the trust's whole filing
    list is used and the caller checks each filing really is for this fund.
    """
    refs = sec.series_filings(series_id, form, now) if series_id else []
    if not refs:
        refs = sec.fund_filings(cik, now, frozenset({form}))
    # Newest first, whatever order the source used.
    return sorted(refs, key=lambda r: r.filed_at, reverse=True)
