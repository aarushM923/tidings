"""Where the tick, earnings and sync jobs read and write their data.

`Store` is the list of operations the jobs need. `PgStore` does them with plain SQL on the
real database. `MemoryStore` keeps everything in Python dicts so the job tests can run with
no database, and check that a second run adds nothing (SPEC 9.5: every job is idempotent).

Duplicates are prevented by keys, not by checking first:
- events: `dedupe_key` is unique. A price_move is updated in place all day; every other
  kind is written once and never changed.
- filings: the accession number. A filing that is already stored is not processed again.
- news_items: (symbol, vendor_id). quotes_daily: (symbol, date).
- earnings_calendar: (symbol, year, quarter). Dates and numbers are updated as they change.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal, Protocol

import psycopg

from tidings.events.model import EventDraft
from tidings.market.base import EarningsRow, NewsItem
from tidings.sec.submissions import FilingRef

# Always polled, whoever watches what: the daily digest shows a market line for both (SPEC 8.3).
ALWAYS_WATCHED = ("SPY", "QQQ")

Saved = Literal["new", "updated", "same"]


@dataclass(frozen=True)
class Watched:
    """A security the worker polls, with what the jobs need to know about it."""

    symbol: str
    name: str
    short_name: str
    kind: str  # stock, etf or adr
    cik: str | None


@dataclass(frozen=True)
class StoredEvent:
    summary: str
    payload: dict[str, Any]
    llm_meta: dict[str, Any] | None


class Store(Protocol):
    def watched(self) -> list[Watched]:
        """Every symbol on any watchlist, every current pick, plus SPY and QQQ."""
        ...

    def get_event(self, dedupe_key: str) -> StoredEvent | None: ...

    def save_event(self, event: EventDraft) -> Saved: ...

    def save_quote(self, symbol: str, day: date, close: Decimal, prev_close: Decimal) -> None: ...

    def save_intraday(self, symbol: str, at: datetime, price: Decimal) -> None:
        """Record a price at the time of its last trade, for the 1D and 1W charts. The same
        trade time twice (no trade since the last tick) is stored once."""
        ...

    def prune_intraday(self, before: datetime) -> int:
        """Delete intraday prices older than `before`. Returns how many were deleted."""
        ...

    def close_counts(self, symbols: Sequence[str], since: date) -> dict[str, int]:
        """How many daily closes each symbol has on or after `since` (missing means 0)."""
        ...

    def save_closes(self, symbol: str, rows: Sequence[tuple[date, Decimal, Decimal | None]]) -> int:
        """Store past daily closes (day, close, previous close), keeping any close already
        stored for a day. Returns how many were new."""
        ...

    def save_news(self, items: Sequence[NewsItem]) -> int:
        """Store headlines (never article text). Returns how many were new."""
        ...

    def known_filings(self, accessions: Sequence[str]) -> set[str]:
        """The accession numbers in the list that are already stored."""
        ...

    def save_filing(self, ref: FilingRef, symbol: str, excerpt: str | None) -> None: ...

    def save_earnings(self, rows: Sequence[EarningsRow]) -> int:
        """Store calendar rows for symbols in `securities`; skip the rest. Returns rows kept."""
        ...

    def symbols_with_upcoming_earnings(self, today: date) -> set[str]: ...

    def not_caught_up(self, symbols: Sequence[str]) -> list[str]:
        """Which of these symbols have never had the new-stock catch-up (tidings/catchup.py)."""
        ...

    def mark_caught_up(self, symbols: Sequence[str], at: datetime) -> None: ...


# ---------------------------------------------------------------------------------------
# Postgres
# ---------------------------------------------------------------------------------------
# A price move is rewritten in place; nothing changes if the new numbers are the same.
# `xmax = 0` is Postgres's way of saying "this row was just inserted, not updated".
_UPSERT_PRICE_MOVE = """
insert into public.events
  (symbol, kind, tier, occurred_at, title, summary, source_urls, payload, dedupe_key, llm_meta)
values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
on conflict (dedupe_key) do update set
  tier = excluded.tier, occurred_at = excluded.occurred_at, title = excluded.title,
  summary = excluded.summary, source_urls = excluded.source_urls,
  payload = excluded.payload, llm_meta = excluded.llm_meta
where (events.title, events.summary, events.payload)
  is distinct from (excluded.title, excluded.summary, excluded.payload)
returning (xmax = 0) as inserted
"""

_INSERT_ONCE = """
insert into public.events
  (symbol, kind, tier, occurred_at, title, summary, source_urls, payload, dedupe_key, llm_meta)
