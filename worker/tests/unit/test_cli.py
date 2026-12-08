"""The command line knows every scheduled job and refuses unknown ones."""

from __future__ import annotations

import pytest

from tidings import config
from tidings.__main__ import BUILT, JOBS, main


def test_every_job_in_the_schedule_exists() -> None:
    expected = {
        "tick",
        "earnings",
        "digest",
        "weekly",
        "sync",
        "ideas",
        "scoreboard",
        "backtest",
        "metrics",
        "backfill",
    }
    assert set(JOBS) == expected


@pytest.mark.parametrize("job", sorted(set(JOBS) - set(BUILT)))
def test_unbuilt_jobs_exit_cleanly(job: str) -> None:
    assert main([job]) == 0


def test_sync_without_a_database_url_says_what_is_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("tidings.__main__.get_settings", lambda: config.Settings())
    with pytest.raises(RuntimeError, match="DATABASE_URL is not set"):
        main(["sync"])


def test_unknown_job_is_rejected() -> None:
    with pytest.raises(SystemExit):
        main(["trade"])


def test_force_is_accepted_by_every_job() -> None:
    from tidings.__main__ import build_parser

    for job in JOBS:
        assert build_parser().parse_args([job, "--force"]).force is True
        assert build_parser().parse_args([job]).force is False
