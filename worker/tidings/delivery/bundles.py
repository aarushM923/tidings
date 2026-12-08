"""The daily digest and the weekly summary (SPEC 10.1, 10.3).

Daily digest, weekdays 7:00 in New York, email only. Sent only when there is at least one
tier 1 or 2 item since the last digest. Per company with news: name and ticker, close and
day change, then each event as one line with its source link. Then "Earnings this week"
and one market line for SPY and QQQ. Alerts that hit the daily cap arrive here, because
they are tier 1 items since the last digest.

Weekly summary, Saturday 9:00. Email per watched company: the week's change, the week's
events, the analyst trend and insider activity. Plus one push, "Your weekly summary is
ready". The Ideas section is added in Phase 8, once IDEAS_ENABLED is true.

Both are recorded in `deliveries` with a bundle key like "digest:2026-12-09", so a rerun
sends nothing twice.
"""

from __future__ import annotations

import logging
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Protocol

from tidings.clock import to_ny
from tidings.config import APP_NAME
from tidings.delivery.messages import Block, Links, change_color, render
from tidings.delivery.model import AlertEvent, Channel, Message, Recipient
from tidings.delivery.senders import Senders, who
from tidings.delivery.store import DeliveryRow, DeliveryStore, new_message_id
from tidings.events.fmt import money, signed_pct

log = logging.getLogger(__name__)

MARKET = ("SPY", "QQQ")
NO_NEWS = "No clear news"
FIRST_DIGEST = timedelta(days=1)  # how far back a user's first digest looks
ANALYST_LOOKBACK = timedelta(days=120)


class BundleStore(DeliveryStore, Protocol):
    def events_between(
        self, symbols: Sequence[str], start: datetime, end: datetime
    ) -> list[AlertEvent]:
        """Events of every tier for these symbols, created in [start, end), oldest first."""
        ...

    def closes(self, symbols: Sequence[str], since: date) -> dict[str, list[tuple[date, Decimal]]]:
        """Daily closes on or after `since`, oldest first."""
        ...

    def names(self, symbols: Sequence[str]) -> dict[str, str]: ...


# ---------------------------------------------------------------------------------------
# Words
# ---------------------------------------------------------------------------------------
def event_line(e: AlertEvent) -> str:
    """One line per event. A move gets its reason after the numbers; other kinds use their
    summary, which says more than the title."""
    if e.kind == "price_move":
        reason = e.summary.strip()
        if reason and not reason.startswith(NO_NEWS):
            return f"{e.title}. {reason}"
        return f"{e.title}."
    return e.summary.strip() or e.title


def source(e: AlertEvent) -> str | None:
    sources = e.payload.get("sources") or []
    return str(sources[0]["url"]) if sources and sources[0].get("url") else None


def updates(n: int) -> str:
    return f"{n} update" if n == 1 else f"{n} updates"


def heading(symbol: str, names: dict[str, str]) -> str:
    name = names.get(symbol, "")
    return f"{name} ({symbol})" if name else symbol


def day_change(closes: list[tuple[date, Decimal]]) -> str | None:
    """ "Closed at $345.87, -6.2%" (with a real minus sign) from the last two closes."""
    if len(closes) < 2:
        return f"Closed at {money(closes[-1][1])}" if closes else None
    (_, prev), (_, last) = closes[-2], closes[-1]
    return f"Closed at {money(last)}, {signed_pct((last - prev) / prev)}"


def week_change(closes: list[tuple[date, Decimal]], end: date) -> str | None:
    """ "+3.1% this week, to $345.87": the last close against the last close at least 7
    days before it (the previous Friday, or earlier after a holiday)."""
    if not closes:
        return None
    last_day, last = closes[-1]
    before = [c for d, c in closes if d <= last_day - timedelta(days=7)]
    if not before or last_day < end - timedelta(days=7):
        return f"Last close {money(last)}"
    return f"{signed_pct((last - before[-1]) / before[-1])} this week, to {money(last)}"


def _sign_of(line: str | None) -> str:
    """The sign inside "Closed at $1, -6.2%" or "+3.1% this week", for coloring."""
    if not line:
        return ""
    part = line.split(", ")[-1] if line.startswith("Closed") else line
    return part[:1]


# ---------------------------------------------------------------------------------------
# Daily digest
# ---------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Digest:
    subject: str
    text: str
    html: str
    items: int  # tier 1 and 2 events in it


