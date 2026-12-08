"""Market clock rules. Dates checked by hand against the published NYSE holiday list and the
2026 daylight saving dates (DST starts Sunday 2026-03-08, ends Sunday 2026-11-01)."""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from tidings.clock import in_price_window, in_tick_window, is_trading_day, to_ny


def utc(y: int, mo: int, d: int, h: int, mi: int = 0) -> datetime:
    return datetime(y, mo, d, h, mi, tzinfo=UTC)


@pytest.mark.parametrize(
    ("day", "open_"),
    [
        (date(2026, 11, 26), False),  # Thanksgiving
        (date(2026, 11, 27), True),  # day after Thanksgiving (early close, still a session)
        (date(2026, 12, 5), False),  # Saturday
        (date(2026, 12, 25), False),  # Christmas
        (date(2026, 7, 3), False),  # Independence Day observed (July 4 is a Saturday)
        (date(2026, 12, 7), True),  # ordinary Monday
    ],
)
def test_is_trading_day(day: date, open_: bool) -> None:
    assert is_trading_day(day) is open_


def test_naive_datetime_is_rejected() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        to_ny(datetime(2026, 12, 7, 15, 0))  # deliberately naive


def test_price_window_in_winter_is_utc_minus_5() -> None:
    # Friday 2026-03-06 is before DST: 9:30 New York = 14:30 UTC.
    assert not in_price_window(utc(2026, 3, 6, 13, 30))  # 8:30 New York
    assert in_price_window(utc(2026, 3, 6, 14, 30))  # 9:30 New York


def test_price_window_in_summer_is_utc_minus_4() -> None:
    # Monday 2026-03-09 is after DST starts: 9:30 New York = 13:30 UTC.
    assert in_price_window(utc(2026, 3, 9, 13, 30))


def test_price_window_closes_at_16_15() -> None:
    # Monday 2026-12-07 (winter): 16:15 New York = 21:15 UTC.
    assert in_price_window(utc(2026, 12, 7, 21, 15))
    assert not in_price_window(utc(2026, 12, 7, 21, 16))


def test_price_window_closed_on_holiday() -> None:
    # Thanksgiving at noon New York time.
    assert not in_price_window(utc(2026, 11, 26, 17, 0))


def test_tick_window_edges() -> None:
    # Monday 2026-12-07, winter time (UTC-5).
    assert not in_tick_window(utc(2026, 12, 7, 10, 59))  # 5:59
    assert in_tick_window(utc(2026, 12, 7, 11, 0))  # 6:00
    assert in_tick_window(utc(2026, 12, 8, 3, 0))  # Monday 22:00
    assert not in_tick_window(utc(2026, 12, 8, 3, 1))  # Monday 22:01


def test_tick_window_skips_weekend() -> None:
    # Saturday 2026-12-05 at noon New York.
    assert not in_tick_window(utc(2026, 12, 5, 17, 0))


# --- slots for jobs at set New York times -------------------------------------------------
def test_earnings_slots_in_winter_and_summer() -> None:
    from tidings.clock import EARNINGS_SLOTS, due_slot

    # Tuesday Dec 8, 2026 is in EST (UTC-5): 7:00 New York is 12:00 UTC.
    assert due_slot(utc(2026, 12, 8, 12, 0), EARNINGS_SLOTS) == utc(2026, 12, 8, 12, 0)
    # A run GitHub starts 40 minutes late still belongs to the 7:00 slot.
    assert due_slot(utc(2026, 12, 8, 12, 40), EARNINGS_SLOTS) == utc(2026, 12, 8, 12, 0)
    # 6:30 New York is before the slot; 8:15 is past its 75 minutes.
    assert due_slot(utc(2026, 12, 8, 11, 30), EARNINGS_SLOTS) is None
    assert due_slot(utc(2026, 12, 8, 13, 15), EARNINGS_SLOTS) is None
    # 20:30 New York on Tuesday is 01:30 UTC on Wednesday.
    assert due_slot(utc(2026, 12, 9, 1, 30), EARNINGS_SLOTS) == utc(2026, 12, 9, 1, 30)
    # Wednesday Jun 10, 2026 is in EDT (UTC-4): 17:00 New York is 21:00 UTC.
    assert due_slot(utc(2026, 6, 10, 21, 0), EARNINGS_SLOTS) == utc(2026, 6, 10, 21, 0)


def test_slots_only_on_their_days() -> None:
    from tidings.clock import EARNINGS_SLOTS, SUNDAY, SYNC_SLOTS, due_slot

    assert due_slot(utc(2026, 12, 12, 12, 0), EARNINGS_SLOTS) is None  # Saturday
    # Sync is Sunday 3:00 New York, 8:00 UTC in winter.
    assert due_slot(utc(2026, 12, 13, 8, 30), SYNC_SLOTS, SUNDAY) == utc(2026, 12, 13, 8, 0)
    assert due_slot(utc(2026, 12, 14, 8, 30), SYNC_SLOTS, SUNDAY) is None  # Monday
