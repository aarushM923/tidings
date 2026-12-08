"""Usage metrics for reports/metrics.md (SPEC 3, R1 and R5, and SPEC 13, Phase 6).

Definitions (also printed at the bottom of the report, so every number can be checked):

- Signups: accounts created (rows in `profiles`).
- Active: a user opened the app (any `app_events` row) or clicked a link in an email
  (`deliveries.clicked_at`).
- Weekly active users: users active in the 7 days up to the report time.
- 4-week retention, by signup week: of the users who signed up in a week (Monday to Sunday,
  New York time), the share active in the 7 days that start 28 days after that Monday.
  Only weeks whose fourth week has ended are shown.
- Push open rate: of the push messages sent in the last 28 days, the share opened from the
  notification. A merged message or one sent to two phones counts once.
- Email open and click rates: of the emails sent in the last 28 days, the share opened and
  the share with a link clicked (from Resend's webhook). Opens are overstated by mail apps
  that load images on their own (Apple Mail), so the click rate is the safer number.
- Unsubscribe rate: users who used an email unsubscribe link in the last 28 days, over the
  users sent at least one email in that time.

The functions take plain records, so the tests can check every number by hand. `load` reads
them from Postgres.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

from tidings.clock import NY, to_ny

if TYPE_CHECKING:
    import psycopg

WEEK = timedelta(days=7)
RATE_WINDOW = timedelta(days=28)


@dataclass(frozen=True)
class Sent:
    """One message sent on a channel. `message` groups the rows of a merged message."""

    message: str
    user_id: str
    sent_at: datetime
    opened: bool = False
    clicked: bool = False


@dataclass
class UsageData:
    signups: dict[str, datetime] = field(default_factory=dict)  # user id -> created at
    activity: list[tuple[str, datetime]] = field(default_factory=list)  # (user id, when)
    pushes: list[Sent] = field(default_factory=list)
    emails: list[Sent] = field(default_factory=list)
    unsubscribes: list[tuple[str, datetime]] = field(default_factory=list)


@dataclass(frozen=True)
class Cohort:
    week: datetime  # the Monday the signup week starts, midnight New York time
    size: int
    retained: int

    @property
    def rate(self) -> float:
        return self.retained / self.size


@dataclass(frozen=True)
class Rate:
    hits: int
    total: int

    @property
    def value(self) -> float | None:
        return self.hits / self.total if self.total else None


@dataclass(frozen=True)
class Metrics:
    at: datetime
    signups: int
    signups_last_week: int
    weekly_active: int
    retention: list[Cohort]
    push_open: Rate
    email_open: Rate
    email_click: Rate
    unsubscribe: Rate


def week_start(when: datetime) -> datetime:
    """Midnight on the Monday of `when`'s week, New York time (returned in UTC)."""
    ny = to_ny(when)
    monday = ny.date() - timedelta(days=ny.weekday())
    return datetime(monday.year, monday.month, monday.day, tzinfo=NY).astimezone(UTC)


def _active(data: UsageData, start: datetime, end: datetime) -> set[str]:
    return {u for u, at in data.activity if start <= at < end}


def retention(data: UsageData, now: datetime) -> list[Cohort]:
    cohorts: dict[datetime, list[str]] = defaultdict(list)
    for user, created in data.signups.items():
        cohorts[week_start(created)].append(user)
    out = []
    for week in sorted(cohorts):
        start = week + 4 * WEEK
        end = start + WEEK
        if end > now:
            continue  # its fourth week has not ended yet
        users = set(cohorts[week])
        out.append(Cohort(week, len(users), len(users & _active(data, start, end))))
    return out


def _message_rate(sent: list[Sent], now: datetime, which: str) -> Rate:
    """Share of messages sent in the last 28 days with `which` ("opened" or "clicked")."""
    by_message: dict[str, bool] = {}
    for s in sent:
        if now - RATE_WINDOW <= s.sent_at <= now:
            by_message[s.message] = by_message.get(s.message, False) or bool(getattr(s, which))
    return Rate(sum(by_message.values()), len(by_message))


