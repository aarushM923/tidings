"""The morning briefing (owner's request, 2026-12-09): 9:00 New York time on trading days.

For each user with a watchlist it saves one briefing in `briefings`, which the app's
Briefing tab shows, and sends one notification, "Your morning briefing", unless the user
turned it off or 9:00 falls in their quiet hours. It holds, all from stored data:

- Since the close: every event for their stocks stored since 16:00 on the previous trading
  day (filings, insider trades, earnings results, ...). Price moves are left out: they
  happened during yesterday's session and are in the closes below.
- Earnings today, and earnings in the next 7 days, from the earnings calendar.
- Yesterday's close and day change for each of their stocks (biggest move first), and for
  SPY and QQQ.

No LLM is used: every line is an event's stored summary or a number from the database, so
there is nothing new to check. The notification does not count against the 4-a-day alert
cap, which is for tier 1 alerts.
"""

from __future__ import annotations

import logging
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any, Protocol

from tidings.clock import NY, is_trading_day, to_ny
from tidings.delivery.bundles import MARKET, BundleStore, _send_bundle, event_line, source
from tidings.delivery.messages import Links
from tidings.delivery.model import AlertEvent, EarningsDate, Message, Recipient
from tidings.delivery.rules import in_quiet_hours, local_time
from tidings.delivery.senders import Senders
from tidings.events.fmt import signed_pct

log = logging.getLogger(__name__)

BRIEFING_TIME = time(9, 0)
CLOSE = time(16, 0)
AHEAD = timedelta(days=7)  # "Earnings this week" looks this far ahead
LEFT_OUT = frozenset({"price_move", "earnings_upcoming"})  # see the module docstring
HOURS = {"bmo": "before the open", "amc": "after the close", "dmh": "during the day"}


class BriefingStore(BundleStore, Protocol):
    def earnings_between(
        self, symbols: Sequence[str], start: date, end: date
    ) -> list[EarningsDate]:
        """Calendar rows for these symbols with report_date in [start, end], by date."""
        ...

    def save_briefing(
        self, user_id: str, day: date, headline: str, content: dict[str, Any], now: datetime
    ) -> None:
        """Insert or replace the user's briefing for that day."""
        ...


@dataclass(frozen=True)
class Briefing:
    headline: str
    content: dict[str, Any]
    updates: int  # events since the close


def previous_close(day: date) -> datetime:
    """16:00 New York on the trading day before `day`, in UTC."""
    d = day - timedelta(days=1)
    while not is_trading_day(d):
        d -= timedelta(days=1)
    return datetime.combine(d, CLOSE, tzinfo=NY).astimezone(UTC)


def join_symbols(symbols: list[str]) -> str:
    """ "NVDA", "NVDA and AAPL", "NVDA, AAPL and MSFT", "NVDA, AAPL, MSFT and 2 more"."""
    if len(symbols) == 1:
        return symbols[0]
    if len(symbols) <= 3:
        return ", ".join(symbols[:-1]) + " and " + symbols[-1]
    return f"{', '.join(symbols[:3])} and {len(symbols) - 3} more"


def _change(rows: list[tuple[date, Decimal]]) -> Decimal | None:
    if len(rows) < 2 or rows[-2][1] == 0:
        return None
    return (rows[-1][1] - rows[-2][1]) / rows[-2][1]


def _close_row(symbol: str, name: str, rows: list[tuple[date, Decimal]]) -> dict[str, Any]:
    change = _change(rows)
    return {
        "symbol": symbol,
        "name": name,
        "close": str(rows[-1][1]) if rows else None,
        "change": str(change.quantize(Decimal("0.0001"))) if change is not None else None,
        "date": rows[-1][0].isoformat() if rows else None,
    }


def headline_for(updates: int, today_reports: list[str], movers: list[tuple[str, Decimal]]) -> str:
    """One or two short sentences, also the notification text (under 160 characters).

    "3 updates since the close. NVDA reports earnings today." With nothing new and no
    earnings: "No new updates since the close. Biggest move yesterday: AAPL -6.2%."
    """
    first = (
        "No new updates since the close."
        if updates == 0
        else f"{updates} update{'s' if updates != 1 else ''} since the close."
    )
    if today_reports:
        verb = "reports" if len(today_reports) == 1 else "report"
        return f"{first} {join_symbols(today_reports)} {verb} earnings today."
    if movers:
        symbol, change = movers[0]
        return f"{first} Biggest move yesterday: {symbol} {signed_pct(change)}."
    return first


