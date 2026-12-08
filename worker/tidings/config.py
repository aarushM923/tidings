"""Settings for the worker, read from environment variables (or a .env file in development).

Every name here also appears in .env.example. Missing keys are allowed at load time so the
worker can run with fakes; code that needs a key calls `settings.require(...)`.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel

# The app's working name. Change it here and in app/src/config.ts.
APP_NAME = "Tidings"

# All schedule decisions are made in New York time, whatever the server's clock says.
MARKET_TZ = "America/New_York"

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "worker" / "data"


class Settings(BaseModel):
    database_url: str | None = None
    supabase_url: str | None = None
    supabase_service_role_key: str | None = None

    finnhub_api_key: str | None = None
    sec_contact_email: str | None = None
    tiingo_api_key: str | None = None
    fred_api_key: str | None = None

    anthropic_api_key: str | None = None
    llm_model: str | None = None

    resend_api_key: str | None = None
    resend_webhook_secret: str | None = None
    email_domain: str | None = None
    support_email: str | None = None

    twilio_account_sid: str | None = None
    twilio_auth_token: str | None = None
    twilio_from_number: str | None = None
    twilio_verify_service_sid: str | None = None

    expo_access_token: str | None = None
    unsubscribe_signing_secret: str | None = None

    # "console" prints messages instead of sending them. Real sends need "live".
    delivery_mode: Literal["console", "live"] = "console"
    # User ids allowed to receive real messages before launch.
    delivery_allowlist: tuple[str, ...] = ()
    # Texts stay on the console until the toll-free number is verified (gate H3).
    sms_live: bool = False

    def require(self, name: str) -> str:
        """Return a setting that must be present, or fail with a message naming it."""
        value = getattr(self, name)
        if not value:
            raise RuntimeError(f"{name.upper()} is not set. Add it to .env (see .env.example).")
        return str(value)


def _env(name: str) -> str | None:
    # Treat empty strings in .env the same as missing.
    value = os.environ.get(name, "").strip()
    return value or None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load settings once per process."""
    load_dotenv(REPO_ROOT / ".env")
    allowlist = _env("DELIVERY_ALLOWLIST") or ""
    mode = _env("DELIVERY_MODE") or "console"
    if mode not in ("console", "live"):
        raise RuntimeError("DELIVERY_MODE must be console or live.")
    return Settings(
        database_url=_env("DATABASE_URL"),
        supabase_url=_env("SUPABASE_URL"),
        supabase_service_role_key=_env("SUPABASE_SERVICE_ROLE_KEY"),
        finnhub_api_key=_env("FINNHUB_API_KEY"),
        sec_contact_email=_env("SEC_CONTACT_EMAIL"),
        tiingo_api_key=_env("TIINGO_API_KEY"),
        fred_api_key=_env("FRED_API_KEY"),
        anthropic_api_key=_env("ANTHROPIC_API_KEY"),
        llm_model=_env("LLM_MODEL"),
        resend_api_key=_env("RESEND_API_KEY"),
        resend_webhook_secret=_env("RESEND_WEBHOOK_SECRET"),
        email_domain=_env("EMAIL_DOMAIN"),
        support_email=_env("SUPPORT_EMAIL"),
        twilio_account_sid=_env("TWILIO_ACCOUNT_SID"),
        twilio_auth_token=_env("TWILIO_AUTH_TOKEN"),
        twilio_from_number=_env("TWILIO_FROM_NUMBER"),
        twilio_verify_service_sid=_env("TWILIO_VERIFY_SERVICE_SID"),
        expo_access_token=_env("EXPO_ACCESS_TOKEN"),
        unsubscribe_signing_secret=_env("UNSUBSCRIBE_SIGNING_SECRET"),
        delivery_mode=mode,  # checked to be console or live just above
        delivery_allowlist=tuple(x.strip() for x in allowlist.split(",") if x.strip()),
        sms_live=(_env("SMS_LIVE") or "").lower() == "true",
    )
