"""Turning alerts into the words and HTML each channel sends (SPEC 10.3 to 10.5).

Emails follow the design system (SPEC 12.3): paper background, serif headings, a simple
table layout, no images, and one link. The footer has "Change what you get" and
"Unsubscribe". Every email also has a plain-text part.

Links: email apps do not open `tidings://` links, so email links go through the `open`
Edge Function, which redirects to the app. Unsubscribe links carry a signature so nobody
can unsubscribe someone else (`sign` here and in supabase/functions/unsubscribe must agree).
"""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from html import escape
from typing import Literal
from urllib.parse import urlencode

from tidings.config import APP_NAME
from tidings.delivery.model import Alert, AlertEvent, Channel, Message
from tidings.delivery.rules import headline, merged_body, short_label, sms_text
from tidings.events.fmt import MINUS

UnsubscribeKind = Literal["instant", "digest", "weekly", "all"]

# Design system colors (SPEC 12.3, light).
PAPER, INK, MUTED, RULE, ACCENT = "#FAF8F3", "#1B1B1A", "#5F5E5A", "#E3DFD6", "#1F3A5F"
UP, DOWN = "#0B6E3A", "#B3261E"
SERIF = "'Source Serif 4', Georgia, 'Times New Roman', serif"
SANS = "'IBM Plex Sans', 'Helvetica Neue', Helvetica, Arial, sans-serif"


def sign(secret: str, user_id: str, kind: str) -> str:
    """HMAC-SHA256 of "user_id:kind", first 32 hex characters."""
    mac = hmac.new(secret.encode(), f"{user_id}:{kind}".encode(), hashlib.sha256)
    return mac.hexdigest()[:32]


@dataclass(frozen=True)
class Links:
    """Where links lead. `base` is SUPABASE_URL; without it links open the app directly."""

    base: str | None = None
    secret: str | None = None

    def app(self, path: str) -> str:
        """A link into the app, like event/<id>, updates or settings."""
        return f"{APP_NAME.lower()}://{path}"

    def web(self, path: str) -> str:
        """The same link, for emails."""
        if not self.base:
            return self.app(path)
        return f"{self.base.rstrip('/')}/functions/v1/open?{urlencode({'to': path})}"

    def unsubscribe(self, user_id: str, kind: UnsubscribeKind) -> str | None:
        if not (self.base and self.secret):
            return None
        query = urlencode({"u": user_id, "k": kind, "s": sign(self.secret, user_id, kind)})
        return f"{self.base.rstrip('/')}/functions/v1/unsubscribe?{query}"


def unique(alerts: tuple[Alert, ...]) -> tuple[Alert, ...]:
    """One alert per event, keeping the highest level. A move held at 3% and again at 6%
    in quiet hours is told once, with today's latest numbers."""
    best: dict[str, Alert] = {}
    for a in alerts:
        if a.event.id not in best or abs(a.level) > abs(best[a.event.id].level):
            best[a.event.id] = a
    return tuple(sorted(best.values(), key=lambda a: a.event.occurred_at))


def _path(alerts: tuple[Alert, ...]) -> str:
    return f"event/{alerts[0].event.id}" if len(alerts) == 1 else "updates"


def subject(alerts: tuple[Alert, ...]) -> str:
    """ "AAPL down 6.2%", or "AAPL down 6.2%, MSFT 8-K and NVDA earnings beat"."""
    if len(alerts) == 1:
        return headline(alerts[0].event)
    labels = [short_label(a.event) for a in alerts]
    return ", ".join(labels[:-1]) + " and " + labels[-1]


def reason(e: AlertEvent) -> str:
    """The one-line reason under a push title."""
    return e.summary.strip() or e.title


def alert_message(
    channel: Channel, alerts: tuple[Alert, ...], user_id: str, links: Links
) -> Message:
    """The message for one or more tier 1 alerts on one channel."""
    alerts = unique(alerts)
    if channel == "sms":
        return Message("sms", "", sms_text(alerts), links.app(_path(alerts)), alerts=alerts)
    if channel == "push":
        if len(alerts) == 1:
            e = alerts[0].event
            return Message("push", headline(e), reason(e), links.app(_path(alerts)), alerts=alerts)
        title = f"{len(alerts)} updates"
        return Message("push", title, merged_body(alerts), links.app("updates"), alerts=alerts)
    unsubscribe = links.unsubscribe(user_id, "instant")
    text, html = alert_email(alerts, links, unsubscribe)
    return Message(
        "email",
        subject(alerts),
        text,
        links.web(_path(alerts)),
        html=html,
        alerts=alerts,
        unsubscribe_url=unsubscribe,
    )


# ---------------------------------------------------------------------------------------
# Email layout, shared with the digest and the weekly summary
# ---------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Block:
    """One section of an email: a serif heading, an optional line under it, then lines."""

    heading: str
    sub: str = ""
    sub_color: str = MUTED
    lines: tuple[tuple[str, str | None], ...] = ()  # (text, source link or None)
    numbers: tuple[tuple[str, str], ...] = ()  # (label, value)


def change_color(value: str) -> str:
    """Green for a +, red for a minus sign, so color always sits next to a sign."""
    if value.startswith("+"):
        return UP
    if value.startswith((MINUS, "-")):
        return DOWN
    return MUTED


