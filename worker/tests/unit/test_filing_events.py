"""8-K tiers, filing events, insider events and analyst events (SPEC 9.1).

Totals are worked by hand from the Form 4 rows (shown in each test).
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from pathlib import Path

from tidings.events.analyst import build_analyst_event
from tidings.events.filings import build_filing_event, filed_label
from tidings.events.insiders import build_insider_events
from tidings.events.tiers import filing_tier, item_tier, top_roles_named
from tidings.market.base import Recommendation
from tidings.market.finnhub import parse_recommendations
from tidings.sec.filing_text import eight_k_paragraphs
from tidings.sec.form4 import parse_form4
from tidings.sec.submissions import FilingRef

FIX = Path(__file__).resolve().parents[1] / "fixtures"
SEC = FIX / "sec"
AT = datetime(2026, 12, 7, 22, 15, tzinfo=UTC)  # 5:15 PM in New York


# --- tiers ---------------------------------------------------------------------------------


def test_item_tiers_from_the_table() -> None:
    assert [item_tier(i) for i in ("1.03", "2.01", "2.05", "3.01", "4.02")] == [1] * 5
    assert [item_tier(i) for i in ("1.01", "1.02", "2.06", "4.01", "8.01")] == [2] * 5
    assert [item_tier(i) for i in ("2.02", "2.03", "5.03", "5.07", "7.01")] == [3] * 5
    assert item_tier("9.01") is None
    assert item_tier("1.05") == 2  # not in the table: digest, not lost


def test_filing_tier_is_the_most_urgent_item() -> None:
    assert filing_tier(["2.02", "9.01"]) == 3
    assert filing_tier(["1.01", "2.03", "7.01"]) == 2
    assert filing_tier(["8.01", "2.05"]) == 1
    assert filing_tier(["9.01"]) == 3


def test_officer_change_tier_depends_on_who() -> None:
    assert item_tier("5.02", "The Chief Financial Officer will retire.") == 1
    assert item_tier("5.02", "A director will not stand for re-election.") == 2
    # "Vice President" is not the President.
    assert top_roles_named("named Executive Vice President of Sales") == []
    assert top_roles_named("named President and CEO") == ["CEO", "President"]


def ref(acc: str, form: str, items: tuple[str, ...], desc: str = "") -> FilingRef:
    return FilingRef(acc, "0001045810", form, AT, items, "doc.htm", desc)


def paras(acc: str, doc: str) -> list[str]:
    return eight_k_paragraphs((SEC / "8k" / acc / doc).read_text())


def test_nvda_ceo_change_is_tier_1() -> None:
    p = paras("0001045810-26-000090", "nvda-20261122.htm")
    e = build_filing_event(
        ref("0001045810-26-000090", "8-K", ("5.02", "9.01")), "NVDA", p, None, None
    )
    assert e.tier == 1
    assert e.title == "Change involving the CEO, CFO and President"
    assert e.summary == "Filed an 8-K covering Item 5.02 (officer or director change)."  # fallback
    assert e.dedupe_key == "filing_8k:0001045810-26-000090"
    assert ("Filed", "Dec 7, 5:15 PM") in e.numbers


def test_msft_director_leaving_is_tier_2() -> None:
    p = paras("0001193125-26-448357", "d177209d8k.htm")
    e = build_filing_event(ref("x", "8-K", ("5.02",)), "MSFT", p, "Summary.", {"model": "m"})
    assert e.tier == 2
    assert e.title == "Officer or director change"
    assert e.summary == "Summary."
    assert e.llm_meta == {"model": "m"}


def test_results_8k_is_tier_3() -> None:
    e = build_filing_event(ref("x", "8-K", ("2.02", "9.01")), "AAPL", [], None, None)
    assert (e.tier, e.title) == (3, "Results of operations")


def test_agreement_8k() -> None:
    e = build_filing_event(ref("x", "8-K", ("1.01", "2.03", "7.01")), "NVDA", [], None, None)
    assert (e.tier, e.title) == (2, "Signed a material agreement")


def test_6k_event() -> None:
    desc = "DISCLOSURE OF RESULTS OF OPERATIONS AND FINANCIAL CONDITION"
    e = build_filing_event(ref("acc", "6-K", (), desc), "INFY", [], None, None)
    assert e.kind == "filing_6k"
    assert e.tier == 2
    assert e.title == "Disclosure of results of operations and financial condition"
    generic = build_filing_event(ref("acc", "6-K", (), "6-K"), "INFY", [], None, None)
    assert generic.title == "Report to investors"


def test_filed_label_in_new_york_time() -> None:
    assert filed_label(datetime(2026, 12, 8, 13, 2, tzinfo=UTC)) == "Dec 8, 8:02 AM"


# --- insiders ------------------------------------------------------------------------------


def events_for(name: str, company: str) -> list:  # type: ignore[type-arg]
    f = parse_form4((SEC / "form4" / name).read_bytes())
    return build_insider_events(f, company, "acc-1", AT, "https://sec.test/x")


def test_ceo_purchase_is_tier_1() -> None:
    # 150,000 shares x $64.7312 = $9,709,680. The CEO buying is tier 1 at any size.
    [e] = events_for("INTC_0000050863-26-000195.xml", "Intel")
    assert e.kind == "insider_buy"
    assert e.tier == 1
    assert e.title == "The CEO bought $9.7M of shares"
    assert (
        e.summary == "Intel's CEO bought 150,000 shares at an average of $64.73 on the open market."
    )
    assert ("Total", "$9,709,680.00") in e.numbers


def test_small_sale_makes_no_event() -> None:
    # 2,398 x $350.93 = $841,530.14, under the $1,000,000 line for sales.
    assert events_for("AAPL_0001140361-26-046868.xml", "Apple") == []


def test_sale_without_plan() -> None:
    # 5,000 x $531.00 = $2,655,000. An executive (Chief Marketing Officer), no 10b5-1 plan.
    [e] = events_for("MSFT_0000789019-26-000234.xml", "Microsoft")
    assert (e.kind, e.tier) == ("insider_sell", 3)
    assert e.title == "An executive sold $2.7M of shares"
    assert e.summary == (
        "A Microsoft executive sold 5,000 shares at an average of $531.00 on the open market."
    )
    assert ("Planned sale (10b5-1)", "No") in e.numbers


def test_exercise_and_sale_counts_only_the_sale() -> None:
    # Sales: 38,387 x $97.1277 = $3,728,441.02 and 55,500 x $97.3928 = $5,405,300.40.
    # Total $9,133,741.42 for 93,887 shares, an average of $97.28. The M rows (option
    # exercises) are not trades on the market and do not count.
    [e] = events_for("KO_0000021344-26-000179.xml", "Coca-Cola")
    assert e.title == "The CEO sold $9.1M of shares under a 10b5-1 plan"
    assert e.summary == (
        "Coca-Cola's CEO sold 93,887 shares at an average of $97.28 under a 10b5-1 plan,"
        " which sets the sale dates in advance."
    )
    assert ("Total", "$9,133,741.42") in e.numbers


def test_many_sale_rows_are_added_up() -> None:
    # 12 sale rows on Nov 19 add up to 30,000 shares and $4,542,781.49.
    [e] = events_for("NVDA_0001696841-26-000016.xml", "Nvidia")
    assert ("Shares", "30,000") in e.numbers
    assert ("Total", "$4,542,781.49") in e.numbers


def test_derivative_only_filing_makes_no_event() -> None:
    assert events_for("PFE_0001225208-26-009250.xml", "Pfizer") == []


# --- analysts ------------------------------------------------------------------------------


def test_analyst_event_from_real_counts() -> None:
    # Dec: strong buy 12 + buy 21 = 33 buy, 13 hold, sell 3 + strong sell 2 = 5 sell.
    # Nov: 11 + 19 = 30 buy, 15 hold, 3 + 1 = 4 sell.
    recs = parse_recommendations(
        json.loads((FIX / "finnhub" / "recommendation_AAPL.json").read_text())
    )
    e = build_analyst_event(recs, AT)
    assert e is not None
    assert e.title == "Analysts rate it 33 buy, 13 hold, 5 sell"
    assert e.summary == (
        "Analysts rate it 33 buy, 13 hold, 5 sell, against 30 buy, 15 hold, 4 sell last month."
    )
    assert e.dedupe_key == "analyst_trend:AAPL:2026-12-01"
    assert e.tier == 3


def test_analyst_event_needs_two_months() -> None:
    one = [Recommendation("AAPL", date(2026, 12, 1), 1, 1, 1, 1, 1)]
    assert build_analyst_event(one, AT) is None