def compute(data: UsageData, now: datetime) -> Metrics:
    emailed = {s.user_id for s in data.emails if now - RATE_WINDOW <= s.sent_at <= now}
    left = {u for u, at in data.unsubscribes if now - RATE_WINDOW <= at <= now}
    return Metrics(
        at=now,
        signups=len(data.signups),
        signups_last_week=sum(1 for c in data.signups.values() if now - WEEK < c <= now),
        weekly_active=len(_active(data, now - WEEK, now + timedelta(microseconds=1))),
        retention=retention(data, now),
        push_open=_message_rate(data.pushes, now, "opened"),
        email_open=_message_rate(data.emails, now, "opened"),
        email_click=_message_rate(data.emails, now, "clicked"),
        # Someone who unsubscribed in the window was emailed in it, but count them either way.
        unsubscribe=Rate(len(left), len(emailed | left)),
    )


def _pct(rate: Rate) -> str:
    v = rate.value
    return "no data yet" if v is None else f"{v * 100:.1f}% ({rate.hits} of {rate.total})"


def render(m: Metrics) -> str:
    """The Markdown report."""
    lines = [
        "# Usage metrics",
        "",
        f"Computed {to_ny(m.at):%Y-%m-%d %H:%M} New York time from logged events, by "
        "`python -m tidings metrics` (definitions at the bottom).",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Signups, all time | {m.signups} |",
        f"| Signups, last 7 days | {m.signups_last_week} |",
        f"| Weekly active users | {m.weekly_active} |",
        f"| Push open rate, last 28 days | {_pct(m.push_open)} |",
        f"| Email open rate, last 28 days | {_pct(m.email_open)} |",
        f"| Email click rate, last 28 days | {_pct(m.email_click)} |",
        f"| Unsubscribe rate, last 28 days | {_pct(m.unsubscribe)} |",
        "",
        "## 4-week retention by signup week",
        "",
    ]
    if m.retention:
        lines += ["| Signup week | Signed up | Active in week 4 | Retention |", "|---|---|---|---|"]
        lines += [
            f"| {to_ny(c.week):%Y-%m-%d} | {c.size} | {c.retained} | {c.rate * 100:.0f}% |"
            for c in m.retention
        ]
    else:
        lines.append("No signup week has reached its fourth week yet.")
    lines += ["", "## Definitions", ""]
    lines += [line.removeprefix("- ") for line in _definitions()]
    return "\n".join(lines) + "\n"


def _definitions() -> list[str]:
    doc = __doc__ or ""
    body = doc.split("Definitions (also printed at the bottom of the report, so every number can "
                     "be checked):")[1].split("The functions take")[0]  # fmt: skip
    items: list[str] = []
    for raw in body.strip().splitlines():
        if raw.startswith("- "):
            items.append(raw)
        elif items:
            items[-1] += " " + raw.strip()
    return [f"- {i.removeprefix('- ')}" for i in items]


def load(conn: psycopg.Connection[Any]) -> UsageData:
    """Read every record the metrics need (counts only; no names, emails or phones)."""
    data = UsageData()
    for user_id, created in conn.execute("select id::text, created_at from public.profiles"):
        data.signups[user_id] = created
    data.activity = [
        (u, at)
        for u, at in conn.execute(
            """
            select user_id::text, at from public.app_events
            union all
            select user_id::text, clicked_at from public.deliveries where clicked_at is not null
            """
        )
    ]
    opened = {
        m
        for (m,) in conn.execute(
            """
            select distinct props->>'message' from public.app_events
            where name = 'notification_open' and props ? 'message'
            """
        )
    }
    for channel, message, user, sent_at, opened_at, clicked_at in conn.execute(
        """
        select channel, coalesce(message_id::text, id::text), user_id::text, sent_at,
          opened_at, clicked_at
        from public.deliveries
        where status = 'sent' and sent_at is not null and channel in ('push', 'email')
        """
    ):
        if channel == "push":
            data.pushes.append(Sent(message, user, sent_at, opened=message in opened))
        else:
            data.emails.append(
                Sent(
                    message,
                    user,
                    sent_at,
                    opened=opened_at is not None,
                    clicked=clicked_at is not None,
                )
            )
    data.unsubscribes = [
        (u, at)
        for u, at in conn.execute(
            """
            select user_id::text, at from public.consents
            where kind = 'email' and not granted and source = 'unsubscribe_link'
            """
        )
    ]
    return data
