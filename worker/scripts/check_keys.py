"""Check that every key in .env works, with one tiny live request per service.

Run it on purpose, from the worker folder:   .venv/bin/python scripts/check_keys.py

This is one of the few scripts that calls real services (tests never do). It prints only
"ok" or the error for each service, never a key.
"""

from __future__ import annotations

import sys
from collections.abc import Callable

import httpx

from tidings.config import APP_NAME, get_settings


def check_finnhub(c: httpx.Client) -> str:
    key = get_settings().require("finnhub_api_key")
    r = c.get(
        "https://finnhub.io/api/v1/quote",
        params={"symbol": "AAPL"},
        headers={"X-Finnhub-Token": key},
    )
    r.raise_for_status()
    return f"AAPL last price {r.json()['c']}"


def check_sec(c: httpx.Client) -> str:
    email = get_settings().require("sec_contact_email")
    r = c.get(
        "https://www.sec.gov/files/company_tickers.json",
        headers={"User-Agent": f"{APP_NAME} {email}"},
    )
    r.raise_for_status()
    return f"{len(r.json())} tickers in the SEC list"


def check_fred(c: httpx.Client) -> str:
    key = get_settings().require("fred_api_key")
    r = c.get(
        "https://api.stlouisfed.org/fred/series/observations",
        params={
            "series_id": "DTB3",
            "api_key": key,
            "file_type": "json",
            "sort_order": "desc",
            "limit": 1,
        },
    )
    r.raise_for_status()
    obs = r.json()["observations"][0]
    return f"3-month T-bill {obs['value']}% on {obs['date']}"


def check_anthropic(c: httpx.Client) -> str:
    s = get_settings()
    key = s.require("anthropic_api_key")
    # Counting tokens is free, so this checks the key without spending credit.
    r = c.post(
        "https://api.anthropic.com/v1/messages/count_tokens",
        headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
        json={
            "model": s.llm_model or "claude-haiku-5-5",
            "messages": [{"role": "user", "content": "ping"}],
        },
    )
    r.raise_for_status()
    return "key accepted"


def _supabase(c: httpx.Client, key: str, path: str) -> httpx.Response:
    url = get_settings().require("supabase_url").rstrip("/")
    return c.get(url + path, headers={"apikey": key, "Authorization": f"Bearer {key}"})


def check_supabase_publishable(c: httpx.Client) -> str:
    import os

    key = os.environ.get("SUPABASE_ANON_KEY", "")
    r = _supabase(c, key, "/auth/v1/settings")
    r.raise_for_status()
    return "project reachable, publishable key accepted"


def check_supabase_secret(c: httpx.Client) -> str:
    key = get_settings().require("supabase_service_role_key")
    # Listing auth users needs the secret key; a wrong key gets 401.
    r = _supabase(c, key, "/auth/v1/admin/users?per_page=1")
    r.raise_for_status()
    return "secret key accepted"


CHECKS: dict[str, Callable[[httpx.Client], str]] = {
    "Finnhub": check_finnhub,
    "SEC EDGAR": check_sec,
    "FRED": check_fred,
    "Anthropic": check_anthropic,
    "Supabase publishable": check_supabase_publishable,
    "Supabase secret": check_supabase_secret,
}


def main() -> int:
    failures = 0
    with httpx.Client(timeout=20) as c:
        for name, check in CHECKS.items():
            try:
                print(f"{name:22} ok: {check(c)}")
            except httpx.HTTPStatusError as e:
                failures += 1
                print(f"{name:22} FAILED: HTTP {e.response.status_code}")
            except Exception as e:  # report and keep going; the message never holds a key
                failures += 1
                print(f"{name:22} FAILED: {type(e).__name__}: {e}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
