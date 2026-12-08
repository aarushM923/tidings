"""Number formatting for event text (SPEC 12.4: numbers with units and signs).

Negative numbers use the real minus sign (U+2212) instead of a hyphen, as the app does, so
a fall of 6.2% lines up with "+3.1%" in tabular figures. Examples below write it as "-".
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

MINUS = "\u2212"


def _round(value: Decimal, places: int) -> Decimal:
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def money(value: Decimal) -> str:
    """$345.87, or -$22.83 (with the real minus sign) for a negative amount."""
    sign = MINUS if value < 0 else ""
    return f"{sign}${_round(abs(value), 2):,}"


def signed_money(value: Decimal) -> str:
    """+$5.65 or -$22.83."""
    return ("+" if value >= 0 else "") + money(value)


def big_money(value: Decimal) -> str:
    """Large dollar amounts in short form: $420K, $6.4M, $94.9B, $1.2T.

    Below $1,000 the full amount is shown. One decimal place is kept for M, B and T, and
    dropped when it is zero ($6M, not $6.0M).
    """
    sign = MINUS if value < 0 else ""
    v = abs(value)
    for size, unit, places in (
        (Decimal("1e12"), "T", 1),
        (Decimal("1e9"), "B", 1),
        (Decimal("1e6"), "M", 1),
        (Decimal("1e3"), "K", 0),
    ):
        if v >= size:
            # normalize() drops a trailing zero: 6.0 becomes 6, 94.9 stays 94.9.
            short = _round(v / size, places).normalize()
            return f"{sign}${short:f}{unit}"
    return f"{sign}${_round(v, 2):,}"


def pct(fraction: Decimal, places: int = 1) -> str:
    """A fraction as an unsigned percent: Decimal('0.0619') -> '6.2%'."""
    return f"{_round(abs(fraction) * 100, places)}%"


def signed_pct(fraction: Decimal, places: int = 1) -> str:
    """+3.1% or -6.2%."""
    sign = "+" if fraction >= 0 else MINUS
    return sign + pct(fraction, places)


def shares(n: Decimal | int) -> str:
    """1,320 shares; fractional shares keep up to 2 decimal places."""
    d = Decimal(n)
    if d == d.to_integral_value():
        return f"{int(d):,}"
    return f"{_round(d, 2):,}"
