"""CUSIP or ISIN to ticker, through OpenFIGI (SPEC 19.3).

N-PORT names each holding by CUSIP (9 characters, US and Canada) and usually ISIN (12
characters, worldwide), not by ticker. OpenFIGI, run by Bloomberg, maps those codes to
tickers for free: https://www.openfigi.com/api/documentation

Published limits for the v3 mapping API without an API key (checked December 2026): 25
requests a minute per IP address and 10 jobs (codes) per request. A request over the limit
gets HTTP 429 with a `retry-after` header in seconds. This client sends 10 codes per request
and stays at 20 requests a minute, leaving room for clock differences.

Each job asks only for the US listing (exchCode "US", Bloomberg's composite for all US
exchanges), so a company listed in several countries comes back once, with its US ticker.
A code with no US listing comes back as None and the holding counts as "Other".
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any

import httpx

from tidings.config import APP_NAME
from tidings.market.ratelimit import RateLimiter

log = logging.getLogger(__name__)

MAPPING_URL = "https://api.openfigi.com/v3/mapping"
JOBS_PER_REQUEST = 10
REQUESTS_PER_MINUTE = 20
US_COMPOSITE = "US"
# Used when a 429 answer does not say how long to wait: the whole 60-second window.
DEFAULT_WAIT_SECONDS = 60.0


def make_client() -> httpx.Client:
    """An httpx client for OpenFIGI. The User-Agent names the app only, no person."""
    return httpx.Client(
        headers={"User-Agent": f"{APP_NAME}-worker/0.1", "Content-Type": "application/json"},
        timeout=30.0,
    )


def _wait_seconds(response: httpx.Response) -> float:
    """How long a 429 answer asks us to wait, from its headers."""
    for header in ("retry-after", "ratelimit-reset"):
        try:
            return max(float(response.headers[header]), 1.0)
        except (KeyError, ValueError):
            continue
    return DEFAULT_WAIT_SECONDS


def pick_ticker(answer: dict[str, Any]) -> str | None:
    """The US ticker from one job's answer, or None.

    An answer is {"data": [...]} when something matched, or {"warning": ...} or
    {"error": ...} when nothing did. The US composite row is preferred; failing that, a row
    that is its own composite (the main listing in its country).
    """
    rows = [r for r in answer.get("data") or [] if r.get("ticker")]
    best = next((r for r in rows if r.get("exchCode") == US_COMPOSITE), None)
    if best is None:
        best = next(
            (r for r in rows if r.get("figi") and r.get("figi") == r.get("compositeFIGI")), None
        )
    if best is None:
        return None
    # OpenFIGI writes share classes with a slash (BRK/B); the app uses the SEC's dash (BRK-B).
    return str(best["ticker"]).replace("/", "-")


class OpenFigi:
    def __init__(self, client: httpx.Client, sleep: Callable[[float], None] = time.sleep) -> None:
        self._client = client
        self._sleep = sleep
        self._limiter = RateLimiter(REQUESTS_PER_MINUTE, 60.0, sleep=sleep)
        self.requests = 0  # requests sent, for logs and tests

    def _post(self, jobs: list[dict[str, str]]) -> list[dict[str, Any]]:
        """Send one batch. On 429, wait as told and try once more; then give up."""
        for attempt in (1, 2):
            self._limiter.wait()
            self.requests += 1
            response = self._client.post(MAPPING_URL, json=jobs)
            if response.status_code == 429 and attempt == 1:
                wait = _wait_seconds(response)
                log.info("OpenFIGI asked us to slow down; waiting %.0f s", wait)
                self._sleep(wait)
                continue
            response.raise_for_status()
            answers = response.json()
            # The answer list lines up with the job list: answer i is for job i.
            if not isinstance(answers, list) or len(answers) != len(jobs):
                raise ValueError("OpenFIGI answer does not match the jobs sent")
            return answers
        raise AssertionError("unreachable: the second try always returns or raises")

    def tickers(self, ids: list[tuple[str, str]]) -> dict[tuple[str, str], str | None]:
        """US ticker for each (id type, value), like ("ID_CUSIP", "037833100") -> "AAPL".

        Repeated ids are asked once. Every id given is in the result, None when unmatched.
        """
        unique = list(dict.fromkeys(ids))  # drops repeats, keeps order
        out: dict[tuple[str, str], str | None] = {}
        for start in range(0, len(unique), JOBS_PER_REQUEST):
            batch = unique[start : start + JOBS_PER_REQUEST]
            jobs = [
                {"idType": id_type, "idValue": value, "exchCode": US_COMPOSITE}
                for id_type, value in batch
            ]
            for key, answer in zip(batch, self._post(jobs), strict=True):
                out[key] = pick_ticker(answer) if isinstance(answer, dict) else None
        return out
