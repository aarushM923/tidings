"""Price moves (SPEC 9.2).

The idea comes from Eshita's alert app: alert when a stock crosses the user's threshold,
then again at each next multiple of it. A stock falling 3%, then 6%, then 9% in one day sends
three alerts at "normal" sensitivity, and no more than that.

All math is in Decimal so that exactly 3.00% counts as crossing a 3% threshold (with floats,
0.03 / 0.03 can come out as 0.9999...).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_FLOOR, Decimal
from typing import Any, Literal

from tidings.events.fmt import money, pct, signed_money, signed_pct
from tidings.events.model import EventDraft, Source

Sensitivity = Literal["fewer", "normal", "more"]
Direction = Literal["up", "down"]

# Thresholds as fractions of the previous close (SPEC 9.2). ADRs count as stocks.
THRESHOLDS: dict[tuple[str, Sensitivity], Decimal] = {
    ("stock", "fewer"): Decimal("0.05"),
    ("stock", "normal"): Decimal("0.03"),
    ("stock", "more"): Decimal("0.02"),
    ("etf", "fewer"): Decimal("0.025"),
    ("etf", "normal"): Decimal("0.015"),
    ("etf", "more"): Decimal("0.01"),
}


def day_change(price: Decimal, prev_close: Decimal) -> Decimal:
    """(price - previous close) / previous close, as a fraction: 0.031 means +3.1%."""
    return (price - prev_close) / prev_close


def threshold(kind: str, sensitivity: Sensitivity) -> Decimal:
    return THRESHOLDS[("etf" if kind == "etf" else "stock", sensitivity)]


def smallest_threshold(kind: str) -> Decimal:
    """The lowest threshold any user can pick for this kind ("more" sensitivity). A move
    smaller than this cannot alert anyone, so no event is made for it."""
    return threshold(kind, "more")


def direction_of(change: Decimal) -> Direction:
    return "down" if change < 0 else "up"


def level(change: Decimal, limit: Decimal) -> int:
    """How many whole thresholds the move has crossed: floor(|change| / threshold)."""
    return int((abs(change) / limit).to_integral_value(rounding=ROUND_FLOOR))


def new_alert_level(change: Decimal, limit: Decimal, last_level: int) -> int | None:
    """The level to alert at now, or None when this user should not be alerted.

    `last_level` is the highest level already sent today in the same direction (0 if none).
    """
    lvl = level(change, limit)
    if lvl >= 1 and lvl > last_level:
        return lvl
    return None


@dataclass(frozen=True)
class MoveInput:
    symbol: str
    name: str
    kind: str
    price: Decimal
    prev_close: Decimal
    at: datetime  # time of the quote (UTC)
    trading_day: date  # New York date of the session


def price_dedupe_key(symbol: str, day: date) -> str:
    # One price_move event per symbol per trading day, updated in place.
    return f"price_move:{symbol}:{day.isoformat()}"


def build_price_event(
    move: MoveInput,
    previous: dict[str, Any] | None,
    reason: str,
    reason_sources: list[Source],
) -> EventDraft | None:
    """The day's price_move event, or None if the move is too small to alert anyone.

    `previous` is the stored payload of today's event, if there is one. Once an event exists
    it keeps being updated even if the move shrinks, so the app shows the latest numbers.
    """
    change = day_change(move.price, move.prev_close)
    if previous is None and abs(change) < smallest_threshold(move.kind):
        return None

    # The day's largest move, kept across updates. A reversal past it replaces it.
    largest = change
    occurred = move.at
    if previous is not None:
        prev_largest = Decimal(str(previous["largest_change"]))
        if abs(prev_largest) >= abs(change):
            largest = prev_largest
            occurred = datetime.fromisoformat(previous["largest_at"])

    word = "Up" if change >= 0 else "Down"
    title = f"{word} {pct(change)} to {money(move.price)}"
    numbers = [
        ("Price", money(move.price)),
        ("Previous close", money(move.prev_close)),
        ("Change", f"{signed_money(move.price - move.prev_close)} ({signed_pct(change, 2)})"),
    ]
    if largest != change:
        numbers.append(("Largest move today", signed_pct(largest)))
    return EventDraft(
        symbol=move.symbol,
        kind="price_move",
        tier=1,
        occurred_at=occurred,
        title=title,
        summary=reason,
        dedupe_key=price_dedupe_key(move.symbol, move.trading_day),
        sources=reason_sources,
        numbers=numbers,
        extra={
            "price": str(move.price),
            "prev_close": str(move.prev_close),
            "change": str(change),
            "largest_change": str(largest),
            "largest_at": occurred.isoformat(),
            "as_of": move.at.isoformat(),
        },
    )
