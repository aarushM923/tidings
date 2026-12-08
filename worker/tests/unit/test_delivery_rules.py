"""Delivery rules (SPEC 9.2 and 10.2) with hand-checked cases."""

from __future__ import annotations

from datetime import UTC, datetime, time

import pytest

from tidings.delivery.model import Alert, AlertEvent, Recipient
from tidings.delivery.rules import (
    channels_for,
    in_quiet_hours,
    plan_channel,
    price_alert_level,
    short_label,
    sms_text,
)

AT = datetime(2026, 12, 8, 15, 0, tzinfo=UTC)


def move(symbol: str, change: str, kind: str = "stock", summary: str = "") -> AlertEvent:
    return AlertEvent(
        id=f"e-{symbol}", symbol=symbol, kind="price_move", tier=1, title="", summary=summary,
        occurred_at=AT, payload={"change": change}, security_kind=kind,
    )  # fmt: skip


def alert(i: int) -> Alert:
    return Alert(AlertEvent(f"e{i}", f"S{i}", "filing_8k", 1, "New filing", "", AT))


# --- quiet hours: 20:59 sends, 21:00 is held, 6:59 is held, 7:00 sends -------------------
@pytest.mark.parametrize(
    ("at", "quiet"),
    [(time(20, 59), False), (time(21, 0), True), (time(6, 59), True), (time(7, 0), False),
     (time(0, 0), True), (time(12, 0), False)],
)  # fmt: skip
def test_quiet_hours_cross_midnight(at: time, quiet: bool) -> None:
    assert in_quiet_hours(at, time(21, 0), time(7, 0)) is quiet


def test_quiet_hours_inside_one_day_and_none() -> None:
    assert in_quiet_hours(time(13, 0), time(12, 0), time(14, 0)) is True
    assert in_quiet_hours(time(14, 0), time(12, 0), time(14, 0)) is False
    assert in_quiet_hours(time(3, 0), time(0, 0), time(0, 0)) is False  # start = end: none


# --- price levels (9.2) ---------------------------------------------------------------
@pytest.mark.parametrize(
    ("change", "last", "expected"),
    [("-0.0299", 0, None),  # 2.99% at normal sends nothing
     ("0.0300", 0, 1),  # exactly 3.00% sends level 1
     ("-0.0610", 1, 2),  # 6.10% after level 1 sends level 2
     ("0.0590", 1, None),  # 5.9% after level 1 sends nothing
     ("-0.0900", 2, 3)],
)  # fmt: skip
def test_price_levels_at_normal(change: str, last: int, expected: int | None) -> None:
    assert price_alert_level(move("AAPL", change), "normal", last) == expected


def test_an_etf_at_1_6_percent_sends_at_normal_and_sensitivity_changes_the_threshold() -> None:
    assert price_alert_level(move("SPY", "0.016", kind="etf"), "normal", 0) == 1
    assert price_alert_level(move("AAPL", "0.025", kind="stock"), "more", 0) == 1  # 2%
    assert price_alert_level(move("AAPL", "0.045", kind="stock"), "fewer", 0) is None  # 5%


# --- caps: the 4th push sends and the 5th is capped ---------------------------------------
def test_fourth_push_sends_fifth_is_capped() -> None:
    plan = plan_channel("push", [alert(4)], [], sent_today=3, quiet=False)
    assert [p.status for p in plan] == ["send"]
    plan = plan_channel("push", [alert(5)], [], sent_today=4, quiet=False)
    assert [p.status for p in plan] == ["capped"]


def test_texts_cap_at_two_and_emails_at_four() -> None:
    assert [p.status for p in plan_channel("sms", [alert(1), alert(2)], [], 1, False)] == [
        "send",
        "capped",
    ]
    assert [p.status for p in plan_channel("email", [alert(1)], [], 4, False)] == ["capped"]


# --- quiet hours hold push and text, never email --------------------------------------
def test_quiet_hours_hold_push_and_text_but_not_email() -> None:
    assert [p.status for p in plan_channel("push", [alert(1), alert(2)], [], 0, True)] == [
        "held_quiet",
        "held_quiet",
    ]
    assert [p.status for p in plan_channel("sms", [alert(1)], [], 0, True)] == ["held_quiet"]
    assert [p.status for p in plan_channel("email", [alert(1)], [], 0, True)] == ["send"]


# --- merging ----------------------------------------------------------------------------
def test_a_held_message_and_a_new_one_at_7_merge_into_one() -> None:
    plan = plan_channel("push", [alert(2)], [alert(1)], sent_today=0, quiet=False)
    assert len(plan) == 1
    assert plan[0].status == "send"
    assert [a.event.id for a in plan[0].alerts] == ["e1", "e2"]


def test_three_alerts_in_one_run_merge_and_two_do_not() -> None:
    three = plan_channel("push", [alert(1), alert(2), alert(3)], [], 0, False)
    assert [(p.status, len(p.alerts)) for p in three] == [("send", 3)]
    two = plan_channel("push", [alert(1), alert(2)], [], 0, False)
    assert [(p.status, len(p.alerts)) for p in two] == [("send", 1), ("send", 1)]


def test_a_merged_message_counts_once_against_the_cap() -> None:
    plan = plan_channel("push", [alert(1), alert(2), alert(3)], [], sent_today=3, quiet=False)
    assert [(p.status, len(p.alerts)) for p in plan] == [("send", 3)]


def test_nothing_to_send_plans_nothing() -> None:
    assert plan_channel("push", [], [], 0, False) == []


# --- channels ---------------------------------------------------------------------------
def test_channels_follow_the_settings() -> None:
    r = Recipient("u1", "a@b.test", push_tokens=("ExponentPushToken[x]",))
    assert channels_for(r) == ["push", "email"]
    assert channels_for(Recipient("u1", "a@b.test")) == ["email"]  # no device token
    assert channels_for(Recipient("u1", "a@b.test", instant_email_on=False)) == []
    assert channels_for(Recipient("u1", "a@b.test", sms_on=True, phone="+14155550123")) == [
        "email",
        "sms",
    ]


# --- words ------------------------------------------------------------------------------
def test_short_labels() -> None:
    assert short_label(move("AAPL", "-0.0619")) == "AAPL down 6.2%"
    e = AlertEvent("x", "NVDA", "earnings_result", 1, "Beat the EPS estimate by 8%", "", AT)
    assert short_label(e) == "NVDA earnings beat"
    assert short_label(AlertEvent("y", "MSFT", "filing_8k", 1, "Change", "", AT)) == "MSFT 8-K"


def test_sms_text_matches_the_spec_example_and_fits_one_segment() -> None:
    text = sms_text((Alert(move("AAPL", "-0.0619", summary="iPhone forecast cut.")),))
    assert text == (
        "Tidings: AAPL down 6.2% today. Likely cause: iPhone forecast cut. "
        "Open the app for details."
    )
    long = sms_text((Alert(move("AAPL", "-0.0619", summary="x" * 200)),))
    assert long == "Tidings: AAPL down 6.2% today. Open the app for details."
    merged = sms_text((Alert(move("AAPL", "-0.0619")), alert(1), alert(2)))
    assert merged == "Tidings: 3 updates, AAPL down 6.2%, S1 8-K, S2 8-K. Open the app for details."
    assert all(len(t) <= 160 for t in (text, long, merged))


def test_no_news_is_not_given_as_a_cause() -> None:
    text = sms_text(
        (Alert(move("AAPL", "0.031", summary="No clear news explains this move yet.")),)
    )
    assert text == "Tidings: AAPL up 3.1% today. Open the app for details."
