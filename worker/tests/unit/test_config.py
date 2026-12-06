"""Settings loading: empty values count as missing, and required keys fail with a clear message."""

from __future__ import annotations

import pytest

from tidings import config


@pytest.fixture(autouse=True)
def _fresh_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    # Do not read the developer's real .env during tests.
    monkeypatch.setattr(config, "load_dotenv", lambda *_a, **_k: False)
    config.get_settings.cache_clear()


def test_empty_value_counts_as_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FINNHUB_API_KEY", "   ")
    settings = config.get_settings()
    assert settings.finnhub_api_key is None
    with pytest.raises(RuntimeError, match="FINNHUB_API_KEY is not set"):
        settings.require("finnhub_api_key")


def test_delivery_defaults_to_console(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DELIVERY_MODE", raising=False)
    assert config.get_settings().delivery_mode == "console"


def test_bad_delivery_mode_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DELIVERY_MODE", "yolo")
    with pytest.raises(RuntimeError, match="DELIVERY_MODE"):
        config.get_settings()


def test_allowlist_is_split_and_trimmed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DELIVERY_ALLOWLIST", " a , b,,c ")
    assert config.get_settings().delivery_allowlist == ("a", "b", "c")


def test_app_name_is_one_constant() -> None:
    assert config.APP_NAME == "Tidings"
