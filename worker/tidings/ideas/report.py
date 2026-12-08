"""reports/backtest.md and its chart (SPEC 11.4).

The first line states the honest result whatever it is: if the holdout alpha is negative or
the holdout return trails SPY, it says so first.
"""

from __future__ import annotations

from tidings.events.fmt import MINUS
from tidings.ideas.backtest import HOLDOUT_START, Result, growth
from tidings.ideas.stats import Summary

CHART_NAME = "backtest.svg"


def pct(x: float, digits: int = 1) -> str:
    """0.1234 -> "+12.3%"; the minus sign is a real minus."""
    s = f"{x * 100:+.{digits}f}%"
    return s.replace("-", MINUS)


def headline(base: Result) -> str:
    h = base.holdout
    if h is None:
        return "The holdout period (2020 onward) has too few months to judge yet."
    trails = h.annual_return < h.benchmark_annual_return
    negative = h.alpha_monthly < 0
    if trails or negative:
        parts = []
        if trails:
            ours, spy = pct(h.annual_return), pct(h.benchmark_annual_return)
            parts.append(f"returned {ours} a year against SPY's {spy}")
        if negative:
            parts.append(f"had a negative alpha ({pct(h.alpha_monthly, 2)} a month)")
        return "In the holdout period (2020 onward), the model " + " and ".join(parts) + "."
    return (
        f"In the holdout period (2020 onward), the model returned {pct(h.annual_return)} a year "
        f"against SPY's {pct(h.benchmark_annual_return)}, with a monthly alpha of "
        f"{pct(h.alpha_monthly, 2)} (t = {h.alpha_t:.2f})."
    )


def table(rows: list[tuple[str, Summary | None]]) -> list[str]:
    head = "| | " + " | ".join(name for name, _ in rows) + " |"
    sep = "|---|" + "---|" * len(rows)
    lines = [head, sep]

    def row(label: str, f: object) -> str:
        cells = []
        for _, s in rows:
            cells.append("n/a" if s is None else f(s))  # type: ignore[operator]
        return f"| {label} | " + " | ".join(cells) + " |"

    lines += [
        row("Months", lambda s: str(s.months)),
        row("Annual return", lambda s: pct(s.annual_return)),
        row("SPY annual return", lambda s: pct(s.benchmark_annual_return)),
        row("Annual volatility", lambda s: pct(s.annual_volatility).lstrip("+")),
        row("Sharpe ratio", lambda s: f"{s.sharpe:.2f}"),
        row("SPY Sharpe ratio", lambda s: f"{s.benchmark_sharpe:.2f}"),
        row("Maximum drawdown", lambda s: pct(s.max_drawdown)),
        row(
            "Months beating SPY",
            lambda s: f"{s.beat_benchmark_share * 100:.0f}% (p = {s.beat_benchmark_p:.2f})",
        ),
        row("Monthly alpha", lambda s: f"{pct(s.alpha_monthly, 2)} (t = {s.alpha_t:.2f})"),
        row("Beta", lambda s: f"{s.beta:.2f}"),
        row("Annual turnover", lambda s: f"{s.annual_turnover * 100:.0f}%"),
    ]
    return lines


def plain_english(base: Result) -> str:
    f = base.full
    return (
        f"Each month from {base.months[0].month:%B %Y} to {base.months[-1].month:%B %Y}, the "
        "model took the S&P 500 companies outside financials and real estate, scored each on "
        "how much gross profit it makes per dollar of assets, how cheap its earnings are, and "
        "how its price moved over the past year (skipping the last month), and held the top 10 "
        "for a month, at most 2 from any sector, after a 0.1% trading cost each way. Over the "
        f"whole period that returned {pct(f.annual_return)} a year against "
        f"{pct(f.benchmark_annual_return)} for SPY, beat SPY in "
        f"{f.beat_benchmark_share * 100:.0f}% of months, and its worst fall from a peak was "
        f"{pct(f.max_drawdown)}. The rules were fixed on 2026-12-05 before any data was "
        "pulled; the years from 2020 were never looked at while the rules were made, so they "
        "are the honest test."
    )


