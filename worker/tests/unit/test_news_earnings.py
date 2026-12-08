"""News filter (SPEC 9.3) and earnings text (SPEC 9.1). Expected values worked by hand."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from tidings.events.earnings import (
    build_result_event,
    build_upcoming_event,
    result_text,
    surprise,
    trading_days_until,
    verdict,
)
from tidings.events.news_filter import (
    cap_per_day,
    dedupe,
    filter_news,
    jaccard,
    names_company,
    words,
)
from tidings.market.base import EarningsRow, NewsItem
from tidings.market.finnhub import parse_news

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "finnhub"
D = Decimal
T0 = datetime(2026, 12, 8, 15, 0, tzinfo=UTC)


def item(headline: str, minutes: int = 0, symbol: str = "AAPL") -> NewsItem:
    return NewsItem(
        symbol, f"id{minutes}", headline, "Src", "https://x.test", T0 + timedelta(minutes=minutes)
    )


# --- matching ------------------------------------------------------------------------------


def test_short_name_as_whole_words() -> None:
    assert names_company("Apple cuts iPhone forecast", "AAPL", "Apple")
    assert names_company("Apple's foldable iPhone", "AAPL", "Apple")
    assert not names_company("Pineapple prices rise", "AAPL", "Apple")


def test_name_match_is_case_sensitive() -> None:
    assert names_company("Target cuts its outlook", "TGT", "Target")
    assert not names_company("Analyst raises price target on Nvidia", "TGT", "Target")


def test_long_ticker_as_whole_word() -> None:
    assert names_company("AAPL, AMZN make the list", "AAPL", "Apple")
    assert not names_company("AAPLX fund news", "AAPL", "Apple")


def test_short_ticker_needs_dollar_or_brackets() -> None:
    # "ON" is a word in ordinary sentences, so only $ON or (ON) count.
    assert not names_company("Stocks move on rate news", "ON", "onsemi")
    assert names_company("Chipmaker $ON jumps", "ON", "onsemi")
    assert names_company("ON Semiconductor (ON) beats", "ON", "onsemi")


# --- dedupe and cap ------------------------------------------------------------------------


def test_jaccard() -> None:
    # {apple, cuts, forecast} vs {apple, cuts, iphone, forecast}: 3 shared / 4 total = 0.75
    a = words("Apple cuts forecast")
    b = words("Apple cuts iPhone forecast!")
    assert jaccard(a, b) == 0.75


def test_dedupe_keeps_the_earliest_of_near_copies() -> None:
    first = item("Apple cuts its iPhone sales forecast for the holidays", 0)
    copy = item("Apple cuts its iPhone sales forecast for the holiday", 5)  # 8/10 shared
    other = item("Apple names a new CFO", 10)
    assert jaccard(words(first.headline), words(copy.headline)) == 0.8
    assert dedupe([copy, other, first]) == [first, other]


def test_cap_keeps_the_five_most_recent_per_day() -> None:
    items = [item(f"Apple headline number {i}", i) for i in range(7)]
    kept = cap_per_day(items)
    assert [n.headline[-1] for n in kept] == ["2", "3", "4", "5", "6"]


def test_filter_on_real_headlines() -> None:
    # 99 headlines Finnhub tagged to AAPL over Dec 6 to 8. 38 name Apple or AAPL. By New
    # York day they fall 1 (Dec 5 evening), 8 (Dec 6), 19 (Dec 7) and 10 (Dec 8). None are
    # near copies, so the cap of 5 a day leaves 1 + 5 + 5 + 5 = 16.
    news = parse_news("AAPL", json.loads((FIX / "news_AAPL.json").read_text()))
    kept = filter_news(news, "AAPL", "Apple")
    assert len(kept) == 16
    ids = {n.vendor_id for n in kept}
    assert "144420194" not in ids  # "Prediction: This Growth Stock..." is about Alphabet
    assert "144392030" in ids  # the only Dec 5 (New York) headline
    assert kept[-1].vendor_id == "144420190"  # the newest Apple headline


# --- earnings ------------------------------------------------------------------------------


def row(
    actual: str | None,
    estimate: str,
    rev: str | None = None,
    rev_est: str | None = None,
    day: date = date(2026, 12, 3),
    hour: str = "amc",
) -> EarningsRow:
    return EarningsRow(
        "NVDA",
        day,
        hour,
        2027,
        3,
        D(estimate),
        D(actual) if actual else None,
        D(rev_est) if rev_est else None,
        D(rev) if rev else None,
    )


def test_surprise_and_verdict() -> None:
    # (1.52 - 1.41) / 1.41 = 0.0780...
    s = surprise(D("1.52"), D("1.41"))
    assert s is not None and round(s, 4) == D("0.0780")
    assert verdict(s) == "beat"
    assert verdict(D("0.01")) == "matched"  # exactly +1% is not above the line
    assert verdict(D("-0.0101")) == "missed"
    # A negative estimate: (-0.10 - -0.20) / 0.20 = +50%, a beat (a smaller loss).
    assert surprise(D("-0.10"), D("-0.20")) == D("0.5")
    assert surprise(D("1"), D("0")) is None


def test_result_text_matches_the_spec_example() -> None:
    r = row("1.52", "1.41", "94900000000", "94300000000")
    assert result_text(r) == (
        "Beat the EPS estimate by 8% ($1.52 vs $1.41). Revenue $94.9B vs $94.3B expected."
    )


def test_result_text_missed_and_matched() -> None:
    assert result_text(row("1.30", "1.41")) == "Missed the EPS estimate by 8% ($1.30 vs $1.41)."
    assert result_text(row("1.41", "1.40")) == "Matched the EPS estimate ($1.41 vs $1.40)."


def test_result_event() -> None:
    e = build_result_event(row("1.52", "1.41", "94900000000", "94300000000"), "0001045810", T0)
    assert e is not None
    assert e.tier == 1
    assert e.dedupe_key == "earnings_result:NVDA:2027Q3"
    assert ("Surprise", "+7.8%") in e.numbers
    assert build_result_event(row(None, "1.41"), None, T0) is None


def test_trading_days_until() -> None:
    # Tue Dec 8 2026 -> Thu Dec 10: Wed and Thu are trading days = 2.
    assert trading_days_until(date(2026, 12, 8), date(2026, 12, 10)) == 2
    # Fri Dec 18 -> Mon Dec 21: the weekend does not count = 1.
    assert trading_days_until(date(2026, 12, 18), date(2026, 12, 21)) == 1
    # Thu Dec 24 -> Mon Dec 28: Christmas (Fri Dec 25) is a market holiday = 1.
    assert trading_days_until(date(2026, 12, 24), date(2026, 12, 28)) == 1


def test_upcoming_event_two_trading_days_before() -> None:
    r = row(None, "0.82", rev_est="5100000000", day=date(2026, 12, 10), hour="bmo")
    e = build_upcoming_event(r, "HDFC Bank", None, date(2026, 12, 8), T0)
    assert e is not None
    assert e.title == "Earnings in 2 trading days, Thu Dec 10"
    assert e.summary == (
        "HDFC Bank reports on Thursday Dec 10, before the open."
        " Analysts expect $0.82 a share on $5.1B of revenue."
    )
    assert e.tier == 2
    # Three trading days away (Mon Dec 7): too early.
    assert build_upcoming_event(r, "HDFC Bank", None, date(2026, 12, 7), T0) is None
    # On the day itself: too late, the result event takes over.
    assert build_upcoming_event(r, "HDFC Bank", None, date(2026, 12, 10), T0) is None
