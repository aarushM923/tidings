"""The tick job end to end with fakes: fake quotes and news, real saved SEC filings, a fake
LLM and the in-memory store. The main check is SPEC 9.5: a second run adds nothing."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from tidings.llm.client import FakeLLM
from tidings.llm.prompts import NO_NEWS
from tidings.market.base import NewsItem, Quote
from tidings.market.fake import FakeMarket
from tidings.sec.filing_text import FilingDoc, parse_index
from tidings.sec.submissions import FilingRef
from tidings.store import MemoryStore, Watched
from tidings.tick import run_tick

SEC = Path(__file__).resolve().parents[1] / "fixtures" / "sec"
NOW = datetime(2026, 12, 8, 15, 30, tzinfo=UTC)  # Tuesday 10:30 in New York, market open
NVDA_CIK, MSFT_CIK = "0001045810", "0000789019"


def ref(
    acc: str, cik: str, form: str, filed: datetime, items: tuple[str, ...], doc: str
) -> FilingRef:
    return FilingRef(acc, cik, form, filed, items, doc, form)


FILINGS = {
    NVDA_CIK: [
        ref("0001045810-26-000090", NVDA_CIK, "8-K", datetime(2026, 12, 7, 22, 15, tzinfo=UTC),
            ("5.02", "9.01"), "nvda-20261122.htm"),
        ref("0001696841-26-000016", NVDA_CIK, "4", datetime(2026, 12, 4, 21, 0, tzinfo=UTC),
            (), "xslF345X06/form4.xml"),
        # Older than 7 days: history, not news. FakeSec fails the test if it is fetched.
        ref("0001045810-26-000069", NVDA_CIK, "8-K", datetime(2026, 11, 1, 20, 0, tzinfo=UTC),
            ("1.01",), "nvda-20260817.htm"),
    ],
    MSFT_CIK: [
        ref("0001193125-26-448357", MSFT_CIK, "8-K", datetime(2026, 12, 5, 21, 30, tzinfo=UTC),
            ("5.02",), "d177209d8k.htm"),
        ref("0000789019-26-000234", MSFT_CIK, "4", datetime(2026, 12, 3, 22, 0, tzinfo=UTC),
            (), "xslF345X06/form4.xml"),
    ],
}  # fmt: skip


class FakeSec:
    """Serves the saved filings and counts downloads."""

    def __init__(self) -> None:
        self.fetched: list[str] = []

    def submissions(self, cik: str, now: datetime) -> list[FilingRef]:
        return FILINGS.get(cik, [])

    def filing_index(self, ref: FilingRef, now: datetime) -> list[FilingDoc]:
        self.fetched.append(f"{ref.accession}/index")
        return parse_index((SEC / "8k" / f"{ref.accession}-index.html").read_text())

    def document(self, ref: FilingRef, name: str, now: datetime) -> str:
        if ref.filed_at < datetime(2026, 12, 1, tzinfo=UTC):
            pytest.fail(f"fetched {ref.accession}, which is outside the 7-day window")
        self.fetched.append(f"{ref.accession}/{name}")
        if ref.form == "4":
            [path] = (SEC / "form4").glob(f"*_{ref.accession}.xml")
            return path.read_text()
        path = SEC / "8k" / ref.accession / name
        # Some press releases were not saved; an empty page stands in for them.
        return path.read_text() if path.exists() else "<html><body></body></html>"


def news(vid: str, headline: str, source: str, at: datetime) -> NewsItem:
    return NewsItem("NVDA", vid, headline, source, f"https://news.test/{vid}", at)


NVDA_NEWS = [
    news("1", "Nvidia names new head of sales", "Bloomberg", datetime(2026, 12, 7, 20, tzinfo=UTC)),
    news("2", "Nvidia falls after report of new China export limits", "Reuters",
         datetime(2026, 12, 8, 13, tzinfo=UTC)),
    news("3", "Chip stocks slide as yields climb", "Reuters",
         datetime(2026, 12, 8, 14, tzinfo=UTC)),
]  # fmt: skip


def answer(prompt: str) -> str:
    """The fake model. Headlines are numbered oldest first, so the export story is [2]."""
    if prompt.startswith("You explain stock moves"):
        text, ids = "Nvidia fell after a report of new China export limits.", [2]
    elif "Microsoft" in prompt:
        text, ids = "Microsoft said a director will leave its board.", [2]
    else:
        text, ids = (
            "Nvidia reinstated Jen-Hsun Huang as President and Chief Executive Officer.",
            [2],
        )
    return json.dumps({"text": text, "source_ids": ids})


def quote(symbol: str, price: str, prev: str) -> Quote:
    return Quote(symbol, Decimal(price), Decimal(prev), datetime(2026, 12, 8, 15, 25, tzinfo=UTC))


def setup() -> tuple[MemoryStore, FakeMarket, FakeSec, FakeLLM]:
    store = MemoryStore(
        securities=[
            Watched("MSFT", "Microsoft Corp", "Microsoft", "stock", MSFT_CIK),
            Watched("NVDA", "NVIDIA Corp", "Nvidia", "stock", NVDA_CIK),
            Watched("SPY", "SPDR S&P 500 ETF Trust", "SPDR S&P 500 ETF Trust", "etf", None),
        ]
    )
    market = FakeMarket(
        quotes={
            "NVDA": quote("NVDA", "188.00", "200.00"),  # -6.0%: an event
            "MSFT": quote("MSFT", "500.00", "495.00"),  # +1.0%: under 2%, no event
            "SPY": quote("SPY", "600.00", "609.00"),  # -1.48%: over 1% for a fund
        },
        news={"NVDA": NVDA_NEWS},
    )
    return store, market, FakeSec(), FakeLLM(responder=answer)


def test_first_run_creates_each_event_once() -> None:
    store, market, sec, llm = setup()
    stats = run_tick(store, market, sec, llm, NOW)

    assert sorted(store.events) == [
        "filing_8k:0001045810-26-000090",
        "filing_8k:0001193125-26-448357",
        "insider_sell:0000789019-26-000234",
        "insider_sell:0001696841-26-000016",
        "price_move:NVDA:2026-12-08",
        "price_move:SPY:2026-12-08",
    ]
    assert stats["quotes"] == 3
    # Each quote is also kept as an intraday price, at the time of its last trade.
    assert sorted(store.intraday) == [
        (s, datetime(2026, 12, 8, 15, 25, tzinfo=UTC)) for s in ("MSFT", "NVDA", "SPY")
    ]
    assert stats["events"] == {"new": 6, "updated": 0, "same": 0}
    assert stats["llm_calls"] == 3  # the NVDA reason and two 8-K summaries
    assert stats["errors"] == []
    # News is fetched only for the symbols that moved.
    assert [c for c in market.calls if c[0] == "company_news"] == [
        ("company_news", "NVDA"),
        ("company_news", "SPY"),
    ]

    nvda = store.events["price_move:NVDA:2026-12-08"]
    assert nvda.title == "Down 6.0% to $188.00"
    assert nvda.summary == "Nvidia fell after a report of new China export limits."
    assert [s.name for s in nvda.sources] == ["Reuters"]  # only the headline it cited
    # The sector headline does not name Nvidia, so it is filtered out and not stored.
    assert sorted(v for (_, v) in store.news) == ["1", "2"]

    spy = store.events["price_move:SPY:2026-12-08"]
    assert spy.title == "Down 1.5% to $600.00"
    assert spy.summary == NO_NEWS

    ceo = store.events["filing_8k:0001045810-26-000090"]
    assert ceo.tier == 1
    assert ceo.summary.startswith("Nvidia reinstated Jen-Hsun Huang")
    assert ceo.llm_meta is not None and ceo.llm_meta["prompt_version"] == "FILING_SUMMARY_V1"
    assert store.events["filing_8k:0001193125-26-448357"].tier == 2

    assert store.quotes[("MSFT", NOW.date())] == (Decimal("500.00"), Decimal("495.00"))
    assert len(store.filings) == 4
    assert store.filings["0001045810-26-000090"][2]  # the 8-K text is kept for later
    assert store.filings["0000789019-26-000234"][2] is None  # Form 4s keep no text


def test_second_run_adds_nothing() -> None:
    store, market, sec, llm = setup()
    run_tick(store, market, sec, llm, NOW)
    before = (dict(store.events), len(llm.prompts), len(sec.fetched), len(store.news))

    stats = run_tick(store, market, sec, llm, NOW)

    assert stats["events"] == {"new": 0, "updated": 0, "same": 2}  # the two price moves
    assert stats["llm_calls"] == 0
    assert stats["filings"] == 0
    assert (dict(store.events), len(llm.prompts), len(sec.fetched), len(store.news)) == before


def test_the_llm_is_asked_again_only_at_a_new_level() -> None:
    store, market, sec, llm = setup()
    run_tick(store, market, sec, llm, NOW)
    asked = len(llm.prompts)

    # -7.0% is still level 3 at the 2% setting: new numbers, same reason, no new question.
    market.quotes["NVDA"] = quote("NVDA", "186.00", "200.00")
    stats = run_tick(store, market, sec, llm, NOW)
    assert stats["events"]["updated"] == 1
    assert store.events["price_move:NVDA:2026-12-08"].title == "Down 7.0% to $186.00"
    assert len(llm.prompts) == asked

    # -8.0% reaches level 4: the reason is checked again.
    market.quotes["NVDA"] = quote("NVDA", "184.00", "200.00")
    run_tick(store, market, sec, llm, NOW)
    assert len(llm.prompts) == asked + 1


def test_bad_llm_answers_fall_back_to_the_template() -> None:
    store, market, sec, _ = setup()
    made_up = json.dumps({"text": "Nvidia fell 9% on export limits.", "source_ids": [2]})
    llm = FakeLLM(responder=lambda _prompt: made_up)
    run_tick(store, market, sec, llm, NOW)
    assert store.events["price_move:NVDA:2026-12-08"].summary == "NVDA is down 6.0% today."
    assert store.events["filing_8k:0001045810-26-000090"].summary == (
        "Filed an 8-K covering Item 5.02 (officer or director change)."
    )


def test_no_llm_key_still_makes_events() -> None:
    store, market, sec, _ = setup()
    run_tick(store, market, sec, None, NOW)
    assert store.events["price_move:NVDA:2026-12-08"].summary == "NVDA is down 6.0% today."
    assert store.events["price_move:NVDA:2026-12-08"].llm_meta["fallback"] is True  # type: ignore[index]


def test_before_the_open_only_filings_are_checked() -> None:
    store, market, sec, llm = setup()
    early = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)  # 7:00 in New York
    stats = run_tick(store, market, sec, llm, early)
    assert stats["quotes"] == 0
    assert not any(c[0] == "quote" for c in market.calls)
    assert len(store.filings) == 4


def test_weekend_does_nothing() -> None:
    store, market, sec, llm = setup()
    saturday = datetime(2026, 12, 12, 15, 30, tzinfo=UTC)
    assert run_tick(store, market, sec, llm, saturday) == {"skipped": "outside the tick window"}
    assert market.calls == [] and store.events == {}


def test_a_broken_filing_does_not_stop_the_rest() -> None:
    store, market, sec, llm = setup()
    broken = FILINGS[MSFT_CIK][0]
    original = sec.document

    def document(ref: FilingRef, name: str, now: datetime) -> str:
        if ref is broken:
            raise RuntimeError("SEC returned 503")
        return original(ref, name, now)

    sec.document = document  # type: ignore[method-assign]
    stats = run_tick(store, market, sec, llm, NOW)
    assert stats["errors"] == ["filings MSFT: SEC returned 503"]
    assert "filing_8k:0001045810-26-000090" in store.events  # NVDA still went through
    # The broken filing is not marked as stored, so the next tick tries it again.
    assert broken.accession not in store.filings


def test_a_found_reason_is_not_replaced_by_no_news() -> None:
    store, market, sec, llm = setup()
    run_tick(store, market, sec, llm, NOW)
    reason = store.events["price_move:NVDA:2026-12-08"].summary

    # A new headline arrives and the model now says nothing clearly explains the move.
    market.news["NVDA"] = [
        *NVDA_NEWS,
        news("4", "Nvidia shares active in midday trade", "Reuters",
             datetime(2026, 12, 8, 15, tzinfo=UTC)),
    ]  # fmt: skip
    no_news = json.dumps({"text": NO_NEWS, "source_ids": []})
    run_tick(store, market, sec, FakeLLM(responder=lambda _p: no_news), NOW)
    kept = store.events["price_move:NVDA:2026-12-08"]
    assert kept.summary == reason
    assert [s.name for s in kept.sources] == ["Reuters"]

    # After a reversal the old reason no longer fits, so the new answer is used.
    market.quotes["NVDA"] = quote("NVDA", "212.00", "200.00")
    run_tick(store, market, sec, FakeLLM(responder=lambda _p: no_news), NOW)
    assert store.events["price_move:NVDA:2026-12-08"].summary == NO_NEWS


def test_old_intraday_prices_are_pruned() -> None:
    store, market, sec, llm = setup()
    old = datetime(2026, 11, 27, 15, 0, tzinfo=UTC)  # 11 days before NOW
    store.intraday[("NVDA", old)] = Decimal("200.00")
    store.intraday[("NVDA", NOW - timedelta(days=9))] = Decimal("199.00")
    run_tick(store, market, sec, llm, NOW)
    assert ("NVDA", old) not in store.intraday
    assert ("NVDA", NOW - timedelta(days=9)) in store.intraday
