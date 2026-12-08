"""The Ideas model (SPEC 11.3 and 11.4). Expected values are worked out by hand in the
comments; the statistics are also cross-checked against statsmodels."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm

from tidings.ideas import backtest
from tidings.ideas.data import model_universe, month_ends, monthly_risk_free, parse_dtb3
from tidings.ideas.factors import score, winsorize, zscore
from tidings.ideas.portfolio import drift, pick, turnover
from tidings.ideas.stats import (
    alpha_beta,
    annualized_return,
    annualized_volatility,
    hit_rate,
    max_drawdown,
    newey_west_lag,
    sharpe,
)
from tidings.ideas.xbrl import (
    ASSETS,
    NET_INCOME,
    REVENUE,
    SHARES,
    CompanyFacts,
    Fact,
    parse_companyfacts,
)

# --- point in time and trailing 12 months ----------------------------------------------


def quarter(concept: str, start: date, end: date, value: float, filed: date) -> Fact:
    return Fact(concept, start, end, value, filed, "10-Q", "a")


def year(concept: str, start: date, end: date, value: float, filed: date) -> Fact:
    return Fact(concept, start, end, value, filed, "10-K", "b")


def two_years() -> CompanyFacts:
    """Net income: 2022 quarters 8, 9, 10 and the year 40 (so Q4 2022 = 13); 2023 quarters
    10, 12, 14 and the year 50 (so Q4 2023 = 14). The 2023 10-K is filed 2024-02-15."""
    f: list[Fact] = []
    for y, qs, total, filed in (
        (2022, (8, 9, 10), 40, date(2023, 2, 15)),
        (2023, (10, 12, 14), 50, date(2024, 2, 15)),
    ):
        starts = [date(y, 1, 1), date(y, 4, 1), date(y, 7, 1)]
        ends = [date(y, 3, 31), date(y, 6, 30), date(y, 9, 30)]
        for s, e, v in zip(starts, ends, qs, strict=True):
            f.append(quarter("NetIncomeLoss", s, e, v, e + timedelta(days=40)))
        f.append(year("NetIncomeLoss", date(y, 1, 1), date(y, 12, 31), total, filed))
    return CompanyFacts("0000000001", {"NetIncomeLoss": f})


def test_q4_is_the_year_minus_the_first_three_quarters() -> None:
    q = two_years().quarters(NET_INCOME, date(2024, 3, 1))
    assert q[date(2022, 12, 31)] == 13  # 40 - 8 - 9 - 10
    assert q[date(2023, 12, 31)] == 14  # 50 - 10 - 12 - 14


def test_a_fact_filed_one_day_after_t_is_not_used() -> None:
    cf = two_years()
    # On 2024-02-14 the 2023 10-K is not public: the last 4 quarters are Q4 2022 to Q3 2023.
    assert cf.ttm(NET_INCOME, date(2024, 2, 14)) == 13 + 10 + 12 + 14
    # On the filing day it is: Q1 to Q4 2023.
    assert cf.ttm(NET_INCOME, date(2024, 2, 15)) == 10 + 12 + 14 + 14


def test_numbers_older_than_15_months_count_as_missing() -> None:
    cf = two_years()
    assert cf.ttm(NET_INCOME, date(2025, 3, 1)) is not None  # Dec 2023 is 14 months back
    assert cf.ttm(NET_INCOME, date(2025, 5, 1)) is None  # 16 months back


def test_a_gap_in_the_quarters_gives_no_ttm() -> None:
    cf = two_years()
    cf.facts["NetIncomeLoss"] = [f for f in cf.facts["NetIncomeLoss"] if f.end != date(2023, 6, 30)]
    assert cf.ttm(NET_INCOME, date(2023, 12, 1)) is None


def test_revenue_continues_across_the_2018_concept_change() -> None:
    old = [
        quarter("Revenues", date(2017, 7, 1), date(2017, 9, 30), 100, date(2017, 11, 1)),
        quarter("Revenues", date(2017, 10, 1), date(2017, 12, 31), 100, date(2018, 2, 1)),
    ]
    asc606 = "RevenueFromContractWithCustomerExcludingAssessedTax"
    new = [
        quarter(asc606, date(2018, 1, 1), date(2018, 3, 31), 110, date(2018, 5, 1)),
        quarter(asc606, date(2018, 4, 1), date(2018, 6, 30), 120, date(2018, 8, 1)),
    ]
    cf = CompanyFacts(
        "1", {"Revenues": old, "RevenueFromContractWithCustomerExcludingAssessedTax": new}
    )
    assert cf.ttm(REVENUE, date(2018, 9, 1)) == 430


def test_gross_profit_falls_back_to_revenue_minus_cost() -> None:
    q = [
        (date(2023, 1, 1), date(2023, 3, 31)),
        (date(2023, 4, 1), date(2023, 6, 30)),
        (date(2023, 7, 1), date(2023, 9, 30)),
        (date(2023, 10, 1), date(2023, 12, 31)),
    ]
    rev = [quarter("Revenues", s, e, 100, e + timedelta(days=40)) for s, e in q]
    cost = [quarter("CostOfGoodsAndServicesSold", s, e, 60, e + timedelta(days=40)) for s, e in q]
    cf = CompanyFacts("1", {"Revenues": rev, "CostOfGoodsAndServicesSold": cost})
    assert cf.gross_profit_ttm(date(2024, 3, 1)) == 160  # 4 x (100 - 60)


def test_balance_sheet_numbers_use_the_latest_known_date() -> None:
    cf = CompanyFacts("1", {"Assets": [
        Fact("Assets", None, date(2023, 9, 30), 900, date(2023, 11, 1), "10-Q", "a"),
        Fact("Assets", None, date(2023, 12, 31), 1000, date(2024, 2, 15), "10-K", "b"),
    ]})  # fmt: skip
    assert cf.latest_instant(ASSETS, date(2024, 2, 14)) == 900
    assert cf.latest_instant(ASSETS, date(2024, 2, 15)) == 1000


def test_parse_companyfacts_keeps_the_model_concepts() -> None:
    data = {
        "cik": 320193,
        "facts": {
            "dei": {"EntityCommonStockSharesOutstanding": {"units": {"shares": [
                {"end": "2023-10-20", "val": 15550061000, "accn": "x", "fy": 2023, "fp": "FY",
                 "form": "10-K", "filed": "2023-11-03"}]}}},
            "us-gaap": {
                "Assets": {"units": {"USD": [{"end": "2023-09-30", "val": 352583000000,
                    "accn": "x", "form": "10-K", "filed": "2023-11-03"}]}},
                "AccountsPayableCurrent": {"units": {"USD": []}},
            },
        },
    }  # fmt: skip
    cf = parse_companyfacts(data)
    assert cf.cik == "0000320193"
    assert set(cf.facts) == {"EntityCommonStockSharesOutstanding", "Assets"}
    assert cf.latest_instant(SHARES, date(2023, 12, 1)) == 15550061000


# --- winsorizing, z-scores and the composite --------------------------------------------


def test_winsorize_and_zscore_on_five_stocks() -> None:
    x = pd.Series([1.0, 2.0, 3.0, 4.0, 100.0])
    w = winsorize(x)
    # 1st percentile: position 0.01 * 4 = 0.04 between 1 and 2 -> 1.04.
    # 99th: position 3.96 between 4 and 100 -> 4 + 0.96 * 96 = 96.16.
    assert w.tolist() == pytest.approx([1.04, 2, 3, 4, 96.16])
    z = zscore(w)
    # Mean 106.2 / 5 = 21.24. Squared deviations sum to 7021.1392; / 4 = 1755.2848;
    # square root 41.896119. Top stock: (96.16 - 21.24) / 41.896119 = 1.788232.
    assert z.iloc[4] == pytest.approx(1.788232, abs=1e-6)
    assert z.iloc[0] == pytest.approx(-20.2 / 41.896119, abs=1e-6)


def test_composite_needs_all_three_factors() -> None:
    raw = pd.DataFrame(
        {"quality": [0.1, 0.2, 0.3], "value": [0.05, 0.06, None], "momentum": [0.1, 0.0, 0.2]},
        index=["A", "B", "C"],
    )
    s = score(raw)
    # z-scores of 3 values a, b, c in a line are -1, 0, 1 (sd 1 in units of the step).
    assert s.loc["A", "composite"] == pytest.approx((-1 + -0.7071068 + 0) / 3, abs=1e-6)
    assert pd.isna(s.loc["C", "composite"])


# --- portfolio rules --------------------------------------------------------------------


def test_sector_cap_skips_a_third_stock_from_one_sector() -> None:
    scores = pd.Series({"A": 5.0, "B": 4.0, "C": 3.0, "D": 2.0, "E": 1.0})
    sectors = {"A": "Tech", "B": "Tech", "C": "Tech", "D": "Energy", "E": "Health"}
    assert pick(scores, sectors, size=3) == ["A", "B", "D"]
    assert pick(scores, sectors, size=3, cap=None) == ["A", "B", "C"]


def test_turnover_and_drift() -> None:
    assert turnover({}, {"A": 0.5, "B": 0.5}) == 1.0  # from cash
    assert turnover({"A": 0.5, "B": 0.5}, {"A": 0.5, "C": 0.5}) == 1.0  # sold B, bought C
    # A up 20%, B flat: 0.6 / 1.1 and 0.5 / 1.1.
    assert drift({"A": 0.5, "B": 0.5}, {"A": 0.2, "B": 0.0}) == pytest.approx(
        {"A": 0.6 / 1.1, "B": 0.5 / 1.1}
    )


def test_model_universe_drops_financials_and_real_estate() -> None:
    rows = [
        ("AAPL", "1", "Information Technology"),
        ("JPM", "2", "Financials"),
        ("PLD", "3", "Real Estate"),
        ("XOM", "4", "Energy"),
        ("NOCIK", None, "Energy"),
    ]
    assert [m.symbol for m in model_universe(rows)] == ["AAPL", "XOM"]


# --- statistics -------------------------------------------------------------------------


def test_return_statistics_by_hand() -> None:
    r = np.array([0.10, -0.05, 0.02])
    # 1.10 * 0.95 * 1.02 = 1.0659 over 3 months; to the power 12 / 3 = 4 -> 1.290820.
    assert annualized_return(r) == pytest.approx(0.290820, abs=1e-6)
    # Sample sd 0.0750555 times sqrt(12) = 0.26.
    assert annualized_volatility(r) == pytest.approx(0.26, abs=1e-6)
    # Growth 1, 1.10, 1.045, 1.0659: the worst fall is 1.045 / 1.10 - 1 = -5%.
    assert max_drawdown(r) == pytest.approx(-0.05)
    # Excess over 1% a month: mean 0.013333, sd 0.0750555 -> 0.17765 * sqrt(12) = 0.61539.
    assert sharpe(r, np.full(3, 0.01)) == pytest.approx(0.615385, abs=1e-5)
    hits = hit_rate(r, np.array([0.05, 0.0, 0.03]))
    assert (hits.wins, hits.months) == (1, 3)
    assert hits.p_value == pytest.approx(1.0)  # 1 of 3 is as likely as 2 of 3 under 50%


def test_newey_west_lag_rule() -> None:
    assert newey_west_lag(120) == 4  # 4 * 1.2^(2/9) = 4.165
    assert newey_west_lag(96) == 3  # 4 * 0.96^(2/9) = 3.96


def test_alpha_and_newey_west_match_statsmodels() -> None:
    rng = np.random.default_rng(7)
    n = 150
    rm = rng.normal(0.008, 0.04, n)
    rf = np.full(n, 0.002)
    noise = rng.normal(0, 0.02, n)
    noise[1:] += 0.4 * noise[:-1]  # some autocorrelation, which Newey-West is for
    rp = rf + 0.003 + 1.1 * (rm - rf) + noise
    mine = alpha_beta(rp, rm, rf)
    x = sm.add_constant(rm - rf)
    fit = sm.OLS(rp - rf, x).fit(
        cov_type="HAC", cov_kwds={"maxlags": mine.lag, "use_correction": False}
    )
    assert mine.alpha == pytest.approx(fit.params[0], rel=1e-10)
    assert mine.beta == pytest.approx(fit.params[1], rel=1e-10)
    assert mine.alpha_se == pytest.approx(fit.bse[0], rel=1e-10)
    assert mine.beta_se == pytest.approx(fit.bse[1], rel=1e-10)


# --- data helpers -------------------------------------------------------------------------


def test_month_ends_and_risk_free() -> None:
    days = pd.DatetimeIndex(["2024-01-30", "2024-01-31", "2024-02-28", "2024-02-29", "2024-03-28"])
    me = month_ends(pd.DataFrame({"A": [1, 2, 3, 4, 5]}, index=days))
    assert [str(d)[:10] for d in me.index] == ["2024-01-31", "2024-02-29", "2024-03-28"]
    dtb3 = parse_dtb3("observation_date,DTB3\n2024-01-31,5.22\n2024-02-29,.\n2024-02-28,5.25\n")
    rf = monthly_risk_free(dtb3, pd.DatetimeIndex(["2024-01-31", "2024-02-29"]))
    # 5.22% a year / 12 = 0.435% a month; Feb 29 was a holiday line, so Feb 28's 5.25% is used.
    assert rf.tolist() == pytest.approx([0.0522 / 12, 0.0525 / 12])


# --- the whole backtest on made-up data where quality decides returns -----------------


def synthetic(n_stocks: int = 30) -> backtest.Inputs:
    """30 stocks, each with a fixed quality (gross profit / assets) from 0.1 to 0.68. Every
    month, a stock's return is 2% times its quality's z-score plus a little noise, so
    quality alone predicts returns. Value is random and momentum follows the returns, so
    the model should pick the high-quality stocks and beat the average."""
    rng = np.random.default_rng(1)
    symbols = [f"S{i:02d}" for i in range(n_stocks)]
    qualities = np.linspace(0.1, 0.68, n_stocks)
    qz = (qualities - qualities.mean()) / qualities.std(ddof=1)
    months = pd.date_range("2010-01-31", "2015-12-31", freq="ME")
    rets = 0.02 * qz[None, :] + rng.normal(0, 0.005, (len(months), n_stocks))
    adj = pd.DataFrame(100 * np.cumprod(1 + rets, axis=0), index=months, columns=symbols)
    facts: dict[str, CompanyFacts] = {}
    for sym, q in zip(symbols, qualities, strict=True):
        gp, ni, shares, assets = [], [], [], []
        for y in range(2009, 2016):
            for qs, qe in ((1, 3), (4, 6), (7, 9), (10, 12)):
                start = date(y, qs, 1)
                end = (pd.Timestamp(y, qe, 1) + pd.offsets.MonthEnd(0)).date()
                filed = end + timedelta(days=30)
                gp.append(quarter("GrossProfit", start, end, q * 1000 / 4, filed))
                assets.append(Fact("Assets", None, end, 1000, filed, "10-Q", "a"))
                shares.append(
                    Fact("EntityCommonStockSharesOutstanding", None, end, 1.0, filed, "10-Q", "a")
                )
        # Quarterly earnings are 5% a year of the price, give or take 20% at random, so
        # value is noise that predicts nothing.
        for t in adj.index[2::3]:  # March, June, September, December
            end = pd.Timestamp(t).date()
            ni_start = (pd.Timestamp(t) - pd.offsets.MonthBegin(3)).date()
            yield_ = 0.05 * (1 + rng.normal(0, 0.2))
            ni.append(
                quarter(
                    "NetIncomeLoss",
                    ni_start,
                    end,
                    yield_ * float(adj[sym].to_numpy()[adj.index.get_loc(t)]) / 4,
                    end,
                )
            )
        facts[sym] = CompanyFacts(sym, {"GrossProfit": gp, "Assets": assets, "NetIncomeLoss": ni,
                                        "EntityCommonStockSharesOutstanding": shares})  # fmt: skip
    return backtest.Inputs(
        monthly_close=adj,
        monthly_adj=adj,
        benchmark=adj.mean(axis=1),
        risk_free=pd.Series(0.001, index=months),
        sectors={s: f"Sector {i % 10}" for i, s in enumerate(symbols)},
        facts=facts,
        universe=symbols,
    )


def test_the_backtest_finds_a_factor_that_predicts_returns() -> None:
    inputs = synthetic()
    months = backtest.run(inputs)
    assert months[0].month == pd.Timestamp("2012-01-31")
    assert len(months) == 48  # 2012 to 2015
    # Value adds noise, but every pick in every month comes from the higher-quality half.
    picked = [int(s[1:]) for m in months for s in m.holdings]
    assert len(picked) == 480
    assert sum(i >= 15 for i in picked) / 480 > 0.95
    assert np.mean(picked) > 22
    result = backtest.evaluate(backtest.BASE, months)
    # The average stock, equally weighted, earns about 0 (z-scores average to 0).
    universe_avg = inputs.monthly_adj.pct_change().loc["2012":].mean(axis=1).mean()
    assert result.full.annual_return > 0.2
    assert np.mean([m.net for m in months]) > universe_avg + 0.015
    assert result.full.alpha_t > 3
    # The first month starts from cash: turnover 1.0 costs 0.1%. After that only a name or
    # two changes a month.
    assert months[0].cost == pytest.approx(0.001)
    assert np.mean([m.turnover for m in months[1:]]) < 0.3
