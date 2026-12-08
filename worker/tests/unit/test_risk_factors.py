"""Risk factor changes (SPEC 9.1, Phase 10): finding Item 1A, comparing it with the previous
filing, and the event the tick saves. Real filings are saved under fixtures/sec/10k (styling
and financial tables stripped, gzipped)."""

from __future__ import annotations

import gzip
import json
from datetime import UTC, datetime
from pathlib import Path

from tidings.events.risk import (
    build_risk_event,
    fallback_summary,
    previous_filing,
    reported,
    title,
)
from tidings.llm.client import FakeLLM
from tidings.market.fake import FakeMarket
from tidings.sec.filing_text import FilingDoc
from tidings.sec.risk_factors import RiskDiff, compare, risk_paragraphs, share_found, shingles
from tidings.sec.submissions import FilingRef
from tidings.store import MemoryStore, Watched
from tidings.tick import run_tick

TEN_K = Path(__file__).resolve().parents[1] / "fixtures" / "sec" / "10k"
AAPL = "0000320193"


def html(name: str) -> str:
    return gzip.decompress((TEN_K / name).read_bytes()).decode()


def ref(acc: str, form: str, filed: datetime, doc: str = "doc.htm") -> FilingRef:
    return FilingRef(acc, AAPL, form, filed, (), doc, form)


K_2025 = ref("0000320193-25-000079", "10-K", datetime(2025, 10, 31, 20, 0, tzinfo=UTC),
             "AAPL_10-K_20251031.html.gz")  # fmt: skip
Q_2026 = ref("0000320193-26-000020", "10-Q", datetime(2026, 7, 31, 20, 0, tzinfo=UTC),
             "AAPL_10-Q_20260731.html.gz")  # fmt: skip
K_2026 = ref("0000320193-26-000026", "10-K", datetime(2026, 11, 3, 21, 0, tzinfo=UTC),
             "AAPL_10-K_20261103.html.gz")  # fmt: skip


# --- Finding Item 1A ------------------------------------------------------------------


def test_the_real_section_is_found_not_the_contents_line() -> None:
    paras = risk_paragraphs(html("AAPL_10-K_20261103.html.gz"))
    assert len(paras) == 122
    assert paras[0].startswith("The following summarizes factors that could have a material")
    assert not any(p.lower().startswith(("item 1a", "item 1b", "item 2")) for p in paras)


def test_a_10q_that_lists_only_changes() -> None:
    paras = risk_paragraphs(html("AAPL_10-Q_20260731.html.gz"))
    assert len(paras) == 23
    assert "there have been no material changes" in paras[0]


def test_a_filing_without_item_1a_gives_nothing() -> None:
    assert (
        risk_paragraphs("<html><body><p>Item 2. Properties</p><p>Offices.</p></body></html>") == []
    )


# --- Comparing ------------------------------------------------------------------------


def test_shingles_are_runs_of_five_words() -> None:
    assert len(shingles("one two three four five six")) == 2  # 1-5 and 2-6
    assert shingles("Too short") == {("too", "short")}


def test_share_found_by_hand() -> None:
    # 7 words make 3 five-word phrases; the section holds the first two of them.
    section = shingles("a b c d e f")
    assert share_found("a b c d e f g", section) == 2 / 3


OLD = [
    "Risk Factors",  # a heading: too short to count
    "The Company depends on component suppliers in Asia for most of its 2025 production.",
    "Economic conditions in the United States and Europe affect demand for the products.",
    "The Company faces intense competition in every market where it sells its products today.",
]
NEW = [
    "Risk Factors",
    # Same paragraph, year updated: kept.
    "The Company depends on component suppliers in Asia for most of its 2026 production.",
    # The economic paragraph split in two by a page break: kept.
    "Economic conditions in the United States",
    "and Europe affect demand for the products.",
    # New.
    "New export rules on advanced chips may limit sales of certain devices in some countries.",
]


def test_compare_by_hand() -> None:
    diff = compare(OLD, NEW)
    assert diff.added == [NEW[4]]
    assert diff.removed == [OLD[3]]
    assert diff.kept == 3  # NEW[1] and both halves of the split paragraph (40+ characters each)


def test_the_same_section_has_no_changes() -> None:
    paras = risk_paragraphs(html("AAPL_10-K_20261103.html.gz"))
    assert not compare(paras, paras).changed


