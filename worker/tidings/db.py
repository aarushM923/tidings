"""Database access with plain SQL through psycopg 3.

The worker connects with DATABASE_URL, as the database owner, so row-level security does
not limit it. Every function takes an open connection; the caller decides when to commit.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import astuple
from datetime import datetime, timedelta
from typing import Any

import psycopg

from tidings.universe.securities import Security

# SPEC 7 and 15: deliveries and app_events older than this are deleted by the sync job.
RETENTION = timedelta(days=180)
BRIEFING_RETENTION = timedelta(days=30)

# The local Supabase database from `make dev`. Used by `make sync-local` and the
# integration tests, never in production.
LOCAL_DATABASE_URL = "postgresql://postgres:postgres@127.0.0.1:54322/postgres"

_SECURITY_COLUMNS = (
    "symbol", "name", "short_name", "cik", "kind", "exchange", "sector", "in_sp500"
)  # fmt: skip


def connect(url: str) -> psycopg.Connection[Any]:
    return psycopg.connect(url, connect_timeout=10)


# ---------------------------------------------------------------------------------------
# Job log
# ---------------------------------------------------------------------------------------
def start_job(conn: psycopg.Connection[Any], job: str, now: datetime) -> int:
    """Record that a job started. Returns the job_runs id."""
    row = conn.execute(
        "insert into public.job_runs (job, started_at) values (%s, %s) returning id",
        (job, now),
    ).fetchone()
    assert row is not None
    return int(row[0])


def run_job(
    conn: psycopg.Connection[Any], job: str, now: datetime, work: Callable[[], dict[str, Any]]
) -> dict[str, Any]:
    """Run `work` as one transaction and log it in job_runs.

    The "started" row is committed first, so a crash still leaves a trace. If `work` raises,
    its changes are rolled back, the run is marked failed with the error, and the error is
    raised again so the scheduled workflow shows red.
    """
    run_id = start_job(conn, job, now)
    conn.commit()
    try:
        stats = work()
        finish_job(conn, run_id, ok=True, stats=stats)
        conn.commit()
    except Exception as exc:
        conn.rollback()
        finish_job(conn, run_id, ok=False, stats={"error": str(exc)[:500]})
        conn.commit()
        raise
    return stats


def ran_ok_since(conn: psycopg.Connection[Any], job: str, since: datetime) -> bool:
    """True if `job` finished successfully at or after `since` (so this slot is done)."""
    row = conn.execute(
        "select exists (select 1 from public.job_runs where job = %s and ok and started_at >= %s)",
        (job, since),
    ).fetchone()
    return bool(row and row[0])


def finish_job(
    conn: psycopg.Connection[Any], run_id: int, *, ok: bool, stats: dict[str, Any]
) -> None:
    conn.execute(
        "update public.job_runs set finished_at = now(), ok = %s, stats = %s where id = %s",
        (ok, json.dumps(stats), run_id),
    )


# ---------------------------------------------------------------------------------------
# Securities
# ---------------------------------------------------------------------------------------
def active_security_count(conn: psycopg.Connection[Any]) -> int:
    row = conn.execute("select count(*) from public.securities where active").fetchone()
    return int(row[0]) if row else 0


def sync_securities(conn: psycopg.Connection[Any], universe: Sequence[Security]) -> dict[str, int]:
    """Make the securities table match `universe`.

    New symbols are inserted, changed rows updated, and symbols no longer listed are marked
    inactive (not deleted, because watchlists and old events still point at them).
    Returns counts of inserted, updated and deactivated rows.
    """
    cols = ", ".join(_SECURITY_COLUMNS)
    existing = {
        row[0]: row
        for row in conn.execute(f"select {cols}, active from public.securities").fetchall()  # noqa: S608 (fixed column list, no user input)
    }

    to_insert, to_update = [], []
    for sec in universe:
        values = astuple(sec)
        old = existing.get(sec.symbol)
        if old is None:
            to_insert.append(values)
        elif tuple(old[:-1]) != values or not old[-1]:
            to_update.append(values)

    placeholders = ", ".join(["%s"] * len(_SECURITY_COLUMNS))
    with conn.cursor() as cur:
        if to_insert:
            cur.executemany(
                f"insert into public.securities ({cols}) values ({placeholders})",  # noqa: S608
                to_insert,
            )
        if to_update:
            cur.executemany(
                """
                update public.securities
                set name = %s, short_name = %s, cik = %s, kind = %s, exchange = %s,
                    sector = %s, in_sp500 = %s, active = true, updated_at = now()
                where symbol = %s
                """,
                [(*v[1:], v[0]) for v in to_update],
            )
        # Symbols that left the list: inactive, and no longer flagged as S&P 500 members.
        cur.execute(
            """
            update public.securities
            set active = false, in_sp500 = false, updated_at = now()
            where active and not (symbol = any(%s))
            """,
            ([s.symbol for s in universe],),
        )
        deactivated = cur.rowcount

    return {"inserted": len(to_insert), "updated": len(to_update), "deactivated": deactivated}


# ---------------------------------------------------------------------------------------
# Retention
# ---------------------------------------------------------------------------------------
def delete_old_rows(conn: psycopg.Connection[Any], now: datetime) -> dict[str, int]:
    """Delete deliveries and app_events older than 180 days (SPEC 15)."""
    cutoff = now - RETENTION
    deliveries = conn.execute(
        "delete from public.deliveries where queued_at < %s", (cutoff,)
    ).rowcount
    app_events = conn.execute("delete from public.app_events where at < %s", (cutoff,)).rowcount
    # Morning briefings are only for reading that day; a month is plenty.
    briefings = conn.execute(
        "delete from public.briefings where created_at < %s", (now - BRIEFING_RETENTION,)
    ).rowcount
    return {
        "deliveries_deleted": deliveries,
        "app_events_deleted": app_events,
        "briefings_deleted": briefings,
    }
