"""Monthly publication, the evidence card and the scoreboard (SPEC 11.5, 11.6)."""

from __future__ import annotations

import inspect
import json
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from tidings.ideas import publish as publish_module
from tidings.ideas.evidence import (
    Context,
    RiskInputs,
    context_lines,
    factor_lines,
    percentile,
    reason,
    risks,
)
from tidings.ideas.publish import first_monday, publish
from tidings.ideas.scoreboard import Publication, index_series
from tidings.llm.client import FakeLLM

PUB = date(2026, 12, 7)


def test_percentile_counts_the_share_below() -> None:
    assert percentile(5.0, pd.Series([1.0, 2.0, 3.0, 10.0])) == 75
    assert percentile(0.5, pd.Series([1.0, 2.0, 3.0])) == 0
    assert percentile(9.0, pd.Series([1.0, 2.0, 3.0])) == 100


def table() -> pd.DataFrame:
    # Five stocks. For A: quality 0.42 beats 3 of 4 others (75%), value 0.031 beats 1 of 4
    # (25%), momentum 0.62 beats all 4 (100%).
    return pd.DataFrame(
        {
            "quality": [0.42, 0.10, 0.20, 0.30, 0.50],
            "value": [0.031, 0.02, 0.04, 0.05, 0.06],
            "momentum": [0.62, 0.1, -0.2, 0.3, 0.0],
            "composite": [1.5, -1.0, 0.1, 0.4, 0.9],
        },
        index=["A", "B", "C", "D", "E"],
    )


def test_factor_lines_in_plain_words() -> None:
    lines = factor_lines("A", table(), date(2026, 11, 30))
    assert [ln["percentile"] for ln in lines] == [75, 25, 100]
    assert lines[0]["text"] == (
        "Earns $0.42 of gross profit per $1 of assets, more than 75% of companies in the list."
    )
    assert lines[1]["text"] == (
        "Earns 3.1 cents of profit per $1 of market value, more than 25% of companies in the list."
    )
    # From 12 months before Nov 30, 2026 to 1 month before it.
    assert lines[2]["text"] == (
        "Price rose 62% from Nov 2025 to Oct 2026, a better trend than 100% of companies in "
        "the list."
    )
    falling = factor_lines("C", table(), date(2026, 11, 30))[2]["text"]
    assert falling.startswith("Price fell 20% from Nov 2025 to Oct 2026, a better trend than 0%")


def test_reason_names_the_strongest_factors() -> None:
    lines = factor_lines("A", table(), date(2026, 11, 30))
    assert reason(lines) == "A strong 12-month price trend and high profit on its assets"
    weak = [{"name": n, "percentile": 50} for n in ("Quality", "Value", "Momentum")]
    assert reason(weak) == "Above average on profit, price and price trend combined"


def test_each_risk_rule() -> None:
    none = RiskInputs(50, 100, 110, date(2027, 1, 30), 50, 100)
    assert risks(none, PUB) == []
    all_four = RiskInputs(80, 75, 100, date(2026, 12, 21), 71, 100)
    assert risks(all_four, PUB) == [
        "Price swings more than most stocks",  # top fifth: 80th percentile or more
        "Price 25% or more below its 52-week high",  # 75 is exactly 25% below 100
        "Earnings within 14 days",  # Dec 21 is 14 days after Dec 7
        "Liabilities over 70% of assets",
    ]
    assert risks(RiskInputs(79, 76, 100, date(2026, 12, 22), 70, 100), PUB) == []


def test_context_lines() -> None:
    c = Context((41, 5, 0), 2, date(2027, 1, 28))
    assert context_lines(c, PUB) == [
        "Analyst ratings: 41 buy, 5 hold, 0 sell",
        "2 insider purchases in the last 90 days",
        "Next earnings Jan 28, 2027",
    ]
    assert context_lines(Context(None, 0, date(2026, 12, 10)), PUB) == [
        "No insider purchases in the last 90 days",
        "Next earnings Dec 10",
    ]


def test_first_monday() -> None:
    assert first_monday(2026, 12) == date(2026, 12, 7)
    assert first_monday(2027, 2) == date(2027, 2, 1)  # Feb 1, 2027 is a Monday


# --- SPEC 11.6: ideas never use personal data ---------------------------------------------

USER_WORDS = (
    "watchlist",
    "profile",
    "user",
    "app_events",
    "deliveries",
    "recipient",
    "email",
    "phone",
    "holding",
    "checkup",
)


def test_publish_takes_no_personal_data() -> None:
    params = inspect.signature(publish).parameters
    assert list(params) == [
        "month", "published_on", "as_of", "table", "names", "sectors",
        "entry_prices", "risk_inputs", "contexts", "llm",
    ]  # fmt: skip
    for name in params:
        assert not any(w in name for w in USER_WORDS), name


def test_the_ideas_modules_never_read_user_tables() -> None:
    folder = Path(publish_module.__file__).parent
    for path in folder.glob("*.py"):
        code = path.read_text().lower()
        for table_name in (
            "watchlist_items",
            "public.profiles",
            "app_events",
            "deliveries",
            "push_tokens",
            # SPEC 19.5: the check-up's data never reaches Ideas.
            "public.holdings",
            "checkup_results",
        ):
            assert table_name not in code, f"{path.name} mentions {table_name}"


