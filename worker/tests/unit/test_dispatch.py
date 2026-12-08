"""Tier 1 dispatch end to end, with the in-memory store and the console sender."""

from __future__ import annotations

from datetime import UTC, datetime, time
from typing import Any

from tidings.delivery.dispatch import check_receipts, run_dispatch
from tidings.delivery.messages import Links
from tidings.delivery.model import AlertEvent, Message, Recipient
from tidings.delivery.senders import ConsoleSender, Senders, SendResult
from tidings.delivery.store import MemoryDeliveryStore

# 2026-12-08 is a Tuesday. 15:00 UTC is 10:00 in New York.
NOON = datetime(2026, 12, 8, 17, 0, tzinfo=UTC)  # 12:00 New York
TOKEN = "ExponentPushToken[abc]"


def ny(hour: int, minute: int = 0, day: int = 8) -> datetime:
    """A New York wall-clock time on a December day (UTC-5) as UTC."""
    return (
        datetime(2026, 12, day, hour + 5, minute, tzinfo=UTC)
        if hour < 19
        else datetime(2026, 12, day + 1, hour + 5 - 24, minute, tzinfo=UTC)
    )


def person(**kw: Any) -> Recipient:
    base: dict[str, Any] = {
        "user_id": "u1-0000-aaaa",
        "email": "owner@example.com",
        "push_tokens": (TOKEN,),
        "symbols": frozenset({"AAPL", "MSFT", "NVDA", "SPY"}),
        "instant_email_on": False,  # most tests look at push only
    }
    return Recipient(**{**base, **kw})


def price(symbol: str, change: str, at: datetime, eid: str | None = None) -> AlertEvent:
    return AlertEvent(
        id=eid or f"pm-{symbol}",
        symbol=symbol,
        kind="price_move",
        tier=1,
        title="",
        summary="No clear news explains this move yet.",
        occurred_at=at,
        payload={"change": change, "as_of": at.isoformat()},
        name=f"{symbol} Inc",
    )


def filing(symbol: str, n: int, at: datetime) -> AlertEvent:
    return AlertEvent(f"f-{symbol}-{n}", symbol, "filing_8k", 1, "Change involving the CFO",
                      "The CFO is stepping down.", at, {}, name=f"{symbol} Corp")  # fmt: skip


def setup(*events: AlertEvent, **kw: Any) -> tuple[MemoryDeliveryStore, ConsoleSender, Senders]:
    store = MemoryDeliveryStore(people=[person(**kw)], events=list(events))
    console = ConsoleSender()
    return store, console, Senders(console)


def statuses(store: MemoryDeliveryStore, channel: str = "push") -> list[str]:
    return [r["status"] for r in store.rows if r["channel"] == channel]


def test_a_tier_1_event_is_pushed_once_and_never_again() -> None:
    store, console, senders = setup(filing("MSFT", 1, NOON))
    assert run_dispatch(store, senders, Links(), NOON) == {"sent": 1}
    assert console.sent[0][1].title == "MSFT change involving the CFO"
    assert console.sent[0][1].body == "The CFO is stepping down."
    assert console.sent[0][1].url == "tidings://event/f-MSFT-1"
    # The message carries the id stored on its deliveries row, so an open can be matched.
    assert console.sent[0][1].message_id == store.rows[0]["message_id"] is not None
    assert run_dispatch(store, senders, Links(), NOON) == {}  # second run sends nothing
    assert len(console.sent) == 1


def test_stocks_not_on_the_watchlist_are_ignored() -> None:
    store, _, senders = setup(filing("TSLA", 1, NOON))
    assert run_dispatch(store, senders, Links(), NOON) == {}


def test_price_moves_alert_at_each_new_multiple_only() -> None:
    store, console, senders = setup(price("AAPL", "-0.0299", NOON))
    run_dispatch(store, senders, Links(), NOON)
    assert console.sent == []  # 2.99% at normal sends nothing

    store.events = [price("AAPL", "-0.0300", NOON)]
    run_dispatch(store, senders, Links(), NOON)
    assert [m.title for _, m in console.sent] == ["AAPL down 3.0%"]

    store.events = [price("AAPL", "-0.0590", NOON)]
    run_dispatch(store, senders, Links(), NOON)
    assert len(console.sent) == 1  # 5.9% after level 1 sends nothing

    store.events = [price("AAPL", "-0.0610", NOON)]
    run_dispatch(store, senders, Links(), NOON)
    assert [m.title for _, m in console.sent] == ["AAPL down 3.0%", "AAPL down 6.1%"]
    assert store.levels[("u1-0000-aaaa", "AAPL", NOON.date(), "down")] == 2


