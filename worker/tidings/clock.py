"""Market clock: New York time and the NYSE trading calendar.

GitHub Actions cron runs in UTC and does not know about daylight saving time or market
holidays. So the cron files only wake the worker up, and this module decides whether a job is
actually due. All functions take an explicit `now` so tests can use fixed times.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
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


# Jobs that run at set New York times (SPEC 9.5). The cron files wake the worker every half
# hour around each time in both EST and EDT; the job runs at the first wake-up inside its
# window and is skipped at the others (see `due_slot` and db.ran_ok_since).
EARNINGS_SLOTS = (time(7, 0), time(17, 0), time(20, 30))
SYNC_SLOTS = (time(3, 0),)
WEEKDAYS = frozenset(range(5))  # Monday is 0
SUNDAY = frozenset({6})
SATURDAY = frozenset({5})
DIGEST_SLOTS = (time(7, 0),)  # weekdays (SPEC 9.5)
WEEKLY_SLOTS = (time(9, 0),)  # Saturday
METRICS_SLOTS = (time(8, 0),)  # Monday
BRIEFING_SLOTS = (time(9, 0),)  # trading days: the morning briefing
MONDAY = frozenset({0})
# GitHub can start a scheduled run well after its cron time, so a slot stays open this long.
SLOT_GRACE = timedelta(minutes=75)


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


def due_slot(
    now: datetime,
    slots: tuple[time, ...],
    days: frozenset[int] = WEEKDAYS,
    grace: timedelta = SLOT_GRACE,
) -> datetime | None:
    """The start (in UTC) of the slot `now` falls in, or None when no slot is open.

    A slot is open from its New York time until `grace` later, on the given weekdays.
    For example with slots 7:00 and 17:00, 7:40 New York time on a Tuesday gives Tuesday
    7:00 (12:00 UTC in winter), and 9:00 gives None.
    """
    ny = to_ny(now)
    if ny.weekday() not in days:
        return None
    for t in slots:
        start = datetime.combine(ny.date(), t, tzinfo=NY)
        if start <= ny < start + grace:
            return start.astimezone(UTC)
    return None