# --- publication ------------------------------------------------------------------------


def big_table(n: int = 14) -> tuple[pd.DataFrame, dict[str, str]]:
    symbols = [f"S{i:02d}" for i in range(n)]
    t = pd.DataFrame(
        {
            "quality": [0.1 + i / 50 for i in range(n)],
            "value": [0.02 + i / 1000 for i in range(n)],
            "momentum": [i / 20 for i in range(n)],
            "composite": [i / 10 for i in range(n)],
        },
        index=symbols,
    )
    # S13 and S12 and S11 share a sector: only two of them can be picked.
    sectors = {s: f"Sector {i % 6}" for i, s in enumerate(symbols)}
    sectors["S11"] = sectors["S12"] = sectors["S13"] = "Energy"
    return t, sectors


def run_publish(llm: FakeLLM | None) -> list[publish_module.PickRow]:
    t, sectors = big_table()
    return publish(
        month=date(2026, 12, 1),
        published_on=PUB,
        as_of=date(2026, 11, 30),
        table=t,
        names={s: f"Company {s}" for s in t.index},
        sectors=sectors,
        entry_prices={s: 100.0 for s in t.index},
        risk_inputs={},
        contexts={},
        llm=llm,
    )


def test_publish_picks_ten_with_the_sector_cap() -> None:
    rows = run_publish(None)
    assert [r.rank for r in rows] == list(range(1, 11))
    assert [r.symbol for r in rows][:3] == ["S13", "S12", "S10"]  # S11 is a third Energy
    assert "S11" not in [r.symbol for r in rows]
    card = rows[0].evidence
    assert set(card) >= {"rank", "symbol", "name", "sector", "composite", "reason", "factors",
                         "context", "risks", "summary"}  # fmt: skip
    assert json.dumps(card)  # stored as jsonb
    # No LLM: the template, which names the strongest factor.
    assert rows[0].explanation.startswith("Company S13 ranks 1 of 10 this month")


def test_a_grounded_summary_is_used() -> None:
    def answer(prompt: str) -> str:
        return json.dumps({"text": "It ranks 1 of 10 this month. Its price rose 65% over the year.",
                           "source_ids": [1, 4]})  # fmt: skip

    rows = run_publish(FakeLLM(responder=answer))
    assert rows[0].explanation == "It ranks 1 of 10 this month. Its price rose 65% over the year."
    assert rows[0].evidence["llm_meta"]["prompt_version"] == "IDEA_SUMMARY_V1"


def test_advice_words_or_invented_numbers_fall_back_to_the_template() -> None:
    advice = json.dumps({"text": "Rank 1 of 10, a stock to buy now.", "source_ids": [1]})
    rows = run_publish(FakeLLM(responder=lambda p: advice))
    assert rows[0].explanation.startswith("Company S13 ranks 1 of 10")
    invented = json.dumps({"text": "It ranks 1 of 10 and could rise 40%.", "source_ids": [1]})
    rows = run_publish(FakeLLM(responder=lambda p: invented))
    assert rows[0].explanation.startswith("Company S13 ranks 1 of 10")


# --- scoreboard ---------------------------------------------------------------------------


def test_scoreboard_index_by_hand() -> None:
    days = pd.to_datetime(["2026-12-07", "2026-12-08", "2027-01-04", "2027-01-05"])
    closes = pd.DataFrame(
        {
            "A": [100.0, 110.0, 120.0, 120.0],
            "B": [50.0, 50.0, 40.0, 40.0],
            "C": [10.0, 10.0, 10.0, 11.0],
            "SPY": [500.0, 505.0, 510.0, 520.0],
        },
        index=days,
    )
    pubs = [Publication(date(2026, 12, 7), ("A", "B")), Publication(date(2027, 1, 4), ("A", "C"))]
    idx = index_series(pubs, closes)
    # Dec 7: 100. Dec 8: A +10%, B flat -> 105.
    # Jan 4: A +20%, B -20% -> 100; new picks A and C start at Jan 4's close.
    # Jan 5: A flat, C +10% -> 100 * (1 + 1.1) / 2 = 105.
    assert idx["portfolio"].round(6).tolist() == [100.0, 105.0, 100.0, 105.0]
    assert idx["spy"].round(6).tolist() == [100.0, 101.0, 102.0, 104.0]


def test_scoreboard_starts_empty() -> None:
    assert index_series([], pd.DataFrame()).empty


@pytest.mark.parametrize("day", ["2026-12-08"])
def test_a_missing_close_carries_the_last_one(day: str) -> None:
    days = pd.to_datetime(["2026-12-07", day])
    closes = pd.DataFrame({"A": [100.0, None], "SPY": [500.0, 500.0]}, index=days)
    idx = index_series([Publication(date(2026, 12, 7), ("A",))], closes)
    assert idx["portfolio"].tolist() == [100.0, 100.0]
