"""Retries, backoff and the download cache. httpx.MockTransport answers instead of a server."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest

from tidings.http import cached_get_text, get_with_retry
from tidings.sec.edgar import Edgar, make_client


def _client(statuses: list[int], seen: list[httpx.Request]) -> httpx.Client:
    """A client whose answers are the given status codes, in order."""
    answers = iter(statuses)

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(next(answers), text="body")

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_retries_a_server_error_then_succeeds() -> None:
    seen: list[httpx.Request] = []
    waits: list[float] = []
    response = get_with_retry(_client([503, 200], seen), "https://x.test/a", sleep=waits.append)
    assert response.text == "body"
    assert len(seen) == 2
    assert waits == [1.0]


def test_gives_up_after_three_tries_with_growing_waits() -> None:
    seen: list[httpx.Request] = []
    waits: list[float] = []
    with pytest.raises(httpx.HTTPStatusError):
        get_with_retry(_client([429, 500, 502], seen), "https://x.test/a", sleep=waits.append)
    assert len(seen) == 3
    assert waits == [1.0, 2.0]


def test_does_not_retry_a_client_error() -> None:
    seen: list[httpx.Request] = []
    waits: list[float] = []
    with pytest.raises(httpx.HTTPStatusError):
        get_with_retry(_client([404], seen), "https://x.test/a", sleep=waits.append)
    assert len(seen) == 1
    assert waits == []


def test_retries_a_dropped_connection() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise httpx.ConnectError("reset", request=request)
        return httpx.Response(200, text="ok")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    assert get_with_retry(client, "https://x.test/a", sleep=lambda _s: None).text == "ok"
    assert calls == 2


NOW = datetime(2026, 12, 13, 8, 0, tzinfo=UTC)


def _set_mtime(path: Path, when: datetime) -> None:
    os.utime(path, (when.timestamp(), when.timestamp()))


def test_fresh_cache_is_used_without_a_download(tmp_path: Path) -> None:
    cache = tmp_path / "list.json"
    cache.write_text("cached")
    _set_mtime(cache, NOW - timedelta(hours=1))
    seen: list[httpx.Request] = []
    text = cached_get_text(
        _client([], seen), "https://x.test/a", cache, max_age=timedelta(hours=20), now=NOW
    )
    assert text == "cached"
    assert seen == []


def test_stale_cache_is_downloaded_again_and_saved(tmp_path: Path) -> None:
    cache = tmp_path / "sub" / "list.json"
    cache.parent.mkdir()
    cache.write_text("old")
    _set_mtime(cache, NOW - timedelta(hours=21))
    seen: list[httpx.Request] = []
    text = cached_get_text(
        _client([200], seen), "https://x.test/a", cache, max_age=timedelta(hours=20), now=NOW
    )
    assert text == "body"
    assert cache.read_text() == "body"
    assert len(seen) == 1


def test_sec_client_names_itself_with_a_contact_email(tmp_path: Path) -> None:
    """SEC rejects anonymous clients (SPEC 8.2)."""
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"fields": [], "data": []})

    client = make_client("owner@example.com")
    client._transport = httpx.MockTransport(handler)  # swap the network for the fake
    edgar = Edgar(client, cache_dir=tmp_path)
    assert edgar.company_tickers_exchange(NOW) == {"fields": [], "data": []}
    assert seen[0].headers["User-Agent"] == "Tidings owner@example.com"
    assert str(seen[0].url) == "https://www.sec.gov/files/company_tickers_exchange.json"
    # Saved for the next run.
    assert (tmp_path / "company_tickers_exchange.json").exists()
