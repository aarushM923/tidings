"""Market clock: New York time and the NYSE trading calendar.

GitHub Actions cron runs in UTC and does not know about daylight saving time or market
holidays. So the cron files only wake the worker up, and this module decides whether a job is
actually due. All functions take an explicit `now` so tests can use fixed times.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from functools import lru_cache
from zoneinfo import ZoneInfo

import exchange_calendars as xcals
import pandas as pd

from tidings.config import MARKET_TZ

NY = ZoneInfo(MARKET_TZ)

# Price moves are checked from the open until 15 minutes after the close (SPEC 9.2), so the
# closing auction print is included.
PRICE_WINDOW_START = time(9, 30)
PRICE_WINDOW_END = time(16, 15)

# The tick job runs from 6:00 to 22:00 on weekdays (SPEC 9.5).
TICK_WINDOW_START = time(6, 0)
TICK_WINDOW_END = time(22, 0)


@lru_cache(maxsize=1)
def _nyse() -> xcals.ExchangeCalendar:
    # XNYS is the exchange_calendars code for the New York Stock Exchange.
    return xcals.get_calendar("XNYS")


def utc_now() -> datetime:
    """The current time in UTC. Jobs call this once and pass the value down, so tests can
    use a fixed time instead."""
    return datetime.now(UTC)


def to_ny(now: datetime) -> datetime:
    """Convert an aware datetime (any zone) to New York time."""
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    return now.astimezone(NY)


def is_trading_day(day: date) -> bool:
    """True if the NYSE is open on this date (weekends and market holidays are False)."""
    return bool(_nyse().is_session(pd.Timestamp(day)))


def in_price_window(now: datetime) -> bool:
    """True during 9:30 to 16:15 New York time on a trading day."""
    ny = to_ny(now)
    return is_trading_day(ny.date()) and PRICE_WINDOW_START <= ny.time() <= PRICE_WINDOW_END


def in_tick_window(now: datetime) -> bool:
    """True from 6:00 to 22:00 New York time, Monday to Friday."""
    ny = to_ny(now)
    return ny.weekday() < 5 and TICK_WINDOW_START <= ny.time() <= TICK_WINDOW_END
