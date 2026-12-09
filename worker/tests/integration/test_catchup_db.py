"""The catch-up's record of which stocks are done, against a real database. Rolled back at
the end. Skipped when no database runs."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import psycopg
import pytest

from tidings import db
from tidings.store import PgStore

pytestmark = pytest.mark.integration
NOW = datetime(2026, 12, 9, 1, 55, tzinfo=UTC)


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


def test_a_stock_is_marked_caught_up_once(conn: psycopg.Connection[Any]) -> None:
    for sym in ("ZCA1", "ZCA2"):
        conn.execute(
            "insert into public.securities (symbol, name, short_name) values (%s, %s, %s)"
            " on conflict (symbol) do update set caught_up_at = null",
            (sym, f"{sym} Inc", sym),
        )
    store = PgStore(conn)
    assert store.not_caught_up(["ZCA1", "ZCA2", "NOPE"]) == ["ZCA1", "ZCA2"]
    store.mark_caught_up(["ZCA1"], NOW)
    assert store.not_caught_up(["ZCA1", "ZCA2"]) == ["ZCA2"]
    row = conn.execute(
        "select caught_up_at from public.securities where symbol = 'ZCA1'"
    ).fetchone()
    assert row is not None and row[0] == NOW
