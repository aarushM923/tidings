"""Masking helpers so logs never show a user's full email, phone number or name.

The repo is public and GitHub Actions logs are public too, so anything printed must be safe.
"""

from __future__ import annotations

import logging
import re

_EMAIL_RE = re.compile(r"([A-Za-z0-9._%+-]+)@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")
# An E.164 phone number: a plus sign and 8 to 15 digits.
_PHONE_RE = re.compile(r"\+\d{8,15}")


def mask_email(email: str) -> str:
    """Keep the first two characters of the local part and the domain.

    mask_email("aarush@gmail.com") == "aa***@gmail.com"
    """
    local, _, domain = email.partition("@")
    if not domain:
        return "***"
    return f"{local[:2]}***@{domain}"


def mask_phone(phone: str) -> str:
    """Keep only the last two digits. mask_phone("+14155550123") == "+*********23"."""
    digits = phone.lstrip("+")
    if len(digits) <= 2:
        return "+**"
    return "+" + "*" * (len(digits) - 2) + digits[-2:]


def mask_name(name: str) -> str:
    """Keep the first letter of each word. mask_name("Jane Doe") == "J*** D***"."""
    return " ".join(f"{part[0]}***" for part in name.split() if part) or "***"


def scrub(text: str) -> str:
    """Mask every email address and phone number found anywhere in a string."""
    text = _EMAIL_RE.sub(lambda m: mask_email(m.group(0)), text)
    return _PHONE_RE.sub(lambda m: mask_phone(m.group(0)), text)


class ScrubFilter(logging.Filter):
    """Logging filter that masks emails and phones in every log message, as a safety net."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = scrub(record.getMessage())
        record.args = None
        return True


def setup_logging(level: int = logging.INFO) -> None:
    """Configure root logging once, with the scrub filter on the handler."""
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    handler.addFilter(ScrubFilter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
