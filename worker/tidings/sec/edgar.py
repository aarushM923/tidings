"""SEC EDGAR client (SPEC 8.2).

The SEC asks every automated client to say who it is in the User-Agent header, with a
contact email, and to stay under 10 requests a second; this client stays at 5. Every download
is kept under worker/data/cache/sec/ so a rerun does not fetch it again. Filing documents
never change once filed, so they are kept for good; a company's filing list is kept for 10
minutes.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
from lxml import etree

from tidings.config import APP_NAME, DATA_DIR
from tidings.http import cached_get_text
from tidings.market.ratelimit import RateLimiter
from tidings.sec.filing_text import FilingDoc, parse_index
from tidings.sec.submissions import FilingRef, parse_submissions

TICKERS_EXCHANGE_URL = "https://www.sec.gov/files/company_tickers_exchange.json"
# Every mutual fund and ETF share class: its ticker, the trust's CIK, the series (one fund
# inside the trust) and the class (one kind of share of that fund). Used by the check-up
# (SPEC 19.3).
TICKERS_MF_URL = "https://www.sec.gov/files/company_tickers_mf.json"
# EDGAR's filing list for one fund series, as an Atom feed. A trust like iShares Trust files
# for hundreds of funds under one CIK, so its own filing list holds thousands of N-PORTs;
# asking by series id returns only the filings tagged with that one fund. `type` matches the
# start of the form name, so NPORT-P also returns NPORT-P/A; the parser keeps exact matches.
SERIES_FEED_URL = (
    "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={series_id}"
    "&type={form}&dateb=&owner=include&count=40&output=atom"
)
SEC_CACHE_DIR = DATA_DIR / "cache" / "sec"

SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
COMPANYFACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
# Company facts change only when the company files; a month-old copy is fine for the model,
# which reruns monthly and only uses facts filed before each month-end.
COMPANYFACTS_MAX_AGE = timedelta(days=20)

# The ticker list changes a little every day; a day-old copy is fine for a weekly job.
TICKER_LIST_MAX_AGE = timedelta(hours=20)
# The tick job runs every 15 minutes; a 10-minute-old filing list is never reused by the next
# run but saves a second download within one run.
SUBMISSIONS_MAX_AGE = timedelta(minutes=10)
# Fund holdings and fees refresh in the weekly Sunday sync (SPEC 19.3), so a copy from
# earlier the same day is fine.
FUND_LIST_MAX_AGE = timedelta(hours=20)
FOREVER = timedelta(days=36500)
REQUESTS_PER_SECOND = 5


_ATOM = "{http://www.w3.org/2005/Atom}"
# The feed is from the internet: never fetch what it points to and never expand entities.
_FEED_PARSER = etree.XMLParser(resolve_entities=False, no_network=True, recover=True)


def parse_series_feed(xml: str, form: str) -> list[FilingRef]:
    """Filings of one form from a series Atom feed (SERIES_FEED_URL), newest first.

    The feed lists some filings twice (once per share class, it seems), so repeats are
    dropped. The feed does not name the main document, so `primary_document` is left empty;
    callers ask for the file they need by name (N-PORT is always primary_doc.xml) or read the
    filing index.
    """
    # lxml refuses a text string that still carries its <?xml encoding=...?> line, and the
    # text is already decoded, so the line is removed first.
    text = re.sub(r"^\s*<\?xml[^>]*\?>", "", xml, count=1)
    root = etree.fromstring(text, _FEED_PARSER)
    if root is None:
        return []
    cik = (root.findtext(f"{_ATOM}company-info/{_ATOM}cik") or "").strip().zfill(10)
    out: list[FilingRef] = []
    seen: set[str] = set()
    for entry in root.iter(f"{_ATOM}entry"):
        content = entry.find(f"{_ATOM}content")
        if content is None:
            continue
        accession = (content.findtext(f"{_ATOM}accession-number") or "").strip()
        filing_type = (content.findtext(f"{_ATOM}filing-type") or "").strip()
        if not accession or filing_type != form or accession in seen:
            continue
        seen.add(accession)
        # <updated> is the time EDGAR accepted the filing, with its UTC offset, for example
        # 2026-11-24T15:07:27-05:00. Fall back to the filing date at midnight UTC.
        updated = (entry.findtext(f"{_ATOM}updated") or "").strip()
        filed = (content.findtext(f"{_ATOM}filing-date") or "").strip()
        filed_at = (
            datetime.fromisoformat(updated).astimezone(UTC)
            if updated
            else datetime.fromisoformat(filed).replace(tzinfo=UTC)
        )
        out.append(
            FilingRef(
                accession=accession,
                cik=cik,
                form=filing_type,
                filed_at=filed_at,
                items=(),
                primary_document="",
                description=(content.findtext(f"{_ATOM}form-name") or "").strip(),
            )
        )
    return out


def make_client(contact_email: str) -> httpx.Client:
    """An httpx client with the User-Agent the SEC requires."""
    return httpx.Client(
        headers={"User-Agent": f"{APP_NAME} {contact_email}"},
        timeout=30.0,
        follow_redirects=True,
    )


class Edgar:
    def __init__(
        self,
        client: httpx.Client,
        *,
        cache_dir: Path = SEC_CACHE_DIR,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._client = client
        self._cache_dir = cache_dir
        self._sleep = sleep
        self._limiter = RateLimiter(REQUESTS_PER_SECOND, 1.0, sleep=sleep)
        self.downloads = 0  # requests that went to SEC (cache hits do not count)

    def _get(self, url: str, cache_file: Path, max_age: timedelta, now: datetime) -> str:
        fresh = (
            cache_file.exists()
            and now - datetime.fromtimestamp(cache_file.stat().st_mtime, tz=now.tzinfo) < max_age
        )
        if not fresh:
            self._limiter.wait()
            self.downloads += 1
        return cached_get_text(
            self._client, url, cache_file, max_age=max_age, now=now, sleep=self._sleep
        )

    def company_tickers_exchange(self, now: datetime) -> dict[str, Any]:
        """Every SEC filer's ticker, name, CIK and exchange."""
        text = cached_get_text(
            self._client,
            TICKERS_EXCHANGE_URL,
            self._cache_dir / "company_tickers_exchange.json",
            max_age=TICKER_LIST_MAX_AGE,
            now=now,
            sleep=self._sleep,
        )
        data: dict[str, Any] = json.loads(text)
        return data

    def submissions(self, cik: str, now: datetime) -> list[FilingRef]:
        """The company's recent 8-K, 6-K, Form 4, 10-K and 10-Q filings, newest first."""
        cik10 = cik.zfill(10)
        text = self._get(
            SUBMISSIONS_URL.format(cik=cik10),
            self._cache_dir / "submissions" / f"CIK{cik10}.json",
            SUBMISSIONS_MAX_AGE,
            now,
        )
        return parse_submissions(json.loads(text))

    def companyfacts(self, cik: str, now: datetime) -> dict[str, Any]:
        """Every XBRL number the company has reported (SPEC 8.2), for the Ideas model."""
        cik10 = cik.zfill(10)
        text = self._get(
            COMPANYFACTS_URL.format(cik=cik10),
            self._cache_dir / "companyfacts" / f"CIK{cik10}.json",
            COMPANYFACTS_MAX_AGE,
            now,
        )
        data: dict[str, Any] = json.loads(text)
        return data

    def filing_index(self, ref: FilingRef, now: datetime) -> list[FilingDoc]:
        """The documents inside one filing (the form and its attachments)."""
        text = self._get(
            ref.index_url, self._cache_dir / "filings" / ref.accession / "index.html", FOREVER, now
        )
        return parse_index(text)

    def document(self, ref: FilingRef, name: str, now: datetime) -> str:
        """One document of a filing, by file name."""
        return self._get(
            ref.document_url(name),
            self._cache_dir / "filings" / ref.accession / name.replace("/", "_"),
            FOREVER,
            now,
        )

    # --- funds (SPEC 19.3) -----------------------------------------------------------------

    def company_tickers_mf(self, now: datetime) -> dict[str, Any]:
        """Every fund share class's ticker, trust CIK, series id and class id."""
        text = self._get(
            TICKERS_MF_URL, self._cache_dir / "company_tickers_mf.json", FUND_LIST_MAX_AGE, now
        )
        data: dict[str, Any] = json.loads(text)
        return data

    def fund_filings(self, cik: str, now: datetime, forms: frozenset[str]) -> list[FilingRef]:
        """A trust's recent filings of the given forms (for example NPORT-P), newest first.

        Reads the same filing list as `submissions`, kept in the same cache file. It holds
        about the last 1,000 filings, which for a very large trust is under a year.
        """
        cik10 = cik.zfill(10)
        text = self._get(
            SUBMISSIONS_URL.format(cik=cik10),
            self._cache_dir / "submissions" / f"CIK{cik10}.json",
            SUBMISSIONS_MAX_AGE,
            now,
        )
        return parse_submissions(json.loads(text), forms)

    def series_filings(self, series_id: str, form: str, now: datetime) -> list[FilingRef]:
        """The newest (up to 40) filings of one form tagged with one fund series."""
        text = self._get(
            SERIES_FEED_URL.format(series_id=series_id, form=form),
            self._cache_dir / "series" / f"{series_id}_{form.replace('/', '_')}.xml",
            FUND_LIST_MAX_AGE,
            now,
        )
        return parse_series_feed(text, form)
