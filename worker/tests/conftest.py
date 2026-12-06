"""Shared test setup.

Tests must never call a real outside service (Finnhub, SEC, Tiingo, FRED, the LLM, Resend,
Twilio, Expo). This fixture makes any attempt to open a network connection fail loudly, so a
missing fake shows up as a test failure instead of a silent live call.
"""

from __future__ import annotations

import socket
from collections.abc import Iterator
from typing import Any

import pytest


class NetworkBlockedError(RuntimeError):
    pass


@pytest.fixture(autouse=True)
def _block_network(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> Iterator[None]:
    # Integration tests talk to the local Supabase database on 127.0.0.1, which is allowed.
    allow_local = request.node.get_closest_marker("integration") is not None
    real_connect = socket.socket.connect

    def guarded_connect(self: socket.socket, address: Any) -> Any:
        host = address[0] if isinstance(address, tuple) else str(address)
        if allow_local and host in ("127.0.0.1", "::1", "localhost"):
            return real_connect(self, address)
        raise NetworkBlockedError(f"Test tried to open a network connection to {host!r}")

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    yield