def test_a_reversal_starts_a_new_count() -> None:
    store, console, senders = setup(price("AAPL", "-0.031", NOON))
    run_dispatch(store, senders, Links(), NOON)
    store.events = [price("AAPL", "0.032", NOON)]
    run_dispatch(store, senders, Links(), NOON)
    assert [m.title for _, m in console.sent] == ["AAPL down 3.1%", "AAPL up 3.2%"]


def test_yesterdays_move_is_not_alerted() -> None:
    yesterday = datetime(2026, 12, 7, 20, 0, tzinfo=UTC)
    store, _, senders = setup(price("AAPL", "-0.05", yesterday))
    assert run_dispatch(store, senders, Links(), NOON) == {}


def test_the_fourth_push_sends_and_the_fifth_is_capped() -> None:
    store, console, senders = setup()
    for n in range(1, 6):
        store.events = [filing("MSFT", n, NOON)]
        run_dispatch(store, senders, Links(), NOON)
    assert statuses(store) == ["sent", "sent", "sent", "sent", "capped"]
    assert len(console.sent) == 4


def test_the_cap_resets_at_local_midnight() -> None:
    store, _, senders = setup()
    for n in range(1, 5):
        store.events = [filing("MSFT", n, NOON)]
        run_dispatch(store, senders, Links(), NOON)
    tomorrow = datetime(2026, 12, 9, 17, 0, tzinfo=UTC)
    store.events = [filing("MSFT", 5, tomorrow)]
    run_dispatch(store, senders, Links(), tomorrow)
    assert statuses(store)[-1] == "sent"


def test_quiet_hours_hold_push_but_not_email() -> None:
    at = ny(21, 0)
    store, console, senders = setup(filing("MSFT", 1, at), instant_email_on=True)
    assert run_dispatch(store, senders, Links(), at) == {"held_quiet": 1, "sent": 1}
    assert statuses(store, "push") == ["held_quiet"]
    assert statuses(store, "email") == ["sent"]
    assert [m.channel for _, m in console.sent] == ["email"]


def test_20_59_sends_and_6_59_is_held() -> None:
    store, _, senders = setup(filing("MSFT", 1, ny(20, 59)))
    run_dispatch(store, senders, Links(), ny(20, 59))
    assert statuses(store) == ["sent"]
    early = datetime(2026, 12, 9, 11, 59, tzinfo=UTC)  # 6:59 New York
    store2, _, senders2 = setup(filing("MSFT", 2, early))
    run_dispatch(store2, senders2, Links(), early)
    assert statuses(store2) == ["held_quiet"]


def test_a_held_push_and_a_new_one_at_7_go_out_as_one_message() -> None:
    night = ny(22, 0)
    seven = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)  # 7:00 New York
    store, console, senders = setup(filing("MSFT", 1, night))
    run_dispatch(store, senders, Links(), night)
    assert console.sent == []
    store.events = [filing("MSFT", 1, night), filing("NVDA", 1, seven)]
    assert run_dispatch(store, senders, Links(), seven) == {"sent": 1}
    assert len(console.sent) == 1
    message = console.sent[0][1]
    assert message.title == "2 updates"
    assert message.body == "MSFT 8-K, NVDA 8-K"
    assert message.url == "tidings://updates"
    assert statuses(store) == ["sent", "sent"]
    assert store.rows[0]["message_id"] == store.rows[1]["message_id"]


def test_three_alerts_in_one_run_become_one_message_that_counts_once() -> None:
    store, console, senders = setup(
        price("AAPL", "-0.062", NOON), filing("MSFT", 1, NOON), filing("NVDA", 1, NOON)
    )
    assert run_dispatch(store, senders, Links(), NOON) == {"sent": 1}
    assert console.sent[0][1].body == "AAPL down 6.2%, MSFT 8-K, NVDA 8-K"
    assert (
        store.sent_count("u1-0000-aaaa", "push", NOON.replace(hour=5), NOON.replace(hour=23)) == 1
    )
    assert all(r["bundle"] == "merged_alert" for r in store.rows)