def render(
    title: str,
    blocks: list[Block],
    link: tuple[str, str],
    links: Links,
    unsubscribe: str | None,
    intro: str = "",
) -> tuple[str, str]:
    """(plain text, HTML) for an email. `link` is the one link: (words, url)."""
    text_parts = [title, ""]
    if intro:
        text_parts += [intro, ""]
    html_blocks: list[str] = []
    for b in blocks:
        text_parts.append(b.heading)
        if b.sub:
            text_parts.append(b.sub)
        for line, url in b.lines:
            text_parts.append(f"- {line}" + (f" ({url})" if url else ""))
        for label, value in b.numbers:
            text_parts.append(f"  {label} {value}")
        text_parts.append("")
        html_blocks.append(_block_html(b))
    settings_url = links.web("settings")
    text_parts += [f"{link[0]}: {link[1]}", "", f"Change what you get: {settings_url}"]
    if unsubscribe:
        text_parts.append(f"Unsubscribe: {unsubscribe}")

    footer = f'<a href="{escape(settings_url)}" style="color:{MUTED};">Change what you get</a>'
    if unsubscribe:
        footer += (
            f' &middot; <a href="{escape(unsubscribe)}" style="color:{MUTED};">Unsubscribe</a>'
        )
    intro_html = (
        f'<p style="margin:0 0 16px;font:15px/1.5 {SANS};color:{MUTED};">{escape(intro)}</p>'
        if intro
        else ""
    )
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light"><title>{escape(title)}</title></head>
<body style="margin:0;padding:0;background:{PAPER};">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{PAPER};">
<tr><td align="center" style="padding:24px 16px;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;">
<tr><td style="padding:0 0 4px;font:13px/1.4 {SANS};color:{MUTED};">{APP_NAME}</td></tr>
<tr><td style="padding:0 0 16px;border-bottom:1px solid {RULE};">
<h1 style="margin:0;font:600 26px/1.25 {SERIF};color:{INK};">{escape(title)}</h1></td></tr>
<tr><td style="padding:16px 0 0;">{intro_html}{"".join(html_blocks)}</td></tr>
<tr><td style="padding:8px 0 24px;font:17px/1.5 {SANS};">
<a href="{escape(link[1])}" style="color:{ACCENT};">{escape(link[0])}</a></td></tr>
<tr><td style="padding:16px 0 0;border-top:1px solid {RULE};font:13px/1.5 {SANS};color:{MUTED};">
{footer}</td></tr>
</table></td></tr></table></body></html>
"""
    return "\n".join(text_parts).rstrip() + "\n", html


def _block_html(b: Block) -> str:
    sub = (
        f'<p style="margin:2px 0 8px;font:15px/1.5 {SANS};color:{b.sub_color};">{escape(b.sub)}</p>'
        if b.sub
        else ""
    )
    lines = "".join(
        f'<p style="margin:0 0 8px;font:17px/1.5 {SANS};color:{INK};">{escape(line)}'
        + (
            f' <a href="{escape(url)}" style="color:{MUTED};font-size:15px;">Source</a>'
            if url
            else ""
        )
        + "</p>"
        for line, url in b.lines
    )
    rows = "".join(
        f'<tr><td style="padding:4px 0;font:15px/1.4 {SANS};color:{MUTED};">{escape(label)}</td>'
        f'<td align="right" style="padding:4px 0;font:15px/1.4 {SANS};color:{INK};'
        f'font-variant-numeric:tabular-nums;">{escape(value)}</td></tr>'
        for label, value in b.numbers
    )
    table = (
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{rows}</table>'
        if rows
        else ""
    )
    return (
        f'<div style="padding:0 0 16px;margin:0 0 16px;border-bottom:1px solid {RULE};">'
        f'<h2 style="margin:0;font:600 20px/1.3 {SERIF};color:{INK};">{escape(b.heading)}</h2>'
        f"{sub}{lines}{table}</div>"
    )


def _numbers(e: AlertEvent) -> tuple[tuple[str, str], ...]:
    raw = e.payload.get("numbers") or []
    return tuple((str(n.get("label", "")), str(n.get("value", ""))) for n in raw)


def _first_source(e: AlertEvent) -> str | None:
    sources = e.payload.get("sources") or []
    return str(sources[0].get("url")) if sources and sources[0].get("url") else None


def alert_email(
    alerts: tuple[Alert, ...], links: Links, unsubscribe: str | None
) -> tuple[str, str]:
    blocks = [
        Block(
            heading=f"{a.event.name} ({a.event.symbol})" if a.event.name else a.event.symbol,
            sub=headline(a.event),
            sub_color=change_color(_signed(a.event)),
            lines=((reason(a.event), _first_source(a.event)),),
            numbers=_numbers(a.event),
        )
        for a in alerts
    ]
    link = ("Open in " + APP_NAME, links.web(_path(alerts)))
    return render(subject(alerts), blocks, link, links, unsubscribe)


def _signed(e: AlertEvent) -> str:
    """A sign for coloring the line under the heading: only price moves get one."""
    if e.kind != "price_move":
        return ""
    return "+" if not str(e.payload.get("change", "0")).startswith("-") else "-"
