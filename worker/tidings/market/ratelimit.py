"""A rate limiter: at most N calls in any rolling window of `per` seconds.

Finnhub's free key allows about 60 calls a minute; the worker stays at 55 (SPEC 8.1). SEC
asks for at most 10 requests a second; the worker stays at 5 (SPEC 8.2).

The clock and sleep are passed in so tests run instantly with a fake clock.
"""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable


class RateLimiter:
    def __init__(
        self,
        calls: int,
        per: float,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._calls = calls
        self._per = per
        self._clock = clock
        self._sleep = sleep
        self._recent: deque[float] = deque()  # start times of the calls inside the window

    def wait(self) -> None:
        """Block until one more call is allowed, then record it."""
        now = self._clock()
        # Forget calls that have left the window.
        while self._recent and now - self._recent[0] >= self._per:
            self._recent.popleft()
        if len(self._recent) >= self._calls:
            # Wait until the oldest call in the window is `per` seconds old.
            pause = self._per - (now - self._recent[0])
            self._sleep(pause)
            now += pause
            self._recent.popleft()
        self._recent.append(now)