def test_apple_10k_2026_against_2025() -> None:
    diff = compare(
        risk_paragraphs(html("AAPL_10-K_20251031.html.gz")),
        risk_paragraphs(html("AAPL_10-K_20261103.html.gz")),
    )
    assert (len(diff.added), len(diff.removed)) == (24, 2)
    assert any("artificial intelligence agents" in p for p in diff.added)


def test_microsoft_10q_reports_only_additions() -> None:
    new = ref("x", "10-Q", datetime(2026, 10, 28, tzinfo=UTC))
    diff = reported(
        new,
        compare(
            risk_paragraphs(html("MSFT_10-Q_20260429.html.gz")),
            risk_paragraphs(html("MSFT_10-Q_20261028.html.gz")),
        ),
    )
    assert len(diff.added) == 29
    assert diff.removed == []


# --- Which filing it is compared with -----------------------------------------------------


def test_a_10k_is_compared_with_the_previous_10k() -> None:
    assert previous_filing(K_2026, [K_2026, Q_2026, K_2025]) == K_2025


def test_a_10q_is_compared_with_the_latest_10k_or_10q() -> None:
    q3 = ref("q3", "10-Q", datetime(2026, 7, 31, tzinfo=UTC))
    q1 = ref("q1", "10-Q", datetime(2027, 1, 30, tzinfo=UTC))
    assert previous_filing(q1, [q1, K_2026, q3]) == K_2026
    assert previous_filing(q3, [q3]) is None


# --- The event -------------------------------------------------------------------------


def test_titles() -> None:
    assert (
        title(RiskDiff(["a"] * 24, ["b"] * 2, 0))
        == "Risk factors changed: 24 new paragraphs, 2 removed"
    )
    assert title(RiskDiff(["a"], [], 0)) == "Risk factors changed: 1 new paragraph"
    assert title(RiskDiff([], ["b"], 0)) == "Risk factors changed: 1 paragraph removed"


def test_fallback_text_has_only_counts_and_dates() -> None:
    text = fallback_summary(K_2026, K_2025, RiskDiff(["a"] * 24, ["b"] * 2, 0))
    assert text == (
        "The risk factors section of the 10-K filed Nov 3, 2026 has 24 new paragraphs and 2 "
        "removed, compared with the 10-K filed Oct 31, 2025."
    )


def test_the_event_shape() -> None:
    e = build_risk_event(K_2026, K_2025, "AAPL", RiskDiff(["a"], ["b"], 5), None, None)
    assert (e.kind, e.tier, e.dedupe_key) == (
        "risk_factors_changed",
        2,
        "risk_factors_changed:" + K_2026.accession,
    )
    assert e.numbers == [
        ("Form", "10-K"),
        ("New paragraphs", "1"),
        ("Removed paragraphs", "1"),
        ("Compared with", "10-K filed Oct 31, 2025"),
    ]
    assert [s.url for s in e.sources] == [K_2026.index_url, K_2025.index_url]


# --- In the tick ----------------------------------------------------------------------------


class TenKSec:
    def submissions(self, cik: str, now: datetime) -> list[FilingRef]:
        return [K_2026, Q_2026, K_2025]

    def filing_index(self, ref: FilingRef, now: datetime) -> list[FilingDoc]:
        return []

    def document(self, ref: FilingRef, name: str, now: datetime) -> str:
        return html(name)


def summary_answer(prompt: str) -> str:
    # Paragraph numbers follow the prompt; [1] is the first added paragraph.
    return json.dumps(
        {"text": "Apple added risks about artificial intelligence competition.", "source_ids": [1]}
    )


def test_the_tick_saves_one_event_for_a_new_10k() -> None:
    store = MemoryStore(securities=[Watched("AAPL", "Apple Inc.", "Apple", "stock", AAPL)])
    now = datetime(2026, 11, 4, 13, 0, tzinfo=UTC)  # Wednesday 8:00 in New York
    run_tick(
        store, FakeMarket(quotes={}, news={}), TenKSec(), FakeLLM(responder=summary_answer), now
    )
    event = store.events["risk_factors_changed:" + K_2026.accession]
    assert event.title == "Risk factors changed: 24 new paragraphs, 2 removed"
    assert event.summary == "Apple added risks about artificial intelligence competition."
    assert K_2026.accession in store.filings
    # The 2025 10-K is outside the 7-day window: read for the comparison, not saved as new.
    assert K_2025.accession not in store.filings
    # A second tick adds nothing.
    before = dict(store.events)
    run_tick(
        store, FakeMarket(quotes={}, news={}), TenKSec(), FakeLLM(responder=summary_answer), now
    )
    assert store.events == before
