"""Create the demo account Apple's and Google's reviewers sign in with (SPEC 17).

Run it once, on purpose, from the worker folder:

    .venv/bin/python scripts/create_review_account.py

It asks for a 6-digit code (typed, not shown, never saved). The reviewer signs in with the
email below and that code; the app checks it as the account's password instead of emailing
a code, for this one email only (app/src/lib/queries.ts). Put the email and the code in the
review notes in App Store Connect and Play Console, nowhere else.

The account gets a few stocks on its watchlist and every email off, so nothing is ever sent
to the made-up address. It uses SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY from .env and
DATABASE_URL for the settings. Running it again sets a new code.
"""

from __future__ import annotations

import getpass
import re
import sys

import httpx

from tidings import db
from tidings.config import get_settings

# Must match REVIEW_EMAIL in app/src/config.ts. example.com never receives email.
REVIEW_EMAIL = "app-review@example.com"
WATCHLIST = ["AAPL", "MSFT", "NVDA", "AMZN", "JPM"]


def main() -> int:
    settings = get_settings()
    url = settings.require("supabase_url").rstrip("/")
    key = settings.require("supabase_service_role_key")
    code = getpass.getpass("Choose a 6-digit code for the review account: ").strip()
    if not re.fullmatch(r"\d{6}", code):
        print("The code must be exactly 6 digits.")
        return 1

    headers = {"apikey": key, "Authorization": f"Bearer {key}"}
    with httpx.Client(timeout=30.0, headers=headers) as http:
        # Find the account if it already exists, else create it.
        found = http.get(f"{url}/auth/v1/admin/users", params={"per_page": 1000})
        found.raise_for_status()
        user = next((u for u in found.json()["users"] if u["email"] == REVIEW_EMAIL), None)
        body = {"password": code, "email_confirm": True, "user_metadata": {"name": "App Review"}}
        if user is None:
            r = http.post(f"{url}/auth/v1/admin/users", json={"email": REVIEW_EMAIL, **body})
        else:
            r = http.put(f"{url}/auth/v1/admin/users/{user['id']}", json=body)
        r.raise_for_status()
        user_id = r.json()["id"]

    with db.connect(settings.require("database_url")) as conn:
        conn.execute(
            """
            update public.profiles set email_on = false, instant_email_on = false,
              digest_on = false, weekly_on = false, sms_on = false
            where id = %s
            """,
            (user_id,),
        )
        for symbol in WATCHLIST:
            conn.execute(
                """
                insert into public.watchlist_items (user_id, symbol) values (%s, %s)
                on conflict do nothing
                """,
                (user_id, symbol),
            )
        conn.commit()
    print(f"Review account ready: {REVIEW_EMAIL}, with the code you chose.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
