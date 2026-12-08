"""Download real Finnhub answers once and save them as test fixtures.

Run it on purpose, from the worker folder:   .venv/bin/python scripts/fetch_fixtures.py
SEC filings (no key needed):                  .venv/bin/python scripts/fetch_fixtures.py --sec

Tests never call Finnhub. They read the files this script writes to
tests/fixtures/finnhub/. Rerun it only to refresh the fixtures; the tests' expected values
are hand-checked against the saved files, so they must be updated after a refresh.

What is saved:
- quote: AAPL (a stock), INFY (an ADR), SPY (an ETF)
- company-news: AAPL for three days. Only the fields the worker uses are kept; Finnhub's
  article "summary" and "image" fields are dropped because the app never stores article
  text (SPEC 8.4).
- calendar/earnings: a 10-day window, trimmed to rows that have estimates, plus AAPL's
  next report.
- stock/recommendation: AAPL's monthly analyst counts.

SEC (with --sec, into tests/fixtures/sec/): two companies' filing lists, 8-Ks from five
companies, two Infosys 6-Ks with their EX-99 attachments, and six Form 4 XML files. The
exact filings are listed below with the case each one covers.

The key is sent in a header and never printed or saved.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

import httpx

from tidings.config import get_settings

OUT = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "finnhub"
NEWS_FIELDS = ("category", "datetime", "headline", "id", "related", "source", "url")


def save(name: str, data: Any) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"saved {path.relative_to(OUT.parents[2])}")


def main() -> None:
    key = get_settings().require("finnhub_api_key")
    with httpx.Client(
        base_url="https://finnhub.io/api/v1",
        headers={"X-Finnhub-Token": key},
        timeout=30.0,
    ) as c:

        def get(path: str, **params: str) -> Any:
            r = c.get(path, params=params)
            r.raise_for_status()
            return r.json()

        for symbol in ("AAPL", "INFY", "SPY"):
            save(f"quote_{symbol}.json", get("/quote", symbol=symbol))

        news = get("/company-news", symbol="AAPL", **{"from": "2026-12-06", "to": "2026-12-08"})
        save("news_AAPL.json", [{k: item.get(k) for k in NEWS_FIELDS} for item in news])

        cal = get("/calendar/earnings", **{"from": "2026-12-01", "to": "2026-12-10"})
        rows = [r for r in cal["earningsCalendar"] if r.get("epsEstimate") is not None]
        # Keep every row that already reported (has an actual), and a few that have not.
        reported = [r for r in rows if r.get("epsActual") is not None][:25]
        upcoming = [r for r in rows if r.get("epsActual") is None][:15]
        save("earnings_calendar.json", {"earningsCalendar": reported + upcoming})

        aapl = get(
            "/calendar/earnings", symbol="AAPL", **{"from": "2026-12-01", "to": "2027-03-31"}
        )
        save("earnings_AAPL.json", aapl)

        save("recommendation_AAPL.json", get("/stock/recommendation", symbol="AAPL"))


# --- SEC ------------------------------------------------------------------------------------

SEC_OUT = OUT.parent / "sec"
ARCHIVES = "https://www.sec.gov/Archives/edgar/data"

# (symbol, CIK, accession, primary document). Picked on 2026-12-08 to cover the parser's
# cases: officer changes (5.02) at three companies, other events (8.01), an agreement (1.01),
# results (2.02), and two Infosys 6-Ks whose text is in EX-99 attachments.
EIGHT_KS = [
    ("MSFT", "789019", "0001193125-26-448357", "d177209d8k.htm"),
    ("NVDA", "1045810", "0001045810-26-000090", "nvda-20261122.htm"),
    ("JPM", "19617", "0000019617-26-000424", "jpm-20261207.htm"),
    ("AMZN", "1018724", "0001104659-26-134848", "tm2631152d1_8k.htm"),
    ("TSLA", "1318605", "0001628280-26-077532", "tsla-20261207.htm"),
    ("NVDA", "1045810", "0001045810-26-000069", "nvda-20260817.htm"),
    ("AAPL", "320193", "0000320193-26-000024", "aapl-20261102.htm"),
]
SIX_KS = [
    ("INFY", "1067491", "0001067491-26-000042", "index.htm"),
    ("INFY", "1067491", "0001193125-25-316182", "d561946d6k.htm"),
]
# Form 4 XML (the raw file, not SEC's formatted page under xslF345X06/).
FORM4S = [
    ("INTC", "50863", "0000050863-26-000195", "form4.xml"),  # open-market purchase (P)
    ("AAPL", "320193", "0001140361-26-046868", "form4.xml"),  # sale (S) under 10b5-1
    ("MSFT", "789019", "0000789019-26-000234", "form4.xml"),  # sale (S), no plan
    ("KO", "21344", "0000021344-26-000179", "form4.xml"),  # option exercise (M) then sale
    ("PFE", "78003", "0001225208-26-009250", "doc4.xml"),  # derivative rows only
    ("NVDA", "1045810", "0001696841-26-000016", "wk-form4_1795470863.xml"),  # 12 sales
]
SUBMISSIONS = [("AAPL", "0000320193"), ("INFY", "0001067491")]
KEEP_RECENT = 40  # filings kept from each company's list, newest first


def main_sec() -> None:
    from tidings.config import APP_NAME
    from tidings.sec.edgar import make_client

    email = get_settings().require("sec_contact_email")

    def write(rel: str, text: str) -> None:
        path = SEC_OUT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print(f"saved {path.relative_to(OUT.parents[2])}")

    with make_client(email) as c:
        assert c.headers["User-Agent"].startswith(APP_NAME)

        def get(url: str) -> str:
            time.sleep(0.25)  # stay well under SEC's 10 requests a second
            r = c.get(url)
            r.raise_for_status()
            return r.text

        for symbol, cik10 in SUBMISSIONS:
            data = json.loads(get(f"https://data.sec.gov/submissions/CIK{cik10}.json"))
            recent = data["filings"]["recent"]
            data["filings"] = {"recent": {k: v[:KEEP_RECENT] for k, v in recent.items()}}
            write(f"submissions_{symbol}.json", json.dumps(data, indent=1) + "\n")

        for folder, rows in (("8k", EIGHT_KS), ("6k", SIX_KS)):
            for symbol, cik, acc, doc in rows:
                base = f"{ARCHIVES}/{cik}/{acc.replace('-', '')}"
                write(f"{folder}/{acc}-index.html", get(f"{base}/{acc}-index.html"))
                write(f"{folder}/{acc}/{doc}", get(f"{base}/{doc}"))
                if folder == "6k" or symbol in ("AMZN", "AAPL"):
                    # These keep their text in the first EX-99 attachment; save it too.
                    from tidings.sec.filing_text import parse_index

                    docs = parse_index(get(f"{base}/{acc}-index.html"))
                    ex = next((d for d in docs if d.type.startswith("EX-99")), None)
                    if ex:
                        write(f"{folder}/{acc}/{ex.document}", get(f"{base}/{ex.document}"))

        for symbol, cik, acc, doc in FORM4S:
            base = f"{ARCHIVES}/{cik}/{acc.replace('-', '')}"
            write(f"form4/{symbol}_{acc}.xml", get(f"{base}/{doc}"))


if __name__ == "__main__":
    if "--sec" in sys.argv:
        main_sec()
    else:
        main()
