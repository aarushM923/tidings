"""Masking rules for logs. Expected values worked out by hand."""

from __future__ import annotations

import logging

import pytest

from tidings.privacy import ScrubFilter, mask_email, mask_name, mask_phone, scrub


def test_mask_email_keeps_two_letters_and_domain() -> None:
    assert mask_email("aarush@gmail.com") == "aa***@gmail.com"


def test_mask_email_short_local_part() -> None:
    assert mask_email("a@x.org") == "a***@x.org"


def test_mask_email_without_at_sign() -> None:
    assert mask_email("not-an-email") == "***"


def test_mask_phone_keeps_last_two_digits() -> None:
    # +14155550123 has 11 digits: 9 stars and then "23".
    assert mask_phone("+14155550123") == "+*********23"


def test_mask_name() -> None:
    assert mask_name("Jane Q Doe") == "J*** Q*** D***"
    assert mask_name("") == "***"


def test_scrub_masks_everything_in_a_sentence() -> None:
    text = "Sent to jane.doe@example.com and +14155550123 ok"
    assert scrub(text) == "Sent to ja***@example.com and +*********23 ok"


def test_log_filter_masks_arguments(caplog: pytest.LogCaptureFixture) -> None:
    logger = logging.getLogger("test.scrub")
    logger.addFilter(ScrubFilter())
    with caplog.at_level(logging.INFO, logger="test.scrub"):
        logger.info("email %s failed", "someone@example.com")
    assert "someone@example.com" not in caplog.text
    assert "so***@example.com" in caplog.text
