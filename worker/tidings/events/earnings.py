"""Earnings events (SPEC 9.1): upcoming reports and results, written from templates.

Result text: "Beat the EPS estimate by 8% ($1.52 vs $1.41). Revenue $94.9B vs $94.3B
expected." Surprise = (actual - estimate) / |estimate|. "Beat" above +1%, "missed" below
-1%, "matched" in between.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

from tidings.clock import is_trading_day
from tidings.events.fmt import big_money, money, pct, signed_pct
from tidings.events.model import EventDraft, Source
from tidings.market.base import EarningsRow

BEAT_LINE = Decimal("0.01")
UPCOMING_DAYS = 2  # earnings_upcoming fires 2 trading days before the report

# Where the numbers come from. Finnhub has no page for one report, so the link goes to the
# company's 8-K list, where the results press release (Item 2.02) appears.
CALENDAR_SOURCE = "Finnhub earnings calendar"

HOURS = {"bmo": "before the open", "amc": "after the close", "dmh": "during market hours"}


def sec_8k_list_url(cik: str | None) -> str:
    if not cik:
        return ""
    return f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik}&type=8-K"


def surprise(actual: Decimal, estimate: Decimal) -> Decimal | None:
    """(actual - estimate) / |estimate|, or None when the estimate is zero."""
    if estimate == 0:
        return None
    return (actual - estimate) / abs(estimate)


def verdict(s: Decimal | None) -> str:
    if s is None:
        return "matched"
    if s > BEAT_LINE:
        return "beat"
    if s < -BEAT_LINE:
        return "missed"
    return "matched"


def result_title(row: EarningsRow) -> str:
    assert row.eps_actual is not None and row.eps_estimate is not None
    s = surprise(row.eps_actual, row.eps_estimate)
    v = verdict(s)
    if v == "matched" or s is None:
        return "Matched the EPS estimate"
    return f"{v.capitalize()} the EPS estimate by {pct(s, 0)}"


def result_text(row: EarningsRow) -> str:
    assert row.eps_actual is not None and row.eps_estimate is not None
    eps = f"({money(row.eps_actual)} vs {money(row.eps_estimate)})"
    text = f"{result_title(row)} {eps}."
    if row.revenue_actual is not None and row.revenue_estimate is not None:
        text += (
            f" Revenue {big_money(row.revenue_actual)} vs"
            f" {big_money(row.revenue_estimate)} expected."
        )
    elif row.revenue_actual is not None:
        text += f" Revenue {big_money(row.revenue_actual)}."
    return text


def trading_days_until(today: date, target: date) -> int:
    """Trading days after today, up to and including the target date."""
    count, day = 0, today
    while day < target:
        day += timedelta(days=1)
        if is_trading_day(day):
            count += 1
    return count


def quarter_key(row: EarningsRow) -> str:
    return f"{row.symbol}:{row.year}Q{row.quarter}"


def build_result_event(
    row: EarningsRow, cik: str | None, now: datetime, filing_url: str | None = None
) -> EventDraft | None:
    """The earnings_result event once actual EPS is in, or None before that."""
    if row.eps_actual is None or row.eps_estimate is None:
        return None
    numbers = [("EPS", money(row.eps_actual)), ("EPS estimate", money(row.eps_estimate))]
    s = surprise(row.eps_actual, row.eps_estimate)
    if s is not None:
        numbers.append(("Surprise", signed_pct(s)))
    if row.revenue_actual is not None:
        numbers.append(("Revenue", big_money(row.revenue_actual)))
    if row.revenue_estimate is not None:
        numbers.append(("Revenue estimate", big_money(row.revenue_estimate)))
    sources = [Source(CALENDAR_SOURCE, sec_8k_list_url(cik))]
    if filing_url:
        sources.insert(0, Source("SEC EDGAR (results 8-K)", filing_url))
    return EventDraft(
        symbol=row.symbol,
        kind="earnings_result",
        tier=1,
        occurred_at=now,
        title=result_title(row),
        summary=result_text(row),
        dedupe_key=f"earnings_result:{quarter_key(row)}",
        sources=sources,
        numbers=numbers,
        extra={"year": row.year, "quarter": row.quarter, "report_date": str(row.report_date)},
    )


def _day(d: date) -> str:
    return f"{d:%a} {d:%b} {d.day}"  # Thu Dec 10


def build_upcoming_event(
    row: EarningsRow, name: str, cik: str | None, today: date, now: datetime
) -> EventDraft | None:
    """The earnings_upcoming event when the report is 1 or 2 trading days away.

    One or two, not exactly two: a stock added to a watchlist the day before its report
    still gets the heads-up. The dedupe key keeps it to one event per quarter.
    """
    if row.eps_actual is not None:
        return None
    days = trading_days_until(today, row.report_date)
    if not 1 <= days <= UPCOMING_DAYS:
        return None
    when = "next trading day" if days == 1 else f"in {days} trading days"
    title = f"Earnings {when}, {_day(row.report_date)}"
    summary = f"{name} reports on {row.report_date:%A} {row.report_date:%b} {row.report_date.day}"
    if row.hour in HOURS:
        summary += f", {HOURS[row.hour]}"
    summary += "."
    numbers = [("Date", _day(row.report_date))]
    if row.eps_estimate is not None:
        expect = f" Analysts expect {money(row.eps_estimate)} a share"
        if row.revenue_estimate is not None:
            expect += f" on {big_money(row.revenue_estimate)} of revenue"
        summary += expect + "."
        numbers.append(("EPS estimate", money(row.eps_estimate)))
    if row.revenue_estimate is not None:
        numbers.append(("Revenue estimate", big_money(row.revenue_estimate)))
    return EventDraft(
        symbol=row.symbol,
        kind="earnings_upcoming",
        tier=2,
        occurred_at=now,
        title=title,
        summary=summary,
        dedupe_key=f"earnings_upcoming:{quarter_key(row)}",
        sources=[Source(CALENDAR_SOURCE, sec_8k_list_url(cik))],
        numbers=numbers,
        extra={"year": row.year, "quarter": row.quarter, "report_date": str(row.report_date)},
    )
