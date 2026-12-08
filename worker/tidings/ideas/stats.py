"""Backtest statistics (SPEC 11.4), written out in numpy so every line can be explained.

All inputs are monthly simple returns as decimals (0.012 = 1.2%).
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import numpy as np
from scipy import stats as sps

MONTHS_PER_YEAR = 12


def annualized_return(r: np.ndarray) -> float:
    """Compound growth per year: (product of (1 + r))^(12 / n) - 1."""
    return float(np.prod(1 + r) ** (MONTHS_PER_YEAR / len(r)) - 1)


def annualized_volatility(r: np.ndarray) -> float:
    """Sample standard deviation of monthly returns times the square root of 12."""
    return float(np.std(r, ddof=1) * math.sqrt(MONTHS_PER_YEAR))


def sharpe(r: np.ndarray, rf: np.ndarray) -> float:
    """Mean monthly excess return over its standard deviation, times the square root of 12."""
    excess = r - rf
    return float(np.mean(excess) / np.std(excess, ddof=1) * math.sqrt(MONTHS_PER_YEAR))


def max_drawdown(r: np.ndarray) -> float:
    """The worst fall from a previous peak of the growth of $1, as a negative decimal.
    The starting $1 counts as a peak."""
    value = np.concatenate([[1.0], np.cumprod(1 + r)])
    peak = np.maximum.accumulate(value)
    return float(np.min(value / peak - 1))


@dataclass(frozen=True)
class HitRate:
    wins: int
    months: int
    share: float
    p_value: float  # two-sided binomial test against 50%


def hit_rate(r: np.ndarray, benchmark: np.ndarray) -> HitRate:
    """Share of months the portfolio beat the benchmark, with a binomial test: how likely
    a coin (50%) would give a result at least this far from half."""
    wins = int(np.sum(r > benchmark))
    n = len(r)
    p = float(sps.binomtest(wins, n, 0.5).pvalue)
    return HitRate(wins, n, wins / n, p)


def newey_west_lag(n: int) -> int:
    """L = floor(4 (n / 100)^(2/9)), the usual rule of thumb."""
    rough: float = 4 * (n / 100) ** (2 / 9)  # float ** float is typed Any, so name it
    return math.floor(rough)


@dataclass(frozen=True)
class Regression:
    alpha: float  # monthly
    beta: float
    alpha_se: float  # Newey-West
    beta_se: float
    alpha_t: float
    lag: int
    n: int


def alpha_beta(rp: np.ndarray, rm: np.ndarray, rf: np.ndarray) -> Regression:
    """OLS of the portfolio's excess return on the market's:

        r^p_t - r^f_t = alpha + beta (r^m_t - r^f_t) + e_t

    with Newey-West standard errors (Bartlett kernel, lag L, no small-sample adjustment).
    Monthly returns are a little autocorrelated and their variance changes over time;
    Newey-West keeps the standard error honest about both.
    """
    y = rp - rf
    x = np.column_stack([np.ones_like(rm), rm - rf])  # a column of 1s gives the intercept
    n = len(y)
    xtx_inv = np.linalg.inv(x.T @ x)
    coef = xtx_inv @ x.T @ y  # (X'X)^-1 X'y
    e = y - x @ coef  # residuals
    lag = newey_west_lag(n)
    # S = sum_t e_t^2 x_t x_t' + sum_l w_l sum_t e_t e_(t-l) (x_t x_(t-l)' + x_(t-l) x_t')
    xe = x * e[:, None]  # row t is x_t e_t
    s = xe.T @ xe
    for lag_l in range(1, lag + 1):
        w = 1 - lag_l / (lag + 1)  # Bartlett weight
        cross = xe[lag_l:].T @ xe[:-lag_l]
        s += w * (cross + cross.T)
    cov = xtx_inv @ s @ xtx_inv  # the "sandwich"
    se = np.sqrt(np.diag(cov))
    return Regression(
        alpha=float(coef[0]),
        beta=float(coef[1]),
        alpha_se=float(se[0]),
        beta_se=float(se[1]),
        alpha_t=float(coef[0] / se[0]),
        lag=lag,
        n=n,
    )


@dataclass(frozen=True)
class Summary:
    months: int
    annual_return: float
    annual_volatility: float
    sharpe: float
    max_drawdown: float
    benchmark_annual_return: float
    benchmark_sharpe: float
    beat_benchmark_share: float
    beat_benchmark_months: int
    beat_benchmark_p: float
    annual_turnover: float
    alpha_monthly: float
    alpha_t: float
    beta: float
    newey_west_lag: int

    def as_dict(self) -> dict[str, float | int]:
        return asdict(self)


def summarize(rp: np.ndarray, rm: np.ndarray, rf: np.ndarray, turnover: np.ndarray) -> Summary:
    """Every SPEC 11.4 metric for one stretch of months. `turnover` is each month's
    one-way turnover (half the sum of absolute weight changes)."""
    hits = hit_rate(rp, rm)
    reg = alpha_beta(rp, rm, rf)
    return Summary(
        months=len(rp),
        annual_return=annualized_return(rp),
        annual_volatility=annualized_volatility(rp),
        sharpe=sharpe(rp, rf),
        max_drawdown=max_drawdown(rp),
        benchmark_annual_return=annualized_return(rm),
        benchmark_sharpe=sharpe(rm, rf),
        beat_benchmark_share=hits.share,
        beat_benchmark_months=hits.wins,
        beat_benchmark_p=hits.p_value,
        annual_turnover=float(np.mean(turnover) * MONTHS_PER_YEAR),
        alpha_monthly=reg.alpha,
        alpha_t=reg.alpha_t,
        beta=reg.beta,
        newey_west_lag=reg.lag,
    )