def test_a_move_held_at_two_levels_is_told_once() -> None:
    night = ny(22, 0)
    seven = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
    # Level 1 and level 2 of the same move are both held overnight, then told as one line.
    store, console, senders = setup(price("AAPL", "-0.031", night, "pm"))
    store.people = [person(quiet_start=time(21, 0), quiet_end=time(7, 0))]
    run_dispatch(store, senders, Links(), night)
    store.events = [price("AAPL", "-0.062", night, "pm")]
    run_dispatch(store, senders, Links(), night)
    assert statuses(store) == ["held_quiet", "held_quiet"]
    # At 7:00 the move is from yesterday, so nothing new; only what was held goes out.
    run_dispatch(store, senders, Links(), seven)
    assert [(m.title, m.body) for _, m in console.sent] == [
        ("AAPL down 6.2%", "No clear news explains this move yet.")
    ]


def test_live_senders_are_used_only_for_the_allowlist() -> None:
    class Live:
        def __init__(self) -> None:
            self.calls = 0

        def send(self, to: Recipient, message: Message) -> SendResult:
            self.calls += 1
            return SendResult(ok=True, provider_id="t1", tickets=(("t1", TOKEN),))

    live = Live()
    store = MemoryDeliveryStore(
        people=[person(), person(user_id="u2-0000-bbbb")], events=[filing("MSFT", 1, NOON)]
    )
    console = ConsoleSender()
    senders = Senders(console, {"push": live}, frozenset({"u1-0000-aaaa"}))
    run_dispatch(store, senders, Links(), NOON)
    assert live.calls == 1
    assert [u for u, _ in console.sent] == ["u2-0000-bbbb"]
    assert store.tickets == {"t1": (TOKEN, 1, None)}


def test_a_failed_send_is_recorded_and_not_retried() -> None:
    class Broken:
        def send(self, to: Recipient, message: Message) -> SendResult:
            return SendResult(ok=False, error="HTTP 500")

    store, console, _ = setup(filing("MSFT", 1, NOON))
    senders = Senders(console, {"push": Broken()}, frozenset({"u1-0000-aaaa"}))
    assert run_dispatch(store, senders, Links(), NOON) == {"failed": 1}
    assert store.rows[0]["error"] == "HTTP 500"
    assert run_dispatch(store, senders, Links(), NOON) == {}


def test_uninstalled_apps_lose_their_token() -> None:
    class Push:
        def __init__(self) -> None:
            self.client = None

        def receipts(self, ids: list[str]) -> dict[str, str | None]:
            return {"t1": "DeviceNotRegistered", "t2": None}

    store, _, _ = setup()
    store.save_tickets(1, [("t1", TOKEN), ("t2", "ExponentPushToken[other]")])
    stats = check_receipts(store, Push(), NOON)  # type: ignore[arg-type]
    assert stats == {"receipts": 2, "receipt_errors": 1, "tokens_invalid": 1}
    assert TOKEN in store.invalid
    assert store.recipients()[0].push_tokens == ()
    assert store.unchecked_tickets(NOON) == []


def test_no_channels_means_no_rows() -> None:
    store, _, senders = setup(filing("MSFT", 1, NOON), push_tokens=())
    assert run_dispatch(store, senders, Links(), NOON) == {}
    assert store.rows == []


def test_texts_stop_for_the_month_at_the_budget() -> None:
    from tidings.delivery.dispatch import MAX_TEXTS_PER_MONTH, month_start
    from tidings.delivery.store import DeliveryRow

    assert MAX_TEXTS_PER_MONTH == 2500  # $50 at 2 cents a text
    assert month_start(NOON) == datetime(2026, 12, 1, 5, 0, tzinfo=UTC)  # midnight New York
    store, console, senders = setup(
        filing("MSFT", 1, NOON), push_tokens=(), sms_on=True, phone="+14155550123"
    )
    # 2,500 texts already sent to other people this month.
    store.add([DeliveryRow(f"other-{i}", "sms", "sent", event_id=f"x{i}", sent_at=NOON)
               for i in range(MAX_TEXTS_PER_MONTH)])  # fmt: skip
    stats = run_dispatch(store, senders, Links(), NOON)
    assert stats == {"text_budget_reached": 1, "capped": 1}
    assert console.sent == []
    # A new month starts the count again.
    january = datetime(2027, 1, 4, 17, 0, tzinfo=UTC)
    store.events = [filing("MSFT", 2, january)]
    assert run_dispatch(store, senders, Links(), january) == {"sent": 1}