def build_digest(
    r: Recipient,
    events: list[AlertEvent],
    closes: dict[str, list[tuple[date, Decimal]]],
    names: dict[str, str],
    today: date,
    links: Links,
) -> Digest | None:
    """The digest for one user, or None when nothing tier 1 or 2 happened."""
    news = [e for e in events if e.tier in (1, 2) and e.symbol in r.symbols]
    news = [e for e in news if e.kind != "earnings_upcoming"]  # listed under earnings
    upcoming = [
        e
        for e in events
        if e.kind == "earnings_upcoming"
        and e.symbol in r.symbols
        and str(e.payload.get("report_date", "")) >= today.isoformat()
    ]
    if not news and not upcoming:
        return None

    by_symbol: dict[str, list[AlertEvent]] = defaultdict(list)
    for e in news:
        by_symbol[e.symbol].append(e)
    blocks: list[Block] = []
    for symbol in sorted(by_symbol):
        line = day_change(closes.get(symbol, []))
        blocks.append(
            Block(
                heading=heading(symbol, names),
                sub=line or "",
                sub_color=change_color(_sign_of(line)),
                lines=tuple((event_line(e), source(e)) for e in by_symbol[symbol]),
            )
        )
    if upcoming:
        blocks.append(
            Block(
                heading="Earnings this week",
                lines=tuple((f"{e.symbol}. {e.summary}", None) for e in upcoming),
            )
        )
    market = [
        f"{s} {signed_pct((c[-1][1] - c[-2][1]) / c[-2][1])}"
        for s in MARKET
        if len(c := closes.get(s, [])) >= 2
    ]
    if market:
        blocks.append(Block(heading="Market", lines=((", ".join(market) + ".", None),)))

    count = len(news) + len(upcoming)
    companies = len(by_symbol)
    if companies:
        title = f"{updates(count)} for {_join(sorted(by_symbol))}"
    else:
        title = "Earnings coming up for " + _join(sorted({e.symbol for e in upcoming}))
    text, html = render(
        title,
        blocks,
        ("Open " + APP_NAME, links.web("updates")),
        links,
        links.unsubscribe(r.user_id, "digest"),
    )
    return Digest(title, text, html, count)


def _join(symbols: list[str]) -> str:
    if len(symbols) <= 3:
        return symbols[0] if len(symbols) == 1 else ", ".join(symbols[:-1]) + " and " + symbols[-1]
    return f"{', '.join(symbols[:3])} and {len(symbols) - 3} more"


# ---------------------------------------------------------------------------------------
# Weekly summary
# ---------------------------------------------------------------------------------------
def build_weekly(
    r: Recipient,
    week: list[AlertEvent],
    analysts: dict[str, AlertEvent],
    closes: dict[str, list[tuple[date, Decimal]]],
    names: dict[str, str],
    today: date,
    links: Links,
) -> Digest | None:
    """The weekly summary for one user, or None with an empty watchlist."""
    if not r.symbols:
        return None
    blocks: list[Block] = []
    count = 0
    for symbol in sorted(r.symbols):
        mine = [e for e in week if e.symbol == symbol and e.kind != "analyst_trend"]
        count += len(mine)
        insiders = [e for e in mine if e.kind in ("insider_buy", "insider_sell")]
        others = [e for e in mine if e not in insiders]
        lines = [(event_line(e), source(e)) for e in others]
        if not others:
            lines.append(("Nothing new this week.", None))
        lines += [(event_line(e), source(e)) for e in insiders]
        if not insiders:
            lines.append(("No insider buying or selling filed this week.", None))
        if symbol in analysts:
            lines.append((analysts[symbol].title + ".", source(analysts[symbol])))
        change = week_change(closes.get(symbol, []), today)
        blocks.append(
            Block(
                heading=heading(symbol, names),
                sub=change or "",
                sub_color=change_color(_sign_of(change)),
                lines=tuple(lines),
            )
        )
    title = f"Your week, {updates(count)}"
    text, html = render(
        title,
        blocks,
        ("Open " + APP_NAME, links.web("updates")),
        links,
        links.unsubscribe(r.user_id, "weekly"),
        intro=f"The week to {today:%A} {today:%B} {today.day} for the stocks you follow.",
    )
    return Digest(title, text, html, count)


