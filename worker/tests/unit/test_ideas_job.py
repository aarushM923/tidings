"""The backtest command end to end on made-up files: prices on disk, resumable fetching,
the report and chart, and the honest first line."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from tests.unit.test_ideas_model import synthetic
from tidings.events.fmt import MINUS
from tidings.ideas import backtest, data, job, report
from tidings.market.tiingo import DailyBar, parse_bars


class FakeTiingo:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def daily_bars(self, symbol: str, start: date, end: date) -> list[DailyBar]:
        self.calls.append(symbol)
        return [DailyBar(date(2024, 1, 2), 10.0, 9.5), DailyBar(date(2024, 1, 3), 11.0, 10.45)]


def test_fetch_prices_skips_symbols_already_on_disk(tmp_path: Path) -> None:
    fake = FakeTiingo()
    assert data.fetch_prices(fake, ["AAA", "BBB"], tmp_path, date(2024, 2, 1)) == 2
    # A second run (after a rate limit stopped the first, say) fetches nothing again.
    assert data.fetch_prices(fake, ["AAA", "BBB", "CCC"], tmp_path, date(2024, 2, 1)) == 1
    assert fake.calls == ["AAA", "BBB", "CCC"]
    close, adj = data.load_prices(tmp_path, ["AAA", "ZZZ"])
    assert list(close.columns) == ["AAA"]
    assert adj["AAA"].tolist() == [9.5, 10.45]


def test_parse_bars_keeps_raw_and_adjusted_closes() -> None:
    rows: list[dict[str, Any]] = [
        {"date": "2024-01-03T00:00:00.000Z", "close": 11, "adjClose": 10.45},
        {"date": "2024-01-02T00:00:00.000Z", "close": 10, "adjClose": 9.5},
        {"date": "2024-01-04T00:00:00.000Z", "close": None, "adjClose": 1},
    ]
    assert parse_bars(rows) == [
        DailyBar(date(2024, 1, 2), 10.0, 9.5),
        DailyBar(date(2024, 1, 3), 11.0, 10.45),
    ]


def write_synthetic(tmp_path: Path) -> tuple[list[data.Member], dict[str, object]]:
    """Daily files built from the monthly synthetic set: one row per month-end."""
    inputs = synthetic()
    for symbol in [*inputs.universe, "SPY"]:
        series = inputs.monthly_adj[symbol] if symbol != "SPY" else inputs.benchmark
        frame = pd.DataFrame(
            {"date": series.index, "close": series.to_numpy(), "adj_close": series.to_numpy()}
        )
        path = data.price_file(tmp_path, symbol)
        path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_parquet(path, index=False)
    members = [data.Member(s, "1", inputs.sectors[s]) for s in inputs.universe]
    return members, dict(inputs.facts)


DTB3 = "observation_date,DTB3\n2009-12-31,1.2\n"


def test_the_command_writes_the_report_and_chart(tmp_path: Path) -> None:
    members, facts = write_synthetic(tmp_path)
    inputs = job.build_inputs(members, tmp_path, facts, DTB3)  # type: ignore[arg-type]
    assert inputs.risk_free.iloc[0] == 0.012 / 12
    outcome = job.run_all(inputs)
    path = job.write_reports(outcome, tmp_path / "reports")
    text = path.read_text()
    assert text.startswith("**In the holdout period (2020 onward)") or text.startswith(
        "**The holdout period"
    )
    assert "Top 20, at most 4 per sector" in text and "Top 10, no sector cap" in text
    assert "Survivorship bias: the 30 companies are today's S&P 500 members." in text
    svg = (tmp_path / "reports" / "backtest.svg").read_text()
    assert svg.startswith("<svg") and svg.count("<path") == 2
    params, metrics, monthly = job.run_record(outcome)
    assert params["registered"] == "2026-12-05"
    assert set(metrics) == {v.name for v in backtest.VARIANTS}
    assert len(monthly) == 48 and len(monthly[0]["holdings"]) == 10


def test_the_first_line_says_so_when_the_holdout_trails_spy() -> None:
    inputs = synthetic()
    # Extend to 2021 by repeating the data, then make the model lose in the holdout.
    result = backtest.evaluate(backtest.BASE, backtest.run(inputs))
    months = [replace(m, month=m.month + pd.DateOffset(years=8)) for m in result.months[:24]]
    # SPY alternates +2% and 0%; the model makes half of SPY's move minus 1% a month, so
    # its alpha is clearly negative.
    swings = [0.02 if i % 2 == 0 else 0.0 for i in range(len(months))]
    losing = [
        replace(m, net=-0.01 + 0.5 * (b - 0.01), benchmark=b)
        for m, b in zip(months, swings, strict=True)
    ]
    bad = backtest.evaluate(backtest.BASE, result.months + losing)
    line = report.headline(bad)
    assert line.startswith(f"In the holdout period (2020 onward), the model returned {MINUS}")
    assert "against SPY's +12.6%" in line  # 24 months: 1.02^12 over 2 years = 1.02^6 - 1
    assert "negative alpha" in line
    assert np.isfinite(bad.full.sharpe)