values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
on conflict (dedupe_key) do nothing
returning true
"""


class PgStore:
    def __init__(self, conn: psycopg.Connection[Any]) -> None:
        self.conn = conn

    def watched(self) -> list[Watched]:
        rows = self.conn.execute(
            """
            select s.symbol, s.name, s.short_name, s.kind, s.cik
            from public.securities s
            where s.active and (
              s.symbol in (select symbol from public.watchlist_items)
              or s.symbol in (
                select symbol from public.picks
                where retired_on is null and month = (select max(month) from public.picks)
              )
              or s.symbol = any(%s)
            )
            order by s.symbol
            """,
            (list(ALWAYS_WATCHED),),
        ).fetchall()
        return [Watched(*row) for row in rows]

    def get_event(self, dedupe_key: str) -> StoredEvent | None:
        row = self.conn.execute(
            "select summary, payload, llm_meta from public.events where dedupe_key = %s",
            (dedupe_key,),
        ).fetchone()
        return StoredEvent(row[0], row[1], row[2]) if row else None

    def save_event(self, event: EventDraft) -> Saved:
        values = (
            event.symbol,
            event.kind,
            event.tier,
            event.occurred_at,
            event.title,
            event.summary,
            event.source_urls(),
            json.dumps(event.payload()),
            event.dedupe_key,
            json.dumps(event.llm_meta) if event.llm_meta is not None else None,
        )
        sql = _UPSERT_PRICE_MOVE if event.kind == "price_move" else _INSERT_ONCE
        row = self.conn.execute(sql, values).fetchone()
        if row is None:  # the conflict clause skipped it: already stored, nothing changed
            return "same"
        return "new" if row[0] else "updated"

    def save_quote(self, symbol: str, day: date, close: Decimal, prev_close: Decimal) -> None:
        self.conn.execute(
            """
            insert into public.quotes_daily (symbol, date, close, prev_close, fetched_at)
            values (%s, %s, %s, %s, now())
            on conflict (symbol, date) do update set
              close = excluded.close, prev_close = excluded.prev_close, fetched_at = now()
            """,
            (symbol, day, close, prev_close),
        )

    def save_intraday(self, symbol: str, at: datetime, price: Decimal) -> None:
        self.conn.execute(
            """
            insert into public.quotes_intraday (symbol, at, price) values (%s, %s, %s)
            on conflict (symbol, at) do nothing
            """,
            (symbol, at, price),
        )

    def prune_intraday(self, before: datetime) -> int:
        cur = self.conn.execute("delete from public.quotes_intraday where at < %s", (before,))
        return cur.rowcount

    def close_counts(self, symbols: Sequence[str], since: date) -> dict[str, int]:
        rows = self.conn.execute(
            """
            select symbol, count(*) from public.quotes_daily
            where symbol = any(%s) and date >= %s group by symbol
            """,
            (list(symbols), since),
        ).fetchall()
        return {s: int(n) for s, n in rows}

    def save_closes(self, symbol: str, rows: Sequence[tuple[date, Decimal, Decimal | None]]) -> int:
        if not rows:
            return 0
        before = self.close_counts([symbol], date.min).get(symbol, 0)
        with self.conn.cursor() as cur:
            cur.executemany(
                """
                insert into public.quotes_daily (symbol, date, close, prev_close, fetched_at)
                values (%s, %s, %s, %s, now())
                on conflict (symbol, date) do nothing
                """,
                [(symbol, d, c, p) for d, c, p in rows],
            )
        return self.close_counts([symbol], date.min).get(symbol, 0) - before

    def save_news(self, items: Sequence[NewsItem]) -> int:
        new = 0
        for n in items:
            new += self.conn.execute(
                """
                insert into public.news_items
                  (symbol, headline, source_name, url, published_at, vendor_id)
                values (%s, %s, %s, %s, %s, %s)
                on conflict (symbol, vendor_id) do nothing
                """,
                (n.symbol, n.headline, n.source, n.url, n.published_at, n.vendor_id),
            ).rowcount
        return new

    def known_filings(self, accessions: Sequence[str]) -> set[str]:
        rows = self.conn.execute(
            "select accession from public.filings where accession = any(%s)", (list(accessions),)
        ).fetchall()
        return {r[0] for r in rows}

    def save_filing(self, ref: FilingRef, symbol: str, excerpt: str | None) -> None:
        self.conn.execute(
            """
            insert into public.filings
              (accession, cik, symbol, form, filed_at, items, url, text_excerpt)
            values (%s, %s, %s, %s, %s, %s, %s, %s)
            on conflict (accession) do nothing
            """,
            (
                ref.accession,
                ref.cik,
                symbol,
                ref.form,
                ref.filed_at,
                list(ref.items),
                ref.index_url,
                excerpt,
            ),
        )

    def save_earnings(self, rows: Sequence[EarningsRow]) -> int:
        if not rows:
            return 0
        # One round trip for the whole batch (the calendar has hundreds of rows).
        with self.conn.cursor() as cur:
            cur.executemany(
                """
                insert into public.earnings_calendar
                  (symbol, year, quarter, report_date, hour, eps_estimate, eps_actual,
                   revenue_estimate, revenue_actual, updated_at)
                select %s, %s, %s, %s, %s, %s, %s, %s, %s, now()
                where exists (select 1 from public.securities where symbol = %s)
                on conflict (symbol, year, quarter) do update set
                  report_date = excluded.report_date, hour = excluded.hour,
                  eps_estimate = excluded.eps_estimate, eps_actual = excluded.eps_actual,
                  revenue_estimate = excluded.revenue_estimate,
                  revenue_actual = excluded.revenue_actual, updated_at = now()
                """,
                [
                    (
                        r.symbol,
                        r.year,
                        r.quarter,
                        r.report_date,
                        r.hour or None,  # Finnhub sends "" when the time of day is unknown
                        r.eps_estimate,
                        r.eps_actual,
                        r.revenue_estimate,
                        r.revenue_actual,
                        r.symbol,
                    )
                    for r in rows
                ],
            )
            return cur.rowcount  # psycopg adds up the rows of every statement in the batch

    def symbols_with_upcoming_earnings(self, today: date) -> set[str]:
        rows = self.conn.execute(
            "select distinct symbol from public.earnings_calendar where report_date >= %s",
            (today,),
        ).fetchall()
        return {r[0] for r in rows}

    def not_caught_up(self, symbols: Sequence[str]) -> list[str]:
        rows = self.conn.execute(
            """
            select symbol from public.securities
            where symbol = any(%s) and caught_up_at is null order by symbol
            """,
            (list(symbols),),
        ).fetchall()
        return [r[0] for r in rows]

    def mark_caught_up(self, symbols: Sequence[str], at: datetime) -> None:
        self.conn.execute(
            "update public.securities set caught_up_at = %s where symbol = any(%s)",
            (at, list(symbols)),
        )


# ---------------------------------------------------------------------------------------
# In memory, for tests
# ---------------------------------------------------------------------------------------
@dataclass
class MemoryStore:
    securities: list[Watched] = field(default_factory=list)  # what watched() returns
    events: dict[str, EventDraft] = field(default_factory=dict)
    quotes: dict[tuple[str, date], tuple[Decimal, Decimal]] = field(default_factory=dict)
    intraday: dict[tuple[str, datetime], Decimal] = field(default_factory=dict)
    news: dict[tuple[str, str], NewsItem] = field(default_factory=dict)
    filings: dict[str, tuple[FilingRef, str, str | None]] = field(default_factory=dict)
    earnings: dict[tuple[str, int, int], EarningsRow] = field(default_factory=dict)
    known_symbols: set[str] | None = None  # None means every symbol exists
    caught_up: dict[str, datetime] = field(default_factory=dict)

    def watched(self) -> list[Watched]:
        return list(self.securities)

    def get_event(self, dedupe_key: str) -> StoredEvent | None:
        e = self.events.get(dedupe_key)
        return StoredEvent(e.summary, e.payload(), e.llm_meta) if e else None

    def save_event(self, event: EventDraft) -> Saved:
        old = self.events.get(event.dedupe_key)
        if old is None:
            self.events[event.dedupe_key] = event
            return "new"
        if event.kind != "price_move":
            return "same"
        if (old.title, old.summary, old.payload()) == (event.title, event.summary, event.payload()):
            return "same"
        self.events[event.dedupe_key] = event
        return "updated"

    def save_quote(self, symbol: str, day: date, close: Decimal, prev_close: Decimal) -> None:
        self.quotes[(symbol, day)] = (close, prev_close)

    def save_intraday(self, symbol: str, at: datetime, price: Decimal) -> None:
        self.intraday.setdefault((symbol, at), price)

    def close_counts(self, symbols: Sequence[str], since: date) -> dict[str, int]:
        out: dict[str, int] = {}
        for s, d in self.quotes:
            if s in symbols and d >= since:
                out[s] = out.get(s, 0) + 1
        return out

    def save_closes(self, symbol: str, rows: Sequence[tuple[date, Decimal, Decimal | None]]) -> int:
        new = 0
        for d, c, p in rows:
            if (symbol, d) not in self.quotes:
                self.quotes[(symbol, d)] = (c, p if p is not None else c)
                new += 1
        return new

    def prune_intraday(self, before: datetime) -> int:
        old = [k for k in self.intraday if k[1] < before]
        for k in old:
            del self.intraday[k]
        return len(old)

    def save_news(self, items: Sequence[NewsItem]) -> int:
        new = 0
        for n in items:
            if (n.symbol, n.vendor_id) not in self.news:
                self.news[(n.symbol, n.vendor_id)] = n
                new += 1
        return new

    def known_filings(self, accessions: Sequence[str]) -> set[str]:
        return {a for a in accessions if a in self.filings}

    def save_filing(self, ref: FilingRef, symbol: str, excerpt: str | None) -> None:
        self.filings.setdefault(ref.accession, (ref, symbol, excerpt))

    def save_earnings(self, rows: Sequence[EarningsRow]) -> int:
        kept = 0
        for r in rows:
            if self.known_symbols is None or r.symbol in self.known_symbols:
                self.earnings[(r.symbol, r.year, r.quarter)] = r
                kept += 1
        return kept

    def symbols_with_upcoming_earnings(self, today: date) -> set[str]:
        return {r.symbol for r in self.earnings.values() if r.report_date >= today}

    def not_caught_up(self, symbols: Sequence[str]) -> list[str]:
        return sorted(s for s in symbols if s not in self.caught_up)

    def mark_caught_up(self, symbols: Sequence[str], at: datetime) -> None:
        for s in symbols:
            self.caught_up.setdefault(s, at)
