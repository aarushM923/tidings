"""The portfolio check-up's math and words (SPEC 19.2, 19.6). Every number below was worked
out by hand first; the working is in the comments."""

from __future__ import annotations

import re
from decimal import Decimal

from tidings.checkup.math import (
    FundData,
    FundPosition,
    Inputs,
    compute,
    overlap,
    sp500_sectors,
    split_round,
)

D = Decimal  # short name: the tests write many exact numbers
IT, CD = "Information Technology", "Consumer Discretionary"


def pos(symbol: str, pct: str) -> FundPosition:
    return FundPosition(symbol, symbol, D(pct))


def unmatched(cusip: str, pct: str) -> FundPosition:
    return FundPosition(f"cusip:{cusip}", None, D(pct))


# Holdings, total $10,000:
#   NVDA 10 x $150 = $1,500  -> 15%
#   AAPL  5 x $200 = $1,000  -> 10%
#   QQQ   9 x $500 = $4,500  -> 45%
#   ARKK 50 x  $60 = $3,000  -> 30%
QQQ = FundData(
    [pos("NVDA", "0.20"), pos("AAPL", "0.20"), pos("MSFT", "0.20"), pos("AMZN", "0.30"),
     unmatched("Q1", "0.05")],
    other_pct=D("0.05"), as_of="2026-09-30",
)  # fmt: skip
ARKK = FundData(
    [pos("NVDA", "0.10"), pos("TSLA", "0.50"), pos("AMZN", "0.20"), unmatched("A1", "0.10")],
    other_pct=D("0.10"), as_of="2026-08-31",
)  # fmt: skip
EXAMPLE = Inputs(
    shares={"NVDA": D(10), "AAPL": D(5), "QQQ": D(9), "ARKK": D(50)},
    closes={"NVDA": D(150), "AAPL": D(200), "QQQ": D(500), "ARKK": D(60)},
    is_fund={"QQQ": True, "ARKK": True},
    names={"NVDA": "NVIDIA", "AAPL": "Apple"},
    sectors={"NVDA": IT, "AAPL": IT, "MSFT": IT, "AMZN": CD, "TSLA": CD},
    funds={"QQQ": QQQ, "ARKK": ARKK},
    fees={"QQQ": D("0.0020"), "ARKK": D("0.0075")},
    sp500_sectors={IT: D("0.33"), CD: D("0.10")},
)


def test_hand_checked_example() -> None:
    r = compute(EXAMPLE)
    assert r.total_value == D(10000)
    # NVDA: 0.15 direct + 0.45 x 0.20 (QQQ) + 0.30 x 0.10 (ARKK) = 0.15 + 0.09 + 0.03 = 0.27
    # AAPL: 0.10 + 0.45 x 0.20 = 0.19
    # MSFT: 0.45 x 0.20 = 0.09
    # AMZN: 0.45 x 0.30 + 0.30 x 0.20 = 0.135 + 0.06 = 0.195
    # TSLA: 0.30 x 0.50 = 0.15
    assert r.exposures == {
        "NVDA": D("0.27"), "AAPL": D("0.19"), "MSFT": D("0.09"), "AMZN": D("0.195"),
        "TSLA": D("0.15"),
    }  # fmt: skip
    # Other: QQQ 0.45 x (0.05 cash + 0.05 unmatched) + ARKK 0.30 x (0.10 + 0.10) = 0.105.
    # Everything adds back to 100%: 0.27 + 0.19 + 0.09 + 0.195 + 0.15 + 0.105 = 1.
    assert r.other_pct == D("0.105")
    assert sum(r.exposures.values()) + r.other_pct == 1
    # Sectors: IT 0.27 + 0.19 + 0.09 = 0.55; consumer discretionary 0.195 + 0.15 = 0.345.
    assert r.sector_shares == {IT: D("0.55"), CD: D("0.345")}
    # Overlap: NVDA min(0.20, 0.10) + AMZN min(0.30, 0.20) = 0.30. Unmatched ones differ.
    assert r.overlaps == {("ARKK", "QQQ"): D("0.30")}
    # Yearly costs: QQQ $4,500 x 0.20% = $9; ARKK $3,000 x 0.75% = $22.50.
    assert [(f.symbol, f.yearly_cost) for f in r.funds] == [("ARKK", D("22.5")), ("QQQ", D("9"))]
    assert r.fund_holdings_as_of == "2026-08-31"  # the older of the two


def test_findings_and_their_order() -> None:
    r = compute(EXAMPLE)
    # How far past the threshold: fee (0.75 - 0.50) / 0.50 = 0.5; sector (55 - 40) / 40 =
    # 0.375; NVDA (27 - 20) / 20 = 0.35. AAPL (19%), AMZN (19.5%), overlap (30%) do not flag.
    assert [f.sentence for f in r.findings] == [
        "ARKK charges 0.75% a year, about $23 on your $3,000.",
        "Information Technology is 55% of your money. The S&P 500 is 33% information technology.",
        "NVIDIA is 27% of your money: 15% from shares you own and 12% through ARKK and QQQ.",
    ]


