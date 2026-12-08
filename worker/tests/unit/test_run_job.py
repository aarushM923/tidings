"""db.run_job: the job log and the one-transaction rule, checked with a fake connection."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from tidings import db

NOW = datetime(2026, 12, 13, 8, 0, tzinfo=UTC)


class FakeResult:
    def fetchone(self) -> tuple[int]:
        return (7,)


class FakeConn:
    """Records the SQL and transaction calls run_job makes."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def execute(self, sql: str, params: Any = None) -> FakeResult:
        verb = " ".join(sql.split()[:2])  # e.g. "insert into", "update public.job_runs"
        self.calls.append(f"{verb} {params[0] if params else ''}".strip())
        return FakeResult()

    def commit(self) -> None:
        self.calls.append("commit")

    def rollback(self) -> None:
        self.calls.append("rollback")


def test_successful_job_is_logged_ok() -> None:
    conn = FakeConn()
    stats = db.run_job(conn, "sync", NOW, lambda: {"inserted": 3})  # type: ignore[arg-type]
    assert stats == {"inserted": 3}
    assert conn.calls == [
        "insert into sync",  # started row
        "commit",  # kept even if the work fails
        "update public.job_runs True",  # finished, ok = true
        "commit",
    ]


def test_failed_job_rolls_back_and_is_logged_failed() -> None:
    conn = FakeConn()

    def work() -> dict[str, Any]:
        raise RuntimeError("SEC list was empty")

    with pytest.raises(RuntimeError, match="SEC list was empty"):
        db.run_job(conn, "sync", NOW, work)  # type: ignore[arg-type]
    assert conn.calls == [
        "insert into sync",
        "commit",
        "rollback",  # the work's changes are undone
        "update public.job_runs False",  # finished, ok = false
        "commit",
    ]
