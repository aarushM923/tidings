"""Daily digest and weekly summary, with hand-checked numbers."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

from tidings.delivery.bundles import (
    build_digest,
    day_change,
    event_line,
    run_digest,
    run_weekly,
    week_change,
)
from tidings.delivery.messages import Links
from tidings.delivery.model import AlertEvent, Recipient
from tidings.delivery.senders import ConsoleSender, Senders
from tidings.delivery.store import MemoryDeliveryStore

SEVEN = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)  # Wednesday 7:00 New York
SATURDAY = datetime(2026, 12, 12, 14, 0, tzinfo=UTC)  # Saturday 9:00 New York
D = Decimal
M = "\u2212"  # the real minus sign the app and emails use


def person(**kw: Any) -> Recipient:
    base: dict[str, Any] = {"user_id": "u1-0000-aaaa", "email": "owner@example.com",
                            "symbols": frozenset({"AAPL", "MSFT"}),
                            "push_tokens": ("ExponentPushToken[a]",)}  # fmt: skip
    return Recipient(**{**base, **kw})


def ev(eid: str, symbol: str, kind: str, tier: int, title: str, summary: str,
       at: datetime, **payload: Any) -> AlertEvent:  # fmt: skip
    return AlertEvent(eid, symbol, kind, tier, title, summary, at, payload, created_at=at)


def closes() -> dict[str, list[tuple[date, Decimal]]]:
    return {
        "AAPL": [(date(2026, 12, 1), D("360.00")), (date(2026, 12, 7), D("368.70")),
                 (date(2026, 12, 8), D("345.87"))],
        "SPY": [(date(2026, 12, 7), D("600.00")), (date(2026, 12, 8), D("594.00"))],
        "QQQ": [(date(2026, 12, 7), D("500.00")), (date(2026, 12, 8), D("505.00"))],
    }  # fmt: skip


def test_day_and_week_change() -> None:
    # (345.87 - 368.70) / 368.70 = -0.06192 -> -6.2%
    assert day_change(closes()["AAPL"]) == f"Closed at $345.87, {M}6.2%"
    # (345.87 - 360.00) / 360.00 = -0.03925 -> -3.9%, against Dec 1 (7 days before Dec 8)
    assert week_change(closes()["AAPL"], date(2026, 12, 12)) == f"{M}3.9% this week, to $345.87"
    assert week_change([(date(2026, 12, 8), D("10"))], date(2026, 12, 12)) == "Last close $10.00"
    assert day_change([]) is None


def test_event_lines() -> None:
    move = ev("1", "AAPL", "price_move", 1, "Down 6.2% to $345.87", "iPhone forecast cut.", SEVEN)
    assert event_line(move) == "Down 6.2% to $345.87. iPhone forecast cut."
    quiet = ev("2", "AAPL", "price_move", 1, "Up 3.1% to $10.00",
               "No clear news explains this move yet.", SEVEN)  # fmt: skip
    assert event_line(quiet) == "Up 3.1% to $10.00."
    filing = ev("3", "MSFT", "filing_8k", 2, "New 8-K filing", "Microsoft signed a deal.", SEVEN)
    assert event_line(filing) == "Microsoft signed a deal."


def test_digest_lists_companies_with_news_earnings_and_the_market() -> None:
    events = [
        ev("1", "AAPL", "price_move", 1, "Down 6.2% to $345.87", "iPhone forecast cut.", SEVEN,
           sources=[{"name": "Reuters", "url": "https://example.com/r"}]),
        ev("2", "MSFT", "earnings_upcoming", 2, "Earnings next trading day, Thu Dec 10",
           "Microsoft reports on Thursday Dec 10.", SEVEN, report_date="2026-12-10"),
        ev("3", "MSFT", "analyst_trend", 3, "Analysts rate it 30 buy", "", SEVEN),
        ev("4", "TSLA", "filing_8k", 1, "Not mine", "", SEVEN),
    ]  # fmt: skip
    d = build_digest(person(), events, closes(), {"AAPL": "Apple"}, date(2026, 12, 9), Links())
    assert d is not None
    assert d.items == 2
    assert d.subject == "2 updates for AAPL"
    assert f"Apple (AAPL)\nClosed at $345.87, {M}6.2%\n" in d.text
    assert "- Down 6.2% to $345.87. iPhone forecast cut. (https://example.com/r)" in d.text
    assert "Earnings this week\n- MSFT. Microsoft reports on Thursday Dec 10." in d.text
    assert f"Market\n- SPY {M}1.0%, QQQ +1.0%." in d.text
    assert "Analysts" not in d.text  # tier 3 is not in the digest
    assert "TSLA" not in d.text


def test_no_digest_without_a_tier_1_or_2_item() -> None:
    events = [ev("3", "MSFT", "analyst_trend", 3, "Analysts rate it 30 buy", "", SEVEN)]
    assert build_digest(person(), events, closes(), {}, date(2026, 12, 9), Links()) is None


def test_run_digest_sends_once_and_the_next_one_starts_after_it() -> None:
    first = ev("1", "AAPL", "filing_8k", 1, "Change involving the CFO", "The CFO left.",
               SEVEN - timedelta(hours=3))  # fmt: skip
    store = MemoryDeliveryStore(people=[person()], events=[first], daily=closes())
    console = ConsoleSender()
    senders = Senders(console)
    assert run_digest(store, senders, Links(), SEVEN) == {"sent": 1}
    assert run_digest(store, senders, Links(), SEVEN) == {"nothing_new": 1}
    # Even with news that came in since, the same morning's digest is not sent twice.
    store.events.append(ev("2", "MSFT", "filing_8k", 1, "t", "s", SEVEN - timedelta(minutes=1)))
    store.rows[0]["sent_at"] = SEVEN - timedelta(minutes=2)
    assert run_digest(store, senders, Links(), SEVEN) == {"already": 1}
    assert console.sent[0][1].channel == "email"
    # The MSFT filing came after that digest went out, so it is in the next morning's.
    tomorrow = SEVEN + timedelta(days=1)
    assert run_digest(store, senders, Links(), tomorrow) == {"sent": 1}
    assert "MSFT" in console.sent[1][1].title and "AAPL" not in console.sent[1][1].title
    # The morning after, nothing new: no email.
    assert run_digest(store, senders, Links(), tomorrow + timedelta(days=1)) == {"nothing_new": 1}
    assert len(console.sent) == 2


def test_digest_respects_the_switches() -> None:
    store = MemoryDeliveryStore(
        people=[person(digest_on=False), person(user_id="u2", email_on=False)],
        events=[ev("1", "AAPL", "filing_8k", 1, "t", "s", SEVEN - timedelta(hours=1))],
    )
    assert run_digest(store, Senders(ConsoleSender()), Links(), SEVEN) == {}


def test_weekly_summary_email_and_push() -> None:
    week = [
        ev("1", "AAPL", "price_move", 1, "Down 6.2% to $345.87", "iPhone forecast cut.",
           SATURDAY - timedelta(days=3)),
        ev("2", "AAPL", "insider_sell", 3, "CEO sold $5M", "The CEO sold 14,000 shares.",
           SATURDAY - timedelta(days=2)),
        ev("3", "MSFT", "analyst_trend", 3, "Analysts rate it 30 buy, 8 hold, 1 sell", "",
           SATURDAY - timedelta(days=40)),
    ]  # fmt: skip
    store = MemoryDeliveryStore(people=[person()], events=week, daily=closes(),
                                company_names={"AAPL": "Apple", "MSFT": "Microsoft"})  # fmt: skip
    console = ConsoleSender()
    stats = run_weekly(store, Senders(console), Links(), SATURDAY)
    assert stats == {"email_sent": 1, "push_sent": 1}
    email = console.sent[0][1]
    assert email.title == "Your week, 2 updates"
    assert f"Apple (AAPL)\n{M}3.9% this week, to $345.87" in email.body
    assert "- The CEO sold 14,000 shares." in email.body
    assert "Microsoft (MSFT)\n- Nothing new this week." in email.body
    assert "- No insider buying or selling filed this week." in email.body
    assert "- Analysts rate it 30 buy, 8 hold, 1 sell." in email.body
    push = console.sent[1][1]
    assert (push.title, push.body) == ("Your weekly summary is ready",
                                       "2 updates for the stocks you follow.")  # fmt: skip
    assert run_weekly(store, Senders(console), Links(), SATURDAY) == {
        "email_already": 1,
        "push_already": 1,
    }
