"""A company's recent filings, from data.sec.gov/submissions/CIK##########.json (SPEC 8.2).

The JSON keeps each field as its own list ("form": [...], "accessionNumber": [...]), all in
the same order, newest first. This turns them back into one record per filing.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

ARCHIVES = "https://www.sec.gov/Archives/edgar/data"

# Forms the event pipeline reads (SPEC 9.1). Amendments (8-K/A, 4/A) are left out: they
# correct an earlier filing that already made its event. 10-K and 10-Q are read for their
# risk factors (Phase 10).
WATCHED_FORMS = frozenset({"8-K", "6-K", "4", "10-K", "10-Q"})


@dataclass(frozen=True)
class FilingRef:
    accession: str  # 0000320193-26-000024
    cik: str  # zero-padded to 10 digits
    form: str
    filed_at: datetime  # when SEC accepted it (UTC)
    items: tuple[str, ...]  # 8-K item numbers, like ("2.02", "9.01")
    primary_document: str
    description: str

    @property
    def folder_url(self) -> str:
        return f"{ARCHIVES}/{int(self.cik)}/{self.accession.replace('-', '')}"

    @property
    def index_url(self) -> str:
        """SEC's page for the filing, linked from the app as the source."""
        return f"{self.folder_url}/{self.accession}-index.html"

    def document_url(self, name: str) -> str:
        return f"{self.folder_url}/{name}"

    @property
    def form4_xml_name(self) -> str:
        """The raw Form 4 XML. The listed document is SEC's formatted page, kept in a
        folder like "xslF345X06/"; the XML itself has the same file name one level up."""
        return self.primary_document.rsplit("/", 1)[-1]


def _accepted(value: str) -> datetime:
    # "2026-11-02T21:30:23.000Z"
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def parse_submissions(
    data: dict[str, Any], forms: frozenset[str] = WATCHED_FORMS
) -> list[FilingRef]:
    cik = str(data.get("cik", "")).zfill(10)
    recent = data.get("filings", {}).get("recent", {})
    out = []
    for i, form in enumerate(recent.get("form", [])):
        if form not in forms:
            continue
        items = recent["items"][i] if recent.get("items") else ""
        out.append(
            FilingRef(
                accession=recent["accessionNumber"][i],
                cik=cik,
                form=form,
                filed_at=_accepted(recent["acceptanceDateTime"][i]),
                items=tuple(x.strip() for x in items.split(",") if x.strip()),
                primary_document=recent["primaryDocument"][i],
                description=(recent.get("primaryDocDescription") or [""] * (i + 1))[i] or "",
            )
        )
    return out
