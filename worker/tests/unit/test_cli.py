"""The command line knows every scheduled job and refuses unknown ones."""

from __future__ import annotations

import pytest

from tidings.__main__ import JOBS, main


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
    }
    assert set(JOBS) == expected


@pytest.mark.parametrize("job", sorted(JOBS))
def test_unbuilt_jobs_exit_cleanly(job: str) -> None:
    assert main([job]) == 0


def test_unknown_job_is_rejected() -> None:
    with pytest.raises(SystemExit):
        main(["trade"])
