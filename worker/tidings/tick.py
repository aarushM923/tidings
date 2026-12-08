"""The tick job (SPEC 9.5): every 15 minutes, 6:00 to 22:00 New York time on weekdays.

1. Prices, during market hours only: a quote for every watched symbol, saved to
   quotes_daily, and the day's price_move event when the move is big enough.
2. News for the symbols that moved, filtered (9.3), and the LLM's one-line reason (9.4).
3. New SEC filings for watched companies: 8-K and 6-K with an LLM summary, Form 4 as
   insider events, 10-K and 10-Q compared with the previous filing's risk factors.
4. Dispatch of tier 1 events. Off until Phase 4.

Running it twice in a row changes nothing the second time: events are keyed by dedupe_key,
filings by accession number, and the LLM is asked again only when its input changed.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Protocol

from tidings.backfill import HistorySource, backfill_closes
from tidings.clock import in_price_window, in_tick_window, to_ny
from tidings.events.filings import build_filing_event, describe_6k, describe_8k
from tidings.events.fmt import money, pct
from tidings.events.insiders import build_insider_events
from tidings.events.model import Source
from tidings.events.news_filter import filter_news
from tidings.events.prices import (
    MoveInput,
    build_price_event,
    day_change,
    direction_of,
    level,
    price_dedupe_key,
    smallest_threshold,
)
from tidings.events.risk import build_risk_event, previous_filing, reported
from tidings.llm.client import LLM
from tidings.llm.grounding import Rules
from tidings.llm.prompts import (
    FILING_SUMMARY_V1,
    NO_NEWS,
    PRICE_WHY_V1,
    RISK_FACTORS_V1,
    filing_summary_prompt,
    price_why_prompt,
    risk_factors_prompt,
)
from tidings.llm.summarize import summarize
from tidings.market.base import MarketData, NewsItem
from tidings.sec.filing_text import (
    SHORT_MAIN,
    FilingDoc,
    combine,
    eight_k_paragraphs,
    exhibit_paragraphs,
    first_exhibit,
    six_k_paragraphs,
    to_excerpt,
)
from tidings.sec.form4 import parse_form4
from tidings.sec.risk_factors import compare, risk_paragraphs, summary_sources
from tidings.sec.submissions import FilingRef
from tidings.store import Store, StoredEvent, Watched

log = logging.getLogger(__name__)

NEWS_HOURS = 36  # PRICE_WHY_V1 reads headlines from the last 36 hours
INTRADAY_KEEP = timedelta(days=10)  # enough for the 1W chart, with weekends and holidays
FILINGS_LOOKBACK = timedelta(days=7)  # a filing older than this is history, not news
PRICE_RULES = Rules(max_words=25, allow_empty_for=NO_NEWS)
FILING_RULES = Rules(max_words=45)


class FilingSource(Protocol):
    """What the job needs from SEC EDGAR. `tidings.sec.edgar.Edgar` is the real one."""

    def submissions(self, cik: str, now: datetime) -> list[FilingRef]: ...

    def filing_index(self, ref: FilingRef, now: datetime) -> list[FilingDoc]: ...

    def document(self, ref: FilingRef, name: str, now: datetime) -> str: ...


@dataclass
class TickStats:
    quotes: int = 0
    events: dict[str, int] = field(default_factory=lambda: {"new": 0, "updated": 0, "same": 0})
    news_saved: int = 0
    llm_calls: int = 0
    filings: int = 0
    errors: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "quotes": self.quotes,
            "events": self.events,
            "news_saved": self.news_saved,
            "llm_calls": self.llm_calls,
            "filings": self.filings,
            "errors": self.errors[:20],
        }


def run_tick(
    store: Store,
    market: MarketData,
    sec: FilingSource,
    llm: LLM | None,
    now: datetime,
    history: HistorySource | None = None,
) -> dict[str, Any]:
    """One tick. Returns counts for job_runs. `history` (Tiingo) fills a year of daily
    closes for watched stocks that do not have one yet; without it charts grow a day at a
    time."""
    stats = TickStats()
    if not in_tick_window(now):
        log.info("tick: outside 6:00 to 22:00 New York time on a weekday, nothing to do")
        return {"skipped": "outside the tick window"}

    watched = store.watched()
    if in_price_window(now):
        for sec_ in watched:
            _price_step(store, market, llm, sec_, now, stats)
        store.prune_intraday(now - INTRADAY_KEEP)
    for sec_ in watched:
        if sec_.cik and sec_.kind != "etf":
            try:
                _filings_step(store, sec, llm, sec_, now, stats)
            except Exception as exc:  # one company's bad filing must not stop the others
                log.exception("tick: filings for %s failed", sec_.symbol)
                stats.errors.append(f"filings {sec_.symbol}: {exc}"[:200])
    backfilled: dict[str, int] = {}
    if history is not None:
        backfilled = backfill_closes(store, history, [w.symbol for w in watched], to_ny(now).date())
    # Step 4, dispatch of tier 1 events, is built in Phase 4.
    return {"watched": len(watched), **stats.as_dict(), "backfilled": backfilled}


# ---------------------------------------------------------------------------------------
# Prices and news
# ---------------------------------------------------------------------------------------
def _price_step(
    store: Store,
    market: MarketData,
    llm: LLM | None,
    sec: Watched,
    now: datetime,
    stats: TickStats,
) -> None:
    quote = market.quote(sec.symbol)
    if quote is None:
        return
    trading_day = to_ny(quote.at).date()
    store.save_quote(sec.symbol, trading_day, quote.price, quote.prev_close)
    store.save_intraday(sec.symbol, quote.at, quote.price)
    stats.quotes += 1
    if trading_day != to_ny(now).date():
        return  # a stale quote (no trade yet today): no move to report

    key = price_dedupe_key(sec.symbol, trading_day)
    existing = store.get_event(key)
    change = day_change(quote.price, quote.prev_close)
    if existing is None and abs(change) < smallest_threshold(sec.kind):
        return

    move = MoveInput(
        symbol=sec.symbol,
        name=sec.name,
        kind=sec.kind,
        price=quote.price,
        prev_close=quote.prev_close,
        at=quote.at,
        trading_day=trading_day,
    )
    reason, sources, meta = _price_reason(store, market, llm, sec, move, existing, now, stats)
    event = build_price_event(move, existing.payload if existing else None, reason, sources)
    if event is None:
        return
    event.llm_meta = meta
    stats.events[store.save_event(event)] += 1


def reason_key(direction: str, alert_level: int, headlines: list[NewsItem]) -> str:
    """What the reason depends on. The LLM is asked again only when this changes: a new
    headline, a reversal, or the move reaching the next alert level."""
    parts = [direction, str(alert_level), *sorted(n.vendor_id for n in headlines)]
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]


def _price_reason(
    store: Store,
    market: MarketData,
    llm: LLM | None,
    sec: Watched,
    move: MoveInput,
    existing: StoredEvent | None,
    now: datetime,
    stats: TickStats,
) -> tuple[str, list[Source], dict[str, Any]]:
    """The one-sentence reason for the move, its cited headlines and the LLM record."""
    change = day_change(move.price, move.prev_close)
    direction = direction_of(change)
    ny_today = to_ny(now).date()
    raw = market.company_news(sec.symbol, ny_today - timedelta(days=2), ny_today)
    since = now - timedelta(hours=NEWS_HOURS)
    headlines = [n for n in filter_news(raw, sec.symbol, sec.short_name) if n.published_at >= since]
    headlines.sort(key=lambda n: n.published_at)
    stats.news_saved += store.save_news(headlines)

    # The level at the most sensitive setting, so a new alert for anyone asks again.
    key = reason_key(direction, level(change, smallest_threshold(sec.kind)), headlines)
    if existing is not None and (existing.llm_meta or {}).get("reason_key") == key:
        sources = [Source(s["name"], s["url"]) for s in existing.payload.get("sources", [])]
        return existing.summary, sources, existing.llm_meta or {}

    pct_text = pct(change).rstrip("%")
    word = "up" if direction == "up" else "down"
    fallback = f"{sec.symbol} is {word} {pct(change)} today."
    if not headlines:
        # Nothing to explain the move with: the no-news sentence, without asking the LLM.
        meta = {"prompt_version": PRICE_WHY_V1, "reason_key": key, "fallback": False}
        return _keep_earlier(existing, direction, NO_NEWS, [], meta)

    facts = [
        f"{sec.name} ({sec.symbol}) is {word} {pct(change)} today at {money(move.price)},"
        f" previous close {money(move.prev_close)}."
    ]
    if llm is not None:
        stats.llm_calls += 1
    result = summarize(
        llm,
        price_why_prompt(sec.name, sec.symbol, word, pct_text, [n.headline for n in headlines]),
        prompt_version=PRICE_WHY_V1,
        sources=[n.headline for n in headlines],
        facts=facts,
        rules=PRICE_RULES,
        fallback=fallback,
    )
    cited = [headlines[i - 1] for i in result.source_ids]
    sources = [Source(n.source or "News", n.url) for n in cited]
    meta = {**result.meta, "reason_key": key, "direction": direction}
    return _keep_earlier(existing, direction, result.text, sources, meta)


def _keep_earlier(
    existing: StoredEvent | None,
    direction: str,
    text: str,
    sources: list[Source],
    meta: dict[str, Any],
) -> tuple[str, list[Source], dict[str, Any]]:
    """Keep today's earlier checked reason when the new answer finds no cause.

    More headlines can make the model less sure, and a reason that was grounded an hour
    ago should not turn into "No clear news explains this move yet." The earlier reason is
    kept only while the move is in the same direction; after a reversal it no longer fits.
    """
    meta = {**meta, "direction": direction}
    found_nothing = text == NO_NEWS or meta.get("fallback")
    if existing is None or not found_nothing:
        return text, sources, meta
    old = existing.llm_meta or {}
    had_reason = existing.summary != NO_NEWS and not old.get("fallback")
    if had_reason and old.get("direction") == direction:
        kept = [Source(s["name"], s["url"]) for s in existing.payload.get("sources", [])]
        return existing.summary, kept, {**old, "reason_key": meta["reason_key"]}
    return text, sources, meta


# ---------------------------------------------------------------------------------------
# Filings
# ---------------------------------------------------------------------------------------
def _filings_step(
    store: Store,
    sec: FilingSource,
    llm: LLM | None,
    company: Watched,
    now: datetime,
    stats: TickStats,
) -> None:
    assert company.cik is not None
    since = now - FILINGS_LOOKBACK
    refs = sec.submissions(company.cik, now)
    recent = [r for r in refs if r.filed_at >= since]
    known = store.known_filings([r.accession for r in recent])
    for ref in sorted(recent, key=lambda r: r.filed_at):  # oldest first
        if ref.accession in known:
            continue
        if ref.form == "4":
            _form4(store, sec, company, ref, now, stats)
        elif ref.form in ("10-K", "10-Q"):
            _risk_factors(store, sec, llm, company, ref, refs, now, stats)
        else:
            _report(store, sec, llm, company, ref, now, stats)
        stats.filings += 1


def _form4(
    store: Store,
    sec: FilingSource,
    company: Watched,
    ref: FilingRef,
    now: datetime,
    stats: TickStats,
) -> None:
    form = parse_form4(sec.document(ref, ref.form4_xml_name, now))
    # A company's filing list also has Form 4s where the company is the owner of another
    # company's shares. Only trades in the company's own stock count.
    if form.issuer_cik.zfill(10) == company.cik:
        for event in build_insider_events(
            form, company.short_name, ref.accession, ref.filed_at, ref.index_url
        ):
            event.symbol = company.symbol  # our ticker, in case the filing spells it differently
            stats.events[store.save_event(event)] += 1
    store.save_filing(ref, company.symbol, None)


def filing_paragraphs(sec: FilingSource, ref: FilingRef, now: datetime) -> list[str]:
    """The filing's text as paragraphs, with the press release added when the form itself
    only points to it."""
    main_html = sec.document(ref, ref.primary_document, now)
    main = six_k_paragraphs(main_html) if ref.form == "6-K" else eight_k_paragraphs(main_html)
    if sum(len(p) for p in main) >= SHORT_MAIN:
        return combine(main, None)
    exhibit = first_exhibit(sec.filing_index(ref, now))
    if exhibit is None:
        return combine(main, None)
    return combine(main, exhibit_paragraphs(sec.document(ref, exhibit.document, now)))


def _report(
    store: Store,
    sec: FilingSource,
    llm: LLM | None,
    company: Watched,
    ref: FilingRef,
    now: datetime,
    stats: TickStats,
) -> None:
    """An 8-K or 6-K: its text, an LLM summary checked against it, and the event."""
    paras = filing_paragraphs(sec, ref, now)
    summary: str | None = None
    meta: dict[str, Any] | None = None
    if paras:
        _, _, fallback = describe_6k(ref) if ref.form == "6-K" else describe_8k(ref, paras)
        if llm is not None:
            stats.llm_calls += 1
        result = summarize(
            llm,
            filing_summary_prompt(ref.form, company.name, paras),
            prompt_version=FILING_SUMMARY_V1,
            sources=paras,
            facts=[],
            rules=FILING_RULES,
            fallback=fallback,
        )
        summary = None if result.fallback else result.text
        meta = result.meta
    event = build_filing_event(ref, company.symbol, paras, summary, meta)
    stats.events[store.save_event(event)] += 1
    store.save_filing(ref, company.symbol, to_excerpt(paras) if paras else None)


def _risk_factors(
    store: Store,
    sec: FilingSource,
    llm: LLM | None,
    company: Watched,
    ref: FilingRef,
    refs: list[FilingRef],
    now: datetime,
    stats: TickStats,
) -> None:
    """A 10-K or 10-Q: Item 1A against the previous filing's, and an event when it changed."""
    new = risk_paragraphs(sec.document(ref, ref.primary_document, now))
    previous = previous_filing(ref, refs)
    if new and previous is not None:
        old = risk_paragraphs(sec.document(previous, previous.primary_document, now))
        diff = reported(ref, compare(old, new)) if old else None
        if diff is not None and diff.changed:
            sources = summary_sources(diff)
            if llm is not None:
                stats.llm_calls += 1
            result = summarize(
                llm,
                risk_factors_prompt(ref.form, company.name, sources),
                prompt_version=RISK_FACTORS_V1,
                sources=sources,
                facts=[],
                rules=FILING_RULES,
                fallback="",
            )
            summary = None if result.fallback else result.text
            event = build_risk_event(ref, previous, company.symbol, diff, summary, result.meta)
            stats.events[store.save_event(event)] += 1
    elif not new:
        log.info("%s %s: no risk factors section found", company.symbol, ref.form)
    # The stored excerpt (read by the ask function) is the start of Item 1A.
    store.save_filing(ref, company.symbol, to_excerpt(combine(new, None)) if new else None)
