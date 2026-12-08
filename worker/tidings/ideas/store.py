"""Database reads and writes for the ideas and scoreboard jobs. Only market tables:
securities, quotes_daily, factor_scores, picks and scoreboard_daily (SPEC 11.6)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from typing import Any

import pandas as pd
import psycopg

from tidings.ideas.publish import PickRow
from tidings.ideas.scoreboard import Publication


@dataclass(frozen=True)
class StoredPick:
    month: date
    published_on: date
    symbol: str
    entry_price: float
    retired_on: date | None


class PgIdeasStore:
    def __init__(self, conn: psycopg.Connection[Any]) -> None:
        self.conn = conn

    def names(self, symbols: list[str]) -> dict[str, str]:
        rows = self.conn.execute(
            "select symbol, short_name from public.securities where symbol = any(%s)", (symbols,)
        ).fetchall()
        return {r[0]: r[1] for r in rows}

    def published(self, month: date) -> bool:
        row = self.conn.execute(
            "select exists(select 1 from public.picks where month = %s and not dry_run)", (month,)
        ).fetchone()
        return bool(row and row[0])

    def save_scores(self, as_of: date, table: pd.DataFrame) -> None:
        cols = ("quality", "value", "momentum", "z_quality", "z_value", "z_momentum", "composite")
        ranks = table["composite"].rank(ascending=False, method="first").to_dict()
        records = table[list(cols)].astype(float).to_dict(orient="index")
        for symbol, r in records.items():
            values = [None if pd.isna(r[c]) else float(r[c]) for c in cols]
            rank = None if pd.isna(ranks[symbol]) else int(ranks[symbol])
            self.conn.execute(
                """
                insert into public.factor_scores (as_of, symbol, quality, value, momentum,
                  z_quality, z_value, z_momentum, composite, rank)
                values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                on conflict (as_of, symbol) do update set quality = excluded.quality,
                  value = excluded.value, momentum = excluded.momentum,
                  z_quality = excluded.z_quality, z_value = excluded.z_value,
                  z_momentum = excluded.z_momentum, composite = excluded.composite,
                  rank = excluded.rank
                """,
                (as_of, str(symbol), *values, rank),
            )

    def save_picks(self, rows: list[PickRow], dry_run: bool) -> int:
        """Store a publication. A dry run replaces the month's earlier dry run; a real one
        replaces the dry run and is never written twice."""
        if not rows:
            return 0
        month = rows[0].month
        if self.published(month):
            return 0
        self.conn.execute("delete from public.picks where month = %s and dry_run", (month,))
        for r in rows:
            self.conn.execute(
                """
                insert into public.picks (month, published_on, symbol, rank, entry_price,
                  composite, evidence, explanation, dry_run)
                values (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (r.month, r.published_on, r.symbol, r.rank, r.entry_price, r.composite,
                 json.dumps(r.evidence), r.explanation, dry_run),
            )  # fmt: skip
        return len(rows)

    def picks(self) -> list[StoredPick]:
        rows = self.conn.execute(
            """
            select month, published_on, symbol, entry_price, retired_on from public.picks
            where not dry_run order by published_on, rank
            """
        ).fetchall()
        return [StoredPick(r[0], r[1], r[2], float(r[3]), r[4]) for r in rows]

    def closes(self, symbols: list[str], since: date) -> pd.DataFrame:
        rows = self.conn.execute(
            """
            select date, symbol, close from public.quotes_daily
            where symbol = any(%s) and date >= %s
            """,
            (symbols, since),
        ).fetchall()
        if not rows:
            return pd.DataFrame()
        frame = pd.DataFrame(rows, columns=["date", "symbol", "close"])
        frame["date"] = pd.to_datetime(frame["date"])
        frame["close"] = frame["close"].astype(float)
        return frame.pivot(index="date", columns="symbol", values="close").sort_index()

    def set_entry(self, published_on: date, symbol: str, price: float) -> None:
        self.conn.execute(
            """
            update public.picks set entry_price = %s
            where published_on = %s and symbol = %s and not dry_run
            """,
            (price, published_on, symbol),
        )

    def retire(self, month: date, day: date, exits: dict[str, float]) -> None:
        for symbol, price in exits.items():
            self.conn.execute(
                """
                update public.picks set exit_price = %s, retired_on = %s
                where month = %s and symbol = %s and not dry_run and retired_on is null
                """,
                (price, day, month, symbol),
            )

    def save_index(self, index: pd.DataFrame) -> int:
        for day, r in index.iterrows():
            self.conn.execute(
                """
                insert into public.scoreboard_daily (date, portfolio_index, spy_index)
                values (%s, %s, %s)
                on conflict (date) do update set portfolio_index = excluded.portfolio_index,
                  spy_index = excluded.spy_index
                """,
                (day, round(float(r["portfolio"]), 4), round(float(r["spy"]), 4)),
            )
        return len(index)


def publications(picks: list[StoredPick]) -> list[Publication]:
    by_day: dict[date, list[str]] = {}
    for p in picks:
        by_day.setdefault(p.published_on, []).append(p.symbol)
    return [Publication(d, tuple(s)) for d, s in sorted(by_day.items())]
