"""The checkup job against a real database (SPEC 19.6), with the same made-up holdings as
tests/unit/test_checkup.py, so the stored sentences must match the hand-checked ones.
Rolled back at the end. Skipped when no database runs."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import psycopg
import pytest

from tidings import db
from tidings.checkup.job import run_checkup

pytestmark = pytest.mark.integration
USER = "00000000-0000-0000-0000-00000000c0c0"


@pytest.fixture
def conn() -> Iterator[psycopg.Connection[Any]]:
    try:
        connection = psycopg.connect(db.LOCAL_DATABASE_URL, connect_timeout=2)
    except psycopg.OperationalError:
        pytest.skip("local Supabase is not running (start it with make dev)")
    try:
        yield connection
    finally:
        connection.rollback()
        connection.close()


def seed(conn: psycopg.Connection[Any]) -> None:
    run = conn.execute
    run("delete from public.holdings")
    run("delete from public.checkup_results")
    run("insert into auth.users (id, email) values (%s, 'c@example.test') on conflict do nothing",
        (USER,))  # fmt: skip
    for sym, name, kind, sector in [
        ("ZNVD", "NVIDIA", "stock", "Information Technology"),
        ("ZAPL", "Apple", "stock", "Information Technology"),
        ("ZMSF", "Microsoft", "stock", "Information Technology"),
        ("ZAMZ", "Amazon", "stock", "Consumer Discretionary"),
        ("ZTSL", "Tesla", "stock", "Consumer Discretionary"),
        ("ZQQQ", "Invesco QQQ", "etf", None),
        ("ZARK", "ARK Innovation", "etf", None),
    ]:
        run(
            """
            insert into public.securities (symbol, name, short_name, kind, sector)
            values (%s, %s, %s, %s, %s)
            on conflict (symbol) do update set kind = excluded.kind, sector = excluded.sector,
              short_name = excluded.short_name
            """,
            (sym, name, name, kind, sector),
        )
    for sym, close in [("ZNVD", 150), ("ZAPL", 200), ("ZQQQ", 500), ("ZARK", 60)]:
        run(
            "insert into public.quotes_daily (symbol, date, close) values (%s, '2026-12-08', %s)"
            " on conflict (symbol, date) do update set close = excluded.close",
            (sym, close),
        )
    positions: dict[str, list[tuple[str | None, str]]] = {
        "ZQQQ": [("ZNVD", "0.20"), ("ZAPL", "0.20"), ("ZMSF", "0.20"), ("ZAMZ", "0.30"),
                 (None, "0.05")],
        "ZARK": [("ZNVD", "0.10"), ("ZTSL", "0.50"), ("ZAMZ", "0.20"), (None, "0.10")],
    }  # fmt: skip
    other = {"ZQQQ": "0.05", "ZARK": "0.10"}
    for fund, rows in positions.items():
        for i, (held, pct) in enumerate(rows):
            run(
                """
                insert into public.fund_holdings
                  (fund_symbol, as_of, accession, holding_symbol, holding_name, cusip, pct)
                values (%s, '2026-09-30', %s, %s, %s, %s, %s)
                """,
                (fund, f"acc-{fund}", held, f"Holding {i}", f"{fund}{i:05d}", pct),
            )
        run("insert into public.fund_other values (%s, '2026-09-30', %s, %s)",
            (fund, f"acc-{fund}", other[fund]))  # fmt: skip
    run(
        "insert into public.fund_fees values ('ZQQQ', 0.0020, '2026-01-30', 'f1', 'https://sec.test/f1')"
    )
    run(
        "insert into public.fund_fees values ('ZARK', 0.0075, '2026-01-30', 'f2', 'https://sec.test/f2')"
    )
    for sym, shares in [("ZNVD", 10), ("ZAPL", 5), ("ZQQQ", 9), ("ZARK", 50)]:
        run("insert into public.holdings (user_id, symbol, shares) values (%s, %s, %s)",
            (USER, sym, shares))  # fmt: skip


def test_the_job_stores_the_hand_checked_check_up(conn: psycopg.Connection[Any]) -> None:
    seed(conn)
    assert run_checkup(conn, datetime(2026, 12, 8, 22, 30, tzinfo=UTC)) == {
        "users": 1,
        "removed": 0,
    }
    row = conn.execute(
        """
        select total_value, findings, funds, other_pct, fund_holdings_as_of
        from public.checkup_results where user_id = %s
        """,
        (USER,),
    ).fetchone()
    assert row is not None
    total, findings, funds, other, as_of = row
    assert total == Decimal(10000)
    assert other == Decimal("0.105")
    assert str(as_of) == "2026-09-30"
    assert [f["sentence"] for f in findings] == [
        "ZARK charges 0.75% a year, about $23 on your $3,000.",
        "Information Technology is 55% of your money.",
        "NVIDIA is 27% of your money: 15% from shares you own and 12% through ZARK and ZQQQ.",
    ]
    assert funds == [
        {"symbol": "ZARK", "value": "3000", "expense_ratio": "0.0075", "yearly_cost": "22.5"},
        {"symbol": "ZQQQ", "value": "4500", "expense_ratio": "0.002", "yearly_cost": "9"},
    ]


def test_owning_shares_adds_to_the_watchlist_and_removing_deletes_them(
    conn: psycopg.Connection[Any],
) -> None:
    seed(conn)
    watched = conn.execute(
        "select symbol from public.watchlist_items where user_id = %s order by symbol", (USER,)
    ).fetchall()
    assert [w[0] for w in watched] == ["ZAPL", "ZARK", "ZNVD", "ZQQQ"]
    conn.execute(
        "delete from public.watchlist_items where user_id = %s and symbol = 'ZNVD'", (USER,)
    )
    left = conn.execute("select symbol from public.holdings where user_id = %s", (USER,)).fetchall()
    assert "ZNVD" not in [r[0] for r in left]


def test_a_user_with_no_shares_left_loses_the_old_result(conn: psycopg.Connection[Any]) -> None:
    seed(conn)
    run_checkup(conn)
    conn.execute("delete from public.holdings where user_id = %s", (USER,))
    assert run_checkup(conn)["removed"] == 1