def two_stocks(a_close: str, b_close: str, sectors: dict[str, str] | None = None) -> Inputs:
    return Inputs(
        shares={"A": D(1), "B": D(1)},
        closes={"A": D(a_close), "B": D(b_close)},
        is_fund={},
        names={},
        sectors=sectors or {},
        funds={},
        fees={},
        sp500_sectors={},
    )


def kinds(r_inputs: Inputs) -> list[tuple[str, str]]:
    return [(f.kind, f.sentence.split(" ")[0]) for f in compute(r_inputs).findings]


def test_company_edge_exactly_20_percent_flags() -> None:
    assert ("company", "A") in kinds(two_stocks("20", "80"))  # 20/100 = exactly 0.20
    assert ("company", "A") not in kinds(two_stocks("19.99", "80.01"))  # 0.1999


def test_sector_edge_exactly_40_percent_flags() -> None:
    sectors = {"A": "Energy", "B": "Utilities"}
    assert ("sector", "Energy") in kinds(two_stocks("40", "60", sectors))
    assert ("sector", "Energy") not in kinds(two_stocks("39.99", "60.01", sectors))


def fund_pair(g_x: str) -> Inputs:
    f = FundData([pos("X", "0.5"), pos("Y", "0.5")], D(0))
    g = FundData([pos("X", g_x), pos("Z", str(1 - D(g_x)))], D(0))
    return Inputs(
        shares={"F": D(1), "G": D(1)},
        closes={"F": D(100), "G": D(100)},
        is_fund={"F": True, "G": True},
        names={},
        sectors={},
        funds={"F": f, "G": g},
        fees={},
        sp500_sectors={},
    )


def test_overlap_edge_exactly_50_percent_flags() -> None:
    assert [f.sentence for f in compute(fund_pair("0.5")).findings if f.kind == "overlap"] == [
        "F and G hold 50% the same companies at the same weights."
    ]
    assert not [f for f in compute(fund_pair("0.4999")).findings if f.kind == "overlap"]


def test_fee_edge_exactly_half_a_percent_flags() -> None:
    def with_fee(ratio: str) -> list[str]:
        x = fund_pair("0.1")
        x = Inputs(**{**x.__dict__, "fees": {"F": D(ratio)}})
        return [f.sentence for f in compute(x).findings if f.kind == "fee"]

    assert with_fee("0.0050") == ["F charges 0.50% a year, about $1 on your $100."]
    assert with_fee("0.0049") == []


def test_overlap_with_itself_and_with_a_stranger() -> None:
    f = FundData([pos("X", "0.6"), pos("Y", "0.4")], D(0))
    g = FundData([pos("Z", "1")], D(0))
    assert overlap(f, f) == 1
    assert overlap(f, g) == 0


def test_a_fund_without_holdings_counts_as_other() -> None:
    x = Inputs(**{**EXAMPLE.__dict__, "funds": {"QQQ": QQQ}})  # ARKK's filing not found
    r = compute(x)
    # QQQ 0.045 as before, plus all of ARKK's 0.30.
    assert r.other_pct == D("0.345")


def test_fewer_than_two_holdings_is_not_enough() -> None:
    x = Inputs(**{**EXAMPLE.__dict__, "shares": {"NVDA": D(10)}})
    assert compute(x).enough is False


def test_rounded_parts_add_up() -> None:
    # 15.5% + 8.5% = 24%: plain rounding gives 16 + 9 = 25. Largest remainder gives 24.
    assert split_round(D("0.24"), [D("0.155"), D("0.085")]) == [16, 8]
    assert sum(split_round(D("0.27"), [D("0.15"), D("0.12")])) == 27


def test_sp500_sector_weights_from_spy() -> None:
    spy = FundData([pos("NVDA", "0.07"), pos("AAPL", "0.06"), pos("XOM", "0.02"),
                    pos("ZZZZ", "0.01")], D("0.84"))  # fmt: skip
    # Known sectors: IT 0.13, Energy 0.02 -> 0.13 / 0.15 and 0.02 / 0.15. ZZZZ has none.
    shares = sp500_sectors(spy, {"NVDA": IT, "AAPL": IT, "XOM": "Energy"})
    assert shares == {IT: D("0.13") / D("0.15"), "Energy": D("0.02") / D("0.15")}


BANNED = re.compile(
    r"\b(buy|sell|switch|you should|too much|risky|diversify|smart|insights)\b|!|—", re.I
)


def test_sentences_follow_the_copy_rules() -> None:
    """SPEC 19.5 and 12.4: every sentence the check-up can write passes the copy scan."""
    sentences = [f.sentence for f in compute(EXAMPLE).findings]
    sentences += [f.sentence for f in compute(two_stocks("20", "80")).findings]
    sentences += [f.sentence for f in compute(fund_pair("0.5")).findings]
    only_funds = Inputs(**{**EXAMPLE.__dict__, "shares": {"QQQ": D(30), "ARKK": D(50)}})
    sentences += [f.sentence for f in compute(only_funds).findings]
    assert len(sentences) >= 6
    for s in sentences:
        assert not BANNED.search(s), s
