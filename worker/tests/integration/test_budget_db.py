"""The LLM spending ledger and stored SEC numbers against a real database. Rolled back."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import psycopg
import pytest

from tidings import db
from tidings.fundamentals import Row, save
from tidings.llm import budget

pytestmark = pytest.mark.integration


@pytest.fixture
def conn() -> Iterator[psycopg.Connection[Any]]:
    try:
        connection = psycopg.connect(db.LOCAL_DATABASE_URL, connect_timeout=2)
    except psycopg.OperationalError:
        pytest.skip("local Supabase is not running (start it with make dev)")
    try:
        connection.execute("delete from public.llm_usage")
        yield connection
    finally:
        connection.rollback()
        connection.close()


def add(conn: psycopg.Connection[Any], at: str, usd: str) -> None:
    conn.execute(
        "insert into public.llm_usage (at, source, model, input_tokens, output_tokens, cost_usd)"
        " values (%s, 'ask', 'm', 1, 1, %s)",
        (at, usd),
    )


def test_spending_counts_from_the_new_york_month_start(conn: psycopg.Connection[Any]) -> None:
    add(conn, "2026-12-01T04:59:00Z", "7")  # 11:59 PM Nov 30 in New York: last month
    add(conn, "2026-12-01T05:00:00Z", "3")  # midnight Dec 1 in New York
    add(conn, "2026-12-09T12:00:00Z", "0.5")
    now = datetime(2026, 12, 9, 15, 0, tzinfo=UTC)
    assert budget.spent_this_month(conn, now) == Decimal("3.5")


def test_record_writes_one_priced_row(conn: psycopg.Connection[Any]) -> None:
    # record() commits, which would end the test's rolled-back transaction, so count rows
    # before and after and clean up by hand.
    before = conn.execute("select count(*) from public.llm_usage").fetchone()
    budget.record(conn, "claude-haiku-5-5", 2000, 100)
    row = conn.execute(
        "select source, cost_usd from public.llm_usage order by id desc limit 1"
    ).fetchone()
    assert row == ("worker", Decimal("0.000250"))
    budget.record(conn, "claude-haiku-5-5", 0, 0)  # nothing used: no row
    after = conn.execute("select count(*) from public.llm_usage").fetchone()
    assert before and after and after[0] == before[0] + 1
    conn.execute("delete from public.llm_usage where model = 'claude-haiku-5-5'")
    conn.commit()


def test_saving_numbers_twice_adds_them_once(conn: psycopg.Connection[Any]) -> None:
    r = Row(
        "0000000001",
        "Assets",
        None,
        date(2025, 9, 27),
        360.0,
        "10-K",
        date(2025, 10, 31),
        "acc-test",
    )
    assert save(conn, [r]) == 1
    assert save(conn, [r]) == 0
