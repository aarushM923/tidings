"""Price move math (SPEC 9.2) and number formats. Every expected value is worked by hand."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

from tidings.events.fmt import big_money, money, shares, signed_money, signed_pct
from tidings.events.prices import (
    MoveInput,
    build_price_event,
    day_change,
    level,
    new_alert_level,
    threshold,
)

D = Decimal
NORMAL_STOCK = threshold("stock", "normal")  # 3%


# --- the five cases SPEC 9.2 lists ---------------------------------------------------------


def test_2_99_percent_at_normal_sends_nothing() -> None:
    assert new_alert_level(D("-0.0299"), NORMAL_STOCK, 0) is None


def test_3_00_percent_sends_level_1() -> None:
    # Exactly 3% must count. 0.03 / 0.03 is exactly 1 in Decimal.
    assert new_alert_level(D("0.0300"), NORMAL_STOCK, 0) == 1


def test_6_10_percent_after_level_1_sends_level_2() -> None:
    # floor(6.10 / 3) = floor(2.033) = 2, and 2 > 1.
    assert new_alert_level(D("-0.0610"), NORMAL_STOCK, 1) == 2


def test_5_9_percent_after_level_1_sends_nothing() -> None:
    # floor(5.9 / 3) = 1, not above the level already sent.
    assert new_alert_level(D("-0.059"), NORMAL_STOCK, 1) is None


def test_etf_at_1_6_percent_sends_at_normal() -> None:
    # ETF threshold at normal is 1.5%; floor(1.6 / 1.5) = 1.
    assert new_alert_level(D("0.016"), threshold("etf", "normal"), 0) == 1


# --- the rest of the math ------------------------------------------------------------------


def test_thresholds_by_sensitivity() -> None:
    assert [threshold("stock", s) for s in ("fewer", "normal", "more")] == [
        D("0.05"),
        D("0.03"),
        D("0.02"),
    ]
    assert [threshold("etf", s) for s in ("fewer", "normal", "more")] == [
        D("0.025"),
        D("0.015"),
        D("0.01"),
    ]
    # ADRs use the stock thresholds.
    assert threshold("adr", "normal") == D("0.03")


def test_day_change() -> None:
    # (345.87 - 368.70) / 368.70 = -22.83 / 368.70 = -0.061920...
    change = day_change(D("345.87"), D("368.70"))
    assert round(change, 6) == D("-0.061920")


def test_level_three_alerts_in_one_day() -> None:
    # A fall of 3%, then 6%, then 9% at normal gives levels 1, 2, 3.
    assert [level(D(x), NORMAL_STOCK) for x in ("-0.03", "-0.06", "-0.09")] == [1, 2, 3]


# --- the day's event -------------------------------------------------------------------------

AT = datetime(2026, 12, 8, 15, 0, tzinfo=UTC)
DAY = date(2026, 12, 8)


def move(price: str, at: datetime = AT) -> MoveInput:
    return MoveInput("AAPL", "Apple", "stock", D(price), D("368.70"), at, DAY)


def test_small_move_makes_no_event() -> None:
    # -1.9% is under the smallest stock threshold (2%).
    assert build_price_event(move("361.70"), None, "", []) is None


def test_event_text_and_numbers() -> None:
    e = build_price_event(move("345.87"), None, "No clear news explains this move yet.", [])
    assert e is not None
    assert e.title == "Down 6.2% to $345.87"
    assert e.dedupe_key == "price_move:AAPL:2026-12-08"
    assert e.tier == 1
    assert e.numbers == [
        ("Price", "$345.87"),
        ("Previous close", "$368.70"),
        ("Change", "\u2212$22.83 (\u22126.19%)"),
    ]


def test_update_keeps_the_days_largest_move() -> None:
    first = build_price_event(move("345.87"), None, "", [])
    assert first is not None
    later = datetime(2026, 12, 8, 18, 0, tzinfo=UTC)
    # The stock recovers to -2.5%: the largest move (-6.19%) and its time are kept.
    second = build_price_event(move("359.48", later), first.payload(), "", [])
    assert second is not None
    assert second.title == "Down 2.5% to $359.48"
    assert ("Largest move today", "\u22126.2%") in second.numbers
    assert second.occurred_at == AT


def test_update_keeps_existing_event_even_below_threshold() -> None:
    first = build_price_event(move("345.87"), None, "", [])
    assert first is not None
    # Back to -0.5%: still updated, because the day's event already exists.
    assert build_price_event(move("366.86"), first.payload(), "", []) is not None


# --- formats --------------------------------------------------------------------------------


def test_money_formats() -> None:
    assert money(D("345.87")) == "$345.87"
    assert money(D("1012.3")) == "$1,012.30"
    assert signed_money(D("5.65")) == "+$5.65"
    assert signed_money(D("-22.83")) == "\u2212$22.83"
    assert signed_pct(D("0.0309")) == "+3.1%"
    assert signed_pct(D("-0.0619"), 2) == "\u22126.19%"


def test_big_money() -> None:
    assert big_money(D("419892")) == "$420K"
    assert big_money(D("6400000")) == "$6.4M"
    assert big_money(D("6000000")) == "$6M"
    assert big_money(D("94900000000")) == "$94.9B"
    assert big_money(D("159451973892")) == "$159.5B"
    assert big_money(D("850")) == "$850.00"


def test_shares() -> None:
    assert shares(1320) == "1,320"
    assert shares(D("26500.0")) == "26,500"
    assert shares(D("12.345")) == "12.35"
