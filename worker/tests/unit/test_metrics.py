"""Usage metrics on a small made-up set, every expected number worked out by hand below."""

from __future__ import annotations

from datetime import UTC, datetime

from tidings.metrics import Rate, Sent, UsageData, compute, render, week_start


def utc(year: int, month: int, day: int, hour: int = 0) -> datetime:
    return datetime(year, month, day, hour, tzinfo=UTC)


# Monday 2027-01-18, 8:00 in New York.
NOW = utc(2027, 1, 18, 13)


def sample() -> UsageData:
    return UsageData(
        signups={
            "a": utc(2026, 12, 7, 15),  # Monday Dec 7, 10:00 New York: week of Dec 7
            "b": utc(2026, 12, 13, 4),  # Saturday Dec 12, 23:00 New York: still week of Dec 7
            "c": utc(2026, 12, 14, 6),  # Monday Dec 14, 1:00 New York: week of Dec 14
            "d": utc(2027, 1, 15, 12),  # last week: its fourth week is still ahead
        },
        activity=[
            ("a", utc(2027, 1, 5)),  # inside week 4 of the Dec 7 group (Jan 4 to Jan 11)
            ("b", utc(2027, 1, 11, 6)),  # 1:00 Jan 11 New York: just after that week ends
            ("c", utc(2027, 1, 12)),  # inside week 4 of the Dec 14 group, and this week
            ("d", utc(2027, 1, 17)),  # this week
        ],
        pushes=[
            Sent("m0", "a", utc(2026, 12, 1), opened=True),  # older than 28 days
            Sent("m1", "a", utc(2027, 1, 10), opened=True),  # merged: two rows, one message
            Sent("m1", "a", utc(2027, 1, 10), opened=True),
            Sent("m2", "c", utc(2027, 1, 12)),
            Sent("m3", "d", utc(2027, 1, 17), opened=True),
        ],
        emails=[
            Sent("e1", "a", utc(2027, 1, 5), opened=True, clicked=True),
            Sent("e2", "b", utc(2027, 1, 6), opened=True),
            Sent("e3", "c", utc(2027, 1, 7)),
            Sent("e4", "c", utc(2027, 1, 14)),
        ],
        unsubscribes=[("b", utc(2027, 1, 8)), ("a", utc(2026, 12, 1))],
    )


def test_week_starts_on_monday_midnight_new_york() -> None:
    assert week_start(utc(2026, 12, 13, 4)) == utc(2026, 12, 7, 5)  # EST: midnight is 5:00 UTC
    # Summer time started Sunday 2026-03-08: that Monday's midnight is 4:00 UTC.
    assert week_start(utc(2026, 3, 11, 12)) == utc(2026, 3, 9, 4)
    # Winter time started Sunday 2026-11-01.
    assert week_start(utc(2026, 11, 4, 12)) == utc(2026, 11, 2, 5)


def test_metrics_match_the_hand_count() -> None:
    m = compute(sample(), NOW)
    assert m.signups == 4
    assert m.signups_last_week == 1  # only d
    assert m.weekly_active == 2  # c and d; b's visit was 7 hours too early
    # Dec 7 group: a and b signed up, only a came back in week 4 -> 1 of 2.
    # Dec 14 group: c, back in week 4 -> 1 of 1. The Jan 11 group is not shown yet.
    assert [(c.week, c.size, c.retained) for c in m.retention] == [
        (utc(2026, 12, 7, 5), 2, 1),
        (utc(2026, 12, 14, 5), 1, 1),
    ]
    assert m.push_open == Rate(2, 3)  # m1 and m3 of m1, m2, m3
    assert m.email_open == Rate(2, 4)
    assert m.email_click == Rate(1, 4)
    assert m.unsubscribe == Rate(1, 3)  # b, of a, b and c who were emailed


def test_report_shows_the_numbers_and_definitions() -> None:
    text = render(compute(sample(), NOW))
    assert "| Weekly active users | 2 |" in text
    assert "| Push open rate, last 28 days | 66.7% (2 of 3) |" in text
    assert "| Email click rate, last 28 days | 25.0% (1 of 4) |" in text
    assert "| Unsubscribe rate, last 28 days | 33.3% (1 of 3) |" in text
    assert "| 2026-12-07 | 2 | 1 | 50% |" in text
    assert "| 2026-12-14 | 1 | 1 | 100% |" in text
    assert "Weekly active users: users active in the 7 days up to the report time." in text


def test_an_empty_database_gives_a_readable_report() -> None:
    text = render(compute(UsageData(), NOW))
    assert "| Signups, all time | 0 |" in text
    assert "| Push open rate, last 28 days | no data yet |" in text
    assert "No signup week has reached its fourth week yet." in text
