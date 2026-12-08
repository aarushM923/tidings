"""Senders and message wording. The network is a fake (httpx.MockTransport)."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import httpx

from tidings.config import Settings
from tidings.delivery.messages import Links, alert_message, sign, subject
from tidings.delivery.model import Alert, AlertEvent, Message, Recipient
from tidings.delivery.senders import (
    ConsoleSender,
    ExpoPush,
    ResendEmail,
    TwilioText,
    make_senders,
    parse_push_tickets,
)

AT = datetime(2026, 12, 8, 17, 0, tzinfo=UTC)
ME = Recipient("u1-0000-aaaa", "owner@example.com", phone="+14155550123",
               push_tokens=("ExponentPushToken[a]", "ExponentPushToken[b]"))  # fmt: skip
MOVE = AlertEvent(
    "e1", "AAPL", "price_move", 1, "Down 6.2% to $345.87", "iPhone forecast cut.", AT,
    {"change": "-0.0619", "numbers": [{"label": "Price", "value": "$345.87"}],
     "sources": [{"name": "Reuters", "url": "https://example.com/a"}]},
    name="Apple",
)  # fmt: skip
FILING = AlertEvent("e2", "MSFT", "filing_8k", 1, "Change involving the CFO", "", AT)


def client(handler: httpx.MockTransport) -> httpx.Client:
    return httpx.Client(transport=handler)


# --- signatures: the Edge Function computes the same value -------------------------------
def test_unsubscribe_signature_is_stable() -> None:
    # Hand-checked with: printf 'u1:digest' | openssl dgst -sha256 -hmac secret
    # (the first 32 of its 64 hex characters). The Edge Function test uses the same value.
    assert sign("secret", "u1", "digest") == "c9ccc82dd36bbe144336d9267a7f74e7"
    assert sign("secret", "u1", "digest") != sign("secret", "u2", "digest")


def test_links() -> None:
    plain = Links()
    assert plain.web("event/e1") == "tidings://event/e1"
    assert plain.unsubscribe("u1", "all") is None
    links = Links("https://x.supabase.co/", "secret")
    assert links.web("event/e1") == "https://x.supabase.co/functions/v1/open?to=event%2Fe1"
    url = links.unsubscribe("u1", "weekly")
    assert url is not None
    assert url.startswith("https://x.supabase.co/functions/v1/unsubscribe?u=u1&k=weekly&s=")


# --- wording ----------------------------------------------------------------------------
def test_push_for_one_alert() -> None:
    m = alert_message("push", (Alert(MOVE, -2),), "u1", Links())
    assert (m.title, m.body, m.url) == (
        "AAPL down 6.2%",
        "iPhone forecast cut.",
        "tidings://event/e1",
    )


def test_a_filing_with_no_summary_uses_its_title() -> None:
    m = alert_message("push", (Alert(FILING),), "u1", Links())
    assert (m.title, m.body) == ("MSFT change involving the CFO", "Change involving the CFO")


def test_email_subjects() -> None:
    assert subject((Alert(MOVE),)) == "AAPL down 6.2%"
    three = (Alert(MOVE), Alert(FILING), Alert(AlertEvent("e3", "NVDA", "earnings_result", 1,
             "Beat the EPS estimate by 8%", "", AT)))  # fmt: skip
    assert subject(three) == "AAPL down 6.2%, MSFT 8-K and NVDA earnings beat"


def test_alert_email_has_text_html_one_link_and_unsubscribe() -> None:
    links = Links("https://x.supabase.co", "secret")
    m = alert_message("email", (Alert(MOVE, -2),), "u1", links)
    assert m.title == "AAPL down 6.2%"
    assert m.unsubscribe_url and "k=instant" in m.unsubscribe_url
    assert "Apple (AAPL)" in m.body and "iPhone forecast cut." in m.body
    assert "Price $345.87" in m.body
    assert m.html is not None
    assert m.html.count("Open in Tidings") == 1
    assert "Unsubscribe" in m.html and "Change what you get" in m.html
    assert "#B3261E" in m.html  # the fall is red, next to its minus sign
    assert "<img" not in m.html
    for banned in ("!", "—"):
        assert banned not in m.body


def test_email_escapes_html_in_event_text() -> None:
    e = AlertEvent("e9", "X", "filing_8k", 1, "A <b>bold</b> title", "Tom & Jerry", AT)
    m = alert_message("email", (Alert(e),), "u1", Links())
    assert m.html is not None
    assert "<b>bold</b>" not in m.html and "Tom &amp; Jerry" in m.html


# --- Expo -------------------------------------------------------------------------------
def test_expo_send_parses_tickets_and_gone_devices() -> None:
    seen: list[object] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        assert request.headers["Authorization"] == "Bearer tok"
        return httpx.Response(200, json={"data": [
            {"status": "ok", "id": "t-a"},
            {"status": "error", "message": "gone", "details": {"error": "DeviceNotRegistered"}},
        ]})  # fmt: skip

    push = ExpoPush(client(httpx.MockTransport(handle)), "tok")
    result = push.send(ME, Message("push", "AAPL down 6.2%", "Why", "tidings://event/e1"))
    assert result.ok and result.provider_id == "t-a"
    assert result.tickets == (("t-a", "ExponentPushToken[a]"),)
    assert result.invalid_tokens == ("ExponentPushToken[b]",)
    body = seen[0]
    assert isinstance(body, list) and body[0]["data"] == {
        "url": "tidings://event/e1",
        "message": None,
    }


def test_expo_all_failed() -> None:
    result = parse_push_tickets(["x"], {"data": [{"status": "error", "details": {}}]})
    assert not result.ok and result.error == "error"


def test_expo_receipts() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        assert json.loads(request.content) == {"ids": ["t1", "t2"]}
        return httpx.Response(200, json={"data": {
            "t1": {"status": "ok"},
            "t2": {"status": "error", "details": {"error": "DeviceNotRegistered"}},
        }})  # fmt: skip

    push = ExpoPush(client(httpx.MockTransport(handle)))
    assert push.receipts(["t1", "t2"]) == {"t1": None, "t2": "DeviceNotRegistered"}


def test_expo_server_error_is_a_failed_send_without_the_address() -> None:
    push = ExpoPush(client(httpx.MockTransport(lambda r: httpx.Response(503))))
    result = push.send(ME, Message("push", "t", "b", "u"))
    assert (result.ok, result.error) == (False, "HTTP 503")


# --- Resend and Twilio -------------------------------------------------------------------
def test_resend_sends_both_parts_and_the_unsubscribe_headers() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["from"] == "Tidings <updates@example.org>"
        assert body["to"] == ["owner@example.com"]
        assert body["text"] == "plain" and body["html"] == "<p>html</p>"
        assert body["headers"]["List-Unsubscribe"] == "<https://u>"
        assert body["headers"]["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
        return httpx.Response(200, json={"id": "re_1"})

    email = ResendEmail(client(httpx.MockTransport(handle)), "key", "example.org")
    m = Message("email", "Subject", "plain", "u", html="<p>html</p>", unsubscribe_url="https://u")
    assert email.send(ME, m).provider_id == "re_1"


def test_twilio_sends_the_body() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/2010-04-01/Accounts/AC1/Messages.json"
        form = dict(x.split("=", 1) for x in request.content.decode().split("&"))
        assert form["From"] == "%2B18554634568" and form["Body"].startswith("Tidings")
        return httpx.Response(201, json={"sid": "SM1"})

    text = TwilioText(client(httpx.MockTransport(handle)), "AC1", "tok", "+18554634568")
    assert text.send(ME, Message("sms", "", "Tidings: hi", "u")).provider_id == "SM1"


# --- the safety switch ------------------------------------------------------------------
def test_console_mode_never_uses_a_provider() -> None:
    s = make_senders(Settings(resend_api_key="k", email_domain="d.org"), httpx.Client())
    assert s.live == {}
    assert isinstance(s.for_user("email", "anyone"), ConsoleSender)


def test_live_mode_only_for_the_allowlist_and_texts_need_sms_live() -> None:
    settings = Settings(
        delivery_mode="live", delivery_allowlist=("owner",), resend_api_key="k",
        email_domain="d.org", twilio_account_sid="AC", twilio_auth_token="t",
        twilio_from_number="+18554634568",
    )  # fmt: skip
    s = make_senders(settings, httpx.Client())
    assert sorted(s.live) == ["email", "push"]  # no sms until SMS_LIVE=true
    assert isinstance(s.for_user("email", "owner"), ResendEmail)
    assert isinstance(s.for_user("email", "someone-else"), ConsoleSender)
    s2 = make_senders(settings.model_copy(update={"sms_live": True}), httpx.Client())
    assert "sms" in s2.live
