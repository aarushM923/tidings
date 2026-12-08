"""Short names for the news filter (SPEC 9.3) and readable names from SEC capitals."""

from __future__ import annotations

import pytest

from tidings.universe.names import display_name, short_name, strip_state_tag


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Apple Inc.", "Apple"),
        ("Microsoft Corporation", "Microsoft"),
        ("The Coca-Cola Company", "Coca-Cola"),
        ("JPMorgan Chase & Co.", "JPMorgan Chase"),
        ("Alphabet Inc. (Class A)", "Alphabet"),
        ("Fox Corp Class B", "Fox"),
        ("Booking Holdings Inc.", "Booking"),
        ("UnitedHealth Group Incorporated", "UnitedHealth Group Incorporated"),
        ("Taiwan Semiconductor Manufacturing Co Ltd", "Taiwan Semiconductor Manufacturing"),
        ("Linde plc", "Linde"),
        ("HDFC Bank Ltd ADR", "HDFC Bank"),
        ("3M", "3M"),
        ("Group 1 Automotive, Inc.", "Group 1 Automotive"),
        # A name made only of suffix words keeps one word rather than becoming empty.
        ("The Company", "Company"),
        ("BANK OF AMERICA CORP /DE/", "BANK OF AMERICA"),
    ],
)
def test_short_name(name: str, expected: str) -> None:
    assert short_name(name) == expected


def test_strip_state_tag() -> None:
    assert strip_state_tag("OCCIDENTAL PETROLEUM CORP /DE/") == "OCCIDENTAL PETROLEUM CORP"
    assert strip_state_tag("Apple Inc.") == "Apple Inc."


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("BANK OF AMERICA CORP /DE/", "Bank of America Corp"),
        ("AMAZON COM INC", "Amazon Com Inc"),
        ("COCA COLA CO", "Coca Cola Co"),
        ("SPDR S&P 500 ETF TRUST", "SPDR S&P 500 ETF Trust"),
        ("INTERNATIONAL BUSINESS MACHINES CORP", "International Business Machines Corp"),
        ("AMC ENTERTAINMENT HOLDINGS, INC.", "AMC Entertainment Holdings, Inc."),
        ("JOHNSON & JOHNSON", "Johnson & Johnson"),
        ("COCA-COLA CONSOLIDATED, INC.", "Coca-Cola Consolidated, Inc."),
        # Names that already use lowercase are left as the company wrote them.
        ("Apple Inc.", "Apple Inc."),
        ("abrdn Gold ETF Trust", "abrdn Gold ETF Trust"),
    ],
)
def test_display_name(name: str, expected: str) -> None:
    assert display_name(name) == expected