# ---------------------------------------------------------------------------------------
# Running them
# ---------------------------------------------------------------------------------------
def _send_bundle(
    store: DeliveryStore,
    senders: Senders,
    r: Recipient,
    channel: Channel,
    bundle: str,
    key: str,
    message: Message,
    now: datetime,
    commit: Callable[[], None],
) -> str:
    """Claim the bundle row, send, record the result. Returns the outcome."""
    message_id = new_message_id()
    claimed = store.add([DeliveryRow(r.user_id, channel, "queued", bundle=bundle,
                                     bundle_key=key, message_id=message_id)])  # fmt: skip
    if claimed[0] is None:
        return "already"
    try:
        result = senders.for_user(channel, r.user_id).send(
            r, replace(message, message_id=message_id)
        )
    except Exception as exc:  # one bad send must not stop everyone else's
        log.exception("%s %s to %s failed", bundle, channel, who(r.user_id))
        store.update([claimed[0]], "failed", error=type(exc).__name__)
        commit()
        return "failed"
    store.update(
        [claimed[0]],
        "sent" if result.ok else "failed",
        provider_id=result.provider_id,
        sent_at=now if result.ok else None,
        error=result.error,
    )
    if result.tickets:
        store.save_tickets(claimed[0], result.tickets)
    if result.invalid_tokens:
        store.invalidate_tokens(result.invalid_tokens, now)
    commit()
    return "sent" if result.ok else "failed"


def run_digest(
    store: BundleStore,
    senders: Senders,
    links: Links,
    now: datetime,
    commit: Callable[[], None] = lambda: None,
) -> dict[str, int]:
    today = to_ny(now).date()
    key = f"digest:{today.isoformat()}"
    people = [r for r in store.recipients() if r.email_on and r.digest_on and r.email]
    symbols = sorted({s for r in people for s in r.symbols} | set(MARKET))
    if not people:
        return {}
    earliest = min(store.last_bundle_at(r.user_id, "digest") or now - FIRST_DIGEST for r in people)
    events = store.events_between(symbols, earliest, now)
    closes = store.closes(symbols, today - timedelta(days=10))
    names = store.names(symbols)
    stats: Counter[str] = Counter()
    for r in people:
        since = store.last_bundle_at(r.user_id, "digest") or now - FIRST_DIGEST
        mine = [e for e in events if e.stored_at >= since]
        digest = build_digest(r, mine, closes, names, today, links)
        if digest is None:
            stats["nothing_new"] += 1
            continue
        unsubscribe = links.unsubscribe(r.user_id, "digest")
        message = Message("email", digest.subject, digest.text, links.web("updates"),
                          html=digest.html, unsubscribe_url=unsubscribe)  # fmt: skip
        stats[_send_bundle(store, senders, r, "email", "digest", key, message, now, commit)] += 1
    return dict(stats)


def run_weekly(
    store: BundleStore,
    senders: Senders,
    links: Links,
    now: datetime,
    commit: Callable[[], None] = lambda: None,
) -> dict[str, int]:
    today = to_ny(now).date()
    key = f"weekly:{today.isoformat()}"
    people = [r for r in store.recipients() if r.weekly_on and r.symbols]
    if not people:
        return {}
    symbols = sorted({s for r in people for s in r.symbols})
    week = store.events_between(symbols, now - timedelta(days=7), now)
    older = store.events_between(symbols, now - ANALYST_LOOKBACK, now)
    analysts: dict[str, AlertEvent] = {}
    for e in older:  # oldest first, so the last one kept is the latest
        if e.kind == "analyst_trend":
            analysts[e.symbol] = e
    closes = store.closes(symbols, today - timedelta(days=21))
    names = store.names(symbols)
    stats: Counter[str] = Counter()
    for r in people:
        summary = build_weekly(r, week, analysts, closes, names, today, links)
        if summary is None:
            continue
        if r.email_on and r.email:
            unsubscribe = links.unsubscribe(r.user_id, "weekly")
            message = Message("email", summary.subject, summary.text, links.web("updates"),
                              html=summary.html, unsubscribe_url=unsubscribe)  # fmt: skip
            outcome = _send_bundle(store, senders, r, "email", "weekly", key, message, now, commit)
            stats[f"email_{outcome}"] += 1
        if r.push_on and r.push_tokens:
            push = Message("push", "Your weekly summary is ready",
                           f"{updates(summary.items).capitalize()} for the stocks you follow.",
                           links.app("updates"))  # fmt: skip
            outcome = _send_bundle(store, senders, r, "push", "weekly", key, push, now, commit)
            stats[f"push_{outcome}"] += 1
    return dict(stats)
