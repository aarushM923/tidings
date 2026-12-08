"""Downloading with retries and a file cache, shared by every outside source.

Rules from SPEC 8.1 and 8.2:
- Retry on 429 (too many requests) and 5xx (server errors) up to 3 tries, waiting longer
  each time (1 s, then 2 s). Other errors fail at once.
- Keep a copy of what was downloaded so a rerun does not fetch it again.

Tests pass a fake `sleep` and an httpx client with a mock transport, so nothing here touches
the network during tests.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

import httpx

log = logging.getLogger(__name__)

RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
MAX_TRIES = 3


def get_with_retry(
    client: httpx.Client,
    url: str,
    *,
    tries: int = MAX_TRIES,
    sleep: Callable[[float], None] = time.sleep,
) -> httpx.Response:
    """GET a URL, retrying 429 and 5xx answers and dropped connections with backoff."""
    for attempt in range(1, tries + 1):
        try:
            response = client.get(url)
        except httpx.TransportError:
            # The connection failed before any answer arrived. Retry unless out of tries.
            if attempt == tries:
                raise
        else:
            if response.status_code not in RETRY_STATUSES or attempt == tries:
                response.raise_for_status()
                return response
        wait = 2.0 ** (attempt - 1)  # 1 s, 2 s, 4 s ...
        log.info("Retrying %s in %.0f s (try %d of %d)", url, wait, attempt + 1, tries)
        sleep(wait)
    raise AssertionError("unreachable: the loop always returns or raises")


def cached_get_text(
    client: httpx.Client,
    url: str,
    cache_file: Path,
    *,
    max_age: timedelta,
    now: datetime,
    sleep: Callable[[float], None] = time.sleep,
) -> str:
    """Return the body of `url`, reusing `cache_file` if it is younger than `max_age`."""
    if cache_file.exists():
        modified = datetime.fromtimestamp(cache_file.stat().st_mtime, tz=now.tzinfo)
        if now - modified < max_age:
            return cache_file.read_text(encoding="utf-8")
    text = get_with_retry(client, url, sleep=sleep).text
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(text, encoding="utf-8")
    return text
