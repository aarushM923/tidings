"""End-to-end check of the delete-account function against local Supabase (`make dev`).

Signs up a throwaway user with a real email code (read from the local Mailpit inbox, which
catches every email the local stack sends), gives them a watchlist, consent and app events,
calls the function, and checks that every row tied to them is gone (Phase 2 acceptance).
Skipped when local Supabase is not running.
"""

from __future__ import annotations

import re
import time
import uuid
from typing import Any

import httpx
import psycopg
import pytest

from tidings.db import LOCAL_DATABASE_URL

pytestmark = pytest.mark.integration

API = "http://127.0.0.1:54321"
MAILPIT = "http://127.0.0.1:54324"
# The local stack's public key. It is the same on every machine and only works locally.
LOCAL_PUBLISHABLE_KEY = "sb_publishable_ACJWlzQHlZjBrEguHvfOxg_3BJgxAaH"

# Every table with a user_id (or id) that points at auth.users.
USER_TABLES = [
    ("profiles", "id"),
    ("consents", "user_id"),
    ("watchlist_items", "user_id"),
    ("push_tokens", "user_id"),
    ("app_events", "user_id"),
    ("user_alert_state", "user_id"),
    ("deliveries", "user_id"),
]


def _local_stack_running() -> bool:
    try:
        return httpx.get(f"{API}/auth/v1/health", timeout=2).status_code < 500
    except httpx.HTTPError:
        return False


def _code_from_mailpit(client: httpx.Client, email: str) -> str:
    """Wait for the code email to arrive and pull the 6 digits out of it."""
    for _ in range(40):  # up to 10 seconds; the first email after a restart is slow
        found = client.get(f"{MAILPIT}/api/v1/search", params={"query": f"to:{email}"}).json()
        if found["messages"]:
            snippet = found["messages"][0]["Snippet"]
            match = re.search(r"\b(\d{6})\b", snippet)
            assert match, snippet
            return match.group(1)
        time.sleep(0.25)
    raise AssertionError(f"no code email for {email}")


def _counts(conn: psycopg.Connection[Any], user_id: str) -> dict[str, int]:
    counts = {}
    for table, column in USER_TABLES:
        row = conn.execute(
            f"select count(*) from public.{table} where {column} = %s",
            (user_id,),
        ).fetchone()
        counts[table] = int(row[0]) if row else 0
    row = conn.execute("select count(*) from auth.users where id = %s", (user_id,)).fetchone()
    counts["auth.users"] = int(row[0]) if row else 0
    return counts


def test_delete_account_removes_every_row() -> None:
    if not _local_stack_running():
        pytest.skip("local Supabase is not running (start it with make dev)")

    email = f"delete-{uuid.uuid4().hex[:8]}@example.com"
    headers = {"apikey": LOCAL_PUBLISHABLE_KEY, "Content-Type": "application/json"}

    with httpx.Client(timeout=10) as client, psycopg.connect(LOCAL_DATABASE_URL) as conn:
        conn.autocommit = True
        # A stock to watch, in case the local securities table is still empty.
        conn.execute(
            "insert into public.securities (symbol, name, short_name) "
            "values ('AAPL', 'Apple Inc.', 'Apple') on conflict do nothing"
        )

        # Sign up with an emailed code, as the app does.
        r = client.post(
            f"{API}/auth/v1/otp",
            headers=headers,
            json={"email": email, "create_user": True, "data": {"name": "Delete Test"}},
        )
        assert r.status_code == 200, r.text
        code = _code_from_mailpit(client, email)
        r = client.post(
            f"{API}/auth/v1/verify",
            headers=headers,
            json={"email": email, "token": code, "type": "email"},
        )
        assert r.status_code == 200, r.text
        session = r.json()
        user_id = session["user"]["id"]
        as_user = {**headers, "Authorization": f"Bearer {session['access_token']}"}

        # The database made the profile from the sign-up name.
        r = client.get(f"{API}/rest/v1/profiles?select=name", headers=as_user)
        assert r.json() == [{"name": "Delete Test"}]

        # Rows the user creates through the app.
        for table, body in [
            ("watchlist_items", {"user_id": user_id, "symbol": "AAPL"}),
            ("app_events", {"name": "app_open"}),
            (
                "consents",
                {
                    "user_id": user_id,
                    "kind": "email",
                    "granted": True,
                    "text_version": "test",
                    "text_shown": "test",
                    "source": "app",
                },
            ),
        ]:
            r = client.post(f"{API}/rest/v1/{table}", headers=as_user, json=body)
            assert r.status_code == 201, (table, r.text)
        # A row only the worker writes.
        conn.execute(
            "insert into public.deliveries (user_id, channel, status) values (%s, 'email', 'sent')",
            (user_id,),
        )

        before = _counts(conn, user_id)
        assert before["profiles"] == 1
        assert before["watchlist_items"] == 1
        assert before["deliveries"] == 1

        # Someone without a session cannot call it.
        r = client.post(f"{API}/functions/v1/delete-account", headers=headers)
        assert r.status_code == 401

        r = client.post(f"{API}/functions/v1/delete-account", headers=as_user)
        assert r.status_code == 200, r.text
        assert r.json() == {"deleted": True}

        assert all(n == 0 for n in _counts(conn, user_id).values())