def render(results: list[Result], universe_size: int) -> str:
    base = results[0]
    lines = [
        f"**{headline(base)}**",
        "",
        "# Ideas model backtest",
        "",
        plain_english(base),
        "",
        f"![Growth of $1: model against SPY]({CHART_NAME})",
        "",
        f"## {base.variant.name} (the published rules)",
        "",
        *table(
            [
                ("Full sample", base.full),
                ("2012 to 2019 (design)", base.design),
                ("2020 onward (holdout)", base.holdout),
            ]
        ),
        "",
        "## Robustness checks (pre-registered)",
        "",
    ]
    for r in results[1:]:
        lines += [f"### {r.variant.name}", "", *table([("Full sample", r.full),
                  ("Design", r.design), ("Holdout", r.holdout)]), ""]  # fmt: skip
    lines += [
        "## What to keep in mind",
        "",
        f"- Coverage: on average {sum(m.scored for m in base.months) / len(base.months):.0f} "
        f"of the {universe_size} companies had all three factors in a month. The rest could "
        "not be picked, mostly energy and utility companies, which do not report a cost of "
        "revenue in their filings, and companies too new to have a year of filings.",
        f"- Survivorship bias: the {universe_size} companies are today's S&P 500 members. "
        "Companies that failed or left the index since 2012 are missing, which makes every "
        "past result look better than it was.",
        "- Backtest, not real money. Past results, including backtests, do not predict future "
        "returns.",
        "- Alpha is from a regression of monthly excess returns on SPY's, with Newey-West "
        "standard errors (lag in the code: floor(4 (n/100)^(2/9))). A t-statistic below about 2 "
        "means the alpha could easily be luck.",
        "- Months beating SPY uses a two-sided binomial test against 50%.",
        "- Turnover is one-way (the share of the portfolio replaced), per year.",
        "",
        "Generated by `python -m tidings backtest` (worker/tidings/ideas/).",
    ]
    return "\n".join(lines) + "\n"


def chart_svg(base: Result, width: int = 760, height: int = 360) -> str:
    """Growth of $1 for the model and SPY, as a plain SVG line chart (no plotting library).
    Log scale, so equal percentage moves look the same size in 2012 and 2024."""
    import math

    model = [1.0, *growth([m.net for m in base.months])]
    spy = [1.0, *growth([m.benchmark for m in base.months])]
    dates = [base.months[0].formed, *[m.month for m in base.months]]
    left, right, top, bottom = 56, 16, 16, 36
    w, h = width - left - right, height - top - bottom
    lo, hi = math.log(min(model + spy)), math.log(max(model + spy))
    span = hi - lo or 1.0

    def xy(i: int, v: float) -> tuple[float, float]:
        x = left + w * i / (len(dates) - 1)
        y = top + h * (1 - (math.log(v) - lo) / span)
        return x, y

    def path(values: list[float]) -> str:
        return " ".join(
            f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}"
            for i, (x, y) in enumerate(xy(i, v) for i, v in enumerate(values))
        )

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="Helvetica, Arial" font-size="12">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
    ]
    # Price-scale lines at round values of $1 growth.
    for v in (0.5, 1, 2, 3, 4, 6, 8, 10, 15, 20):
        if math.exp(lo) <= v <= math.exp(hi):
            _, y = xy(0, v)
            parts.append(
                f'<line x1="{left}" x2="{width - right}" y1="{y:.1f}" y2="{y:.1f}" '
                'stroke="#e5e5e5"/>'
            )
            parts.append(
                f'<text x="{left - 6}" y="{y + 4:.1f}" text-anchor="end" fill="#666">${v:g}</text>'
            )
    # Year labels and the holdout line.
    for i, d in enumerate(dates):
        if d.month == 12 and d.year % 2 == 1:
            x, _ = xy(i, 1)
            parts.append(
                f'<text x="{x:.1f}" y="{height - 12}" text-anchor="middle" fill="#666">'
                f"{d.year + 1}</text>"
            )
        if i and dates[i - 1] < HOLDOUT_START <= d:
            x, _ = xy(i, 1)
            parts.append(
                f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{top}" y2="{top + h}" stroke="#999" '
                'stroke-dasharray="4 4"/>'
            )
            parts.append(f'<text x="{x + 4:.1f}" y="{top + 12}" fill="#666">Holdout</text>')
    parts.append(f'<path d="{path(spy)}" fill="none" stroke="#8a8a8a" stroke-width="1.5"/>')
    parts.append(f'<path d="{path(model)}" fill="none" stroke="#1f5f8b" stroke-width="2"/>')
    parts.append(f'<text x="{left + 8}" y="{top + 14}" fill="#1f5f8b">Model (after costs)</text>')
    parts.append(f'<text x="{left + 8}" y="{top + 30}" fill="#8a8a8a">SPY</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"