def build_briefing(
    r: Recipient,
    events: list[AlertEvent],
    closes: dict[str, list[tuple[date, Decimal]]],
    earnings: list[EarningsDate],
    names: dict[str, str],
    now: datetime,
) -> Briefing | None:
    """The briefing for one user, or None with an empty watchlist."""
    if not r.symbols:
        return None
    today = to_ny(now).date()
    since = previous_close(today)

    news = sorted(
        (e for e in events if e.symbol in r.symbols and e.kind not in LEFT_OUT
         and since <= e.stored_at < now),
        key=lambda e: (e.tier, e.stored_at),
    )  # fmt: skip
    overnight = [
        {
            "event_id": e.id,
            "symbol": e.symbol,
            "kind": e.kind,
            "tier": e.tier,
            "line": event_line(e),
            "source_url": source(e),
        }
        for e in news
    ]

    mine = [x for x in earnings if x.symbol in r.symbols]
    today_rows = [x for x in mine if x.report_date == today]
    ahead_rows = [x for x in mine if today < x.report_date <= today + AHEAD]

    def earnings_row(x: EarningsDate) -> dict[str, Any]:
        return {
            "symbol": x.symbol,
            "name": names.get(x.symbol, ""),
            "date": x.report_date.isoformat(),
            "when": HOURS.get(x.hour or "", ""),
        }

    stocks = [_close_row(s, names.get(s, ""), closes.get(s, [])) for s in sorted(r.symbols)]
    # Biggest move first; stocks with no change yet go last, A to Z.
    stocks.sort(key=lambda row: (row["change"] is None, -abs(Decimal(row["change"] or 0))))
    market = [_close_row(s, names.get(s, ""), closes.get(s, [])) for s in MARKET]

    movers = [(row["symbol"], Decimal(row["change"])) for row in stocks if row["change"]]
    headline = headline_for(len(news), sorted({x.symbol for x in today_rows}), movers)
    content = {
        "as_of": now.astimezone(UTC).isoformat(),
        "since": since.isoformat(),
        "overnight": overnight,
        "earnings_today": [earnings_row(x) for x in today_rows],
        "earnings_ahead": [earnings_row(x) for x in ahead_rows],
        "stocks": stocks,
        "market": market,
    }
    return Briefing(headline, content, len(news))


def run_briefing(
    store: BriefingStore,
    senders: Senders,
    links: Links,
    now: datetime,
    commit: Callable[[], None] = lambda: None,
) -> dict[str, int]:
    """Save every user's briefing and send the 9:00 notifications. Rerunning it the same day
    rewrites the briefings and sends nothing twice (the bundle key is per day)."""
    today = to_ny(now).date()
    key = f"briefing:{today.isoformat()}"
    people = [r for r in store.recipients() if r.symbols]
    if not people:
        return {}
    symbols = sorted({s for r in people for s in r.symbols} | set(MARKET))
    since = previous_close(today)
    events = store.events_between(symbols, since, now)
    closes = store.closes(symbols, today - timedelta(days=10))
    earnings = store.earnings_between(symbols, today, today + AHEAD)
    names = store.names(symbols)
    stats: Counter[str] = Counter()
    for r in people:
        briefing = build_briefing(r, events, closes, earnings, names, now)
        if briefing is None:
            continue
        store.save_briefing(r.user_id, today, briefing.headline, briefing.content, now)
        commit()
        stats["saved"] += 1
        if not (r.briefing_on and r.push_on and r.push_tokens):
            continue
        local = local_time(now, r.timezone).time()
        if in_quiet_hours(local, r.quiet_start, r.quiet_end):
            stats["push_quiet"] += 1  # still in the tab; no notification
            continue
        push = Message("push", "Your morning briefing", briefing.headline, links.app("briefing"))
        outcome = _send_bundle(store, senders, r, "push", "briefing", key, push, now, commit)
        stats[f"push_{outcome}"] += 1
    return dict(stats)
