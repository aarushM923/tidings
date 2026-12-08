"""The monthly LLM spending cap (SPEC 16): $20 a month for everything, then template text.

Every worker job and the ask function write each run's tokens and cost to llm_usage. Before a
job uses the model, it adds up this month's rows (New York month); at the cap it runs with
no LLM, so every summary uses its plain template until the month turns.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

import psycopg

from tidings.delivery.dispatch import month_start

MONTHLY_CAP_USD = Decimal(20)

# Dollars per million tokens (input, output). Same table as supabase/functions/_shared/ask.ts.
PRICES: dict[str, tuple[Decimal, Decimal]] = {
    "claude-haiku-5-5": (Decimal("0.10"), Decimal("0.50")),
}
# An unknown model is priced high, so it reaches the cap early rather than late.
UNKNOWN_MODEL = (Decimal(5), Decimal(25))
MILLION = Decimal(1_000_000)


def cost(model: str, input_tokens: int, output_tokens: int) -> Decimal:
    price_in, price_out = PRICES.get(model, UNKNOWN_MODEL)
    return (input_tokens * price_in + output_tokens * price_out) / MILLION


def spent_this_month(conn: psycopg.Connection[Any], now: datetime) -> Decimal:
    row = conn.execute(
        "select coalesce(sum(cost_usd), 0) from public.llm_usage where at >= %s",
        (month_start(now),),
    ).fetchone()
    return Decimal(row[0]) if row else Decimal(0)


def record(
    conn: psycopg.Connection[Any], model: str, input_tokens: int, output_tokens: int
) -> None:
    """One row for a job's calls. Committed at once, so a later failure keeps the count."""
    if input_tokens == 0 and output_tokens == 0:
        return
    conn.execute(
        """
        insert into public.llm_usage (source, model, input_tokens, output_tokens, cost_usd)
        values ('worker', %s, %s, %s, %s)
        """,
        (model, input_tokens, output_tokens, cost(model, input_tokens, output_tokens)),
    )
    conn.commit()
