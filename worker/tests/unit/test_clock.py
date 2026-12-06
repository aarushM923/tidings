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
