"""The morning briefing (tidings/briefing.py), with hand-checked values."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from tidings.briefing import (
    build_briefing,
    headline_for,
    join_symbols,
    previous_close,
    run_briefing,
)
from tidings.delivery.messages import Links
from tidings.delivery.model import AlertEvent, EarningsDate, Recipient
from tidings.delivery.senders import ConsoleSender, Senders
from tidings.delivery.store import MemoryDeliveryStore

NINE = datetime(2026, 12, 9, 14, 0, tzinfo=UTC)  # Wednesday 9:00 New York (EST)
CLOSE = datetime(2026, 12, 8, 21, 0, tzinfo=UTC)  # Tuesday 16:00 New York
D = Decimal
M = "\u2212"  # the real minus sign


def person(**kw: Any) -> Recipient:
    base: dict[str, Any] = {"user_id": "u1", "email": "owner@example.com",
                            "symbols": frozenset({"AAPL", "MSFT"}),
                            "push_tokens": ("ExponentPushToken[a]",)}  # fmt: skip
    return Recipient(**{**base, **kw})


def ev(eid: str, symbol: str, kind: str, tier: int, summary: str, at: datetime) -> AlertEvent:
    return AlertEvent(eid, symbol, kind, tier, summary, summary, at, {}, created_at=at)


EVENTS = [
    ev("1", "AAPL", "filing_8k", 1, "Apple named a new CFO.", CLOSE + timedelta(hours=1)),
    ev(
        "2",
        "MSFT",
        "insider_buy",
        2,
        "A director bought $2.1M of stock.",
        NINE - timedelta(hours=3),
    ),
    ev("3", "AAPL", "price_move", 1, "Down 6.2%", CLOSE - timedelta(minutes=30)),  # left out
    ev("4", "AAPL", "filing_8k", 2, "Before the close.", CLOSE - timedelta(hours=1)),  # too early
    ev("5", "TSLA", "filing_8k", 1, "Not watched.", CLOSE + timedelta(hours=2)),
]
CLOSES = {
    # (345.87 - 368.70) / 368.70 = -0.061920 -> -0.0619
    "AAPL": [(date(2026, 12, 7), D("368.70")), (date(2026, 12, 8), D("345.87"))],
    # (404.00 - 400.00) / 400.00 = +0.0100
    "MSFT": [(date(2026, 12, 7), D("400.00")), (date(2026, 12, 8), D("404.00"))],
    # (594 - 600) / 600 = -0.0100
    "SPY": [(date(2026, 12, 7), D("600.00")), (date(2026, 12, 8), D("594.00"))],
}
EARNINGS = [
    EarningsDate("MSFT", date(2026, 12, 9), "bmo"),  # today
    EarningsDate("AAPL", date(2026, 12, 15), "amc"),  # within 7 days
    EarningsDate("AAPL", date(2026, 12, 20), "amc"),  # too far ahead
]
NAMES = {"AAPL": "Apple", "MSFT": "Microsoft", "SPY": "SPDR S&P 500"}


def test_previous_close_skips_weekends_and_holidays() -> None:
    assert previous_close(date(2026, 12, 9)) == CLOSE
    # Monday: Friday's close.
    assert previous_close(date(2026, 12, 14)) == datetime(2026, 12, 11, 21, 0, tzinfo=UTC)
    # Monday after Christmas (Friday Dec 25 is a holiday): Thursday Dec 24.
    assert previous_close(date(2026, 12, 28)) == datetime(2026, 12, 24, 21, 0, tzinfo=UTC)


def test_words() -> None:
    assert join_symbols(["NVDA"]) == "NVDA"
    assert join_symbols(["NVDA", "AAPL"]) == "NVDA and AAPL"
    assert join_symbols(["A", "B", "C", "D", "E"]) == "A, B, C and 2 more"
    assert headline_for(0, [], []) == "No new updates since the close."
    assert headline_for(1, ["NVDA"], []) == "1 update since the close. NVDA reports earnings today."
    assert (
        headline_for(2, ["A", "B"], [])
        == "2 updates since the close. A and B report earnings today."
    )
    assert headline_for(0, [], [("AAPL", D("-0.0619"))]) == (
        f"No new updates since the close. Biggest move yesterday: AAPL {M}6.2%."
    )


def test_briefing_content() -> None:
    b = build_briefing(person(), EVENTS, CLOSES, EARNINGS, NAMES, NINE)
    assert b is not None
    assert b.headline == "2 updates since the close. MSFT reports earnings today."
    assert b.updates == 2
    c = b.content
    assert c["since"] == "2026-12-08T21:00:00+00:00"
    # Tier 1 first, then tier 2; price moves, early events and other stocks left out.
    assert [(o["event_id"], o["line"]) for o in c["overnight"]] == [
        ("1", "Apple named a new CFO."),
        ("2", "A director bought $2.1M of stock."),
    ]
    assert c["earnings_today"] == [
        {"symbol": "MSFT", "name": "Microsoft", "date": "2026-12-09", "when": "before the open"}
    ]
    assert [e["date"] for e in c["earnings_ahead"]] == ["2026-12-15"]
    # Biggest move first: AAPL -6.19% before MSFT +1.00%.
    assert [(s["symbol"], s["close"], s["change"]) for s in c["stocks"]] == [
        ("AAPL", "345.87", "-0.0619"),
        ("MSFT", "404.00", "0.0100"),
    ]
    # QQQ has no stored closes here, so its numbers are empty.
    assert [(m["symbol"], m["change"]) for m in c["market"]] == [("SPY", "-0.0100"), ("QQQ", None)]


def test_no_earnings_names_the_biggest_mover() -> None:
    b = build_briefing(person(), EVENTS, CLOSES, [], NAMES, NINE)
    assert b is not None
    assert b.headline == f"2 updates since the close. Biggest move yesterday: AAPL {M}6.2%."


def test_empty_watchlist_has_no_briefing() -> None:
    assert build_briefing(person(symbols=frozenset()), EVENTS, CLOSES, [], NAMES, NINE) is None


def test_run_saves_briefings_and_sends_one_push_each() -> None:
    store = MemoryDeliveryStore(
        people=[
            person(),
            person(user_id="u2", briefing_on=False),  # briefing in the tab, no push
            person(user_id="u3", quiet_end=time(9, 30)),  # 9:00 is still quiet for them
            person(user_id="u4", symbols=frozenset()),  # nothing to brief
        ],
        events=EVENTS,
        daily=CLOSES,
        company_names=NAMES,
        earnings=EARNINGS,
    )
    console = ConsoleSender()
    senders = Senders(console)
    assert run_briefing(store, senders, Links(), NINE) == {
        "saved": 3,
        "push_sent": 1,
        "push_quiet": 1,
    }
    assert set(store.briefings) == {("u1", date(2026, 12, 9)), ("u2", date(2026, 12, 9)),
                                    ("u3", date(2026, 12, 9))}  # fmt: skip
    push = console.sent[0][1]
    assert push.title == "Your morning briefing"
    assert push.body == "2 updates since the close. MSFT reports earnings today."
    assert push.url == "tidings://briefing"
    # The briefing notification does not use up one of the day's 4 alerts.
    assert store.sent_count("u1", "push", NINE - timedelta(hours=1), NINE + timedelta(hours=1)) == 0
    # A second run rewrites the briefings and sends nothing again.
    again = run_briefing(store, senders, Links(), NINE)
    assert again == {"saved": 3, "push_already": 1, "push_quiet": 1}
    assert len(console.sent) == 1
