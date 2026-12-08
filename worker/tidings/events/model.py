"""The shape of an event before it is stored (SPEC 7, `events` table).

The app shows `sources` as links and `numbers` as a small table ("the numbers behind it",
SPEC 12.2), so both are stored inside `payload` exactly as the app reads them. `extra` holds
raw values other code needs later (for example the day's largest move).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

EventKind = str  # one of the kinds in the events table's check constraint


@dataclass(frozen=True)
class Source:
    name: str  # shown to the user, like "SEC EDGAR" or "Reuters"
    url: str


@dataclass
class EventDraft:
    symbol: str
    kind: EventKind
    tier: int  # 1 alerts right away, 2 waits for the digest, 3 is app only (SPEC 9)
    occurred_at: datetime
    title: str
    summary: str
    dedupe_key: str  # the same event is never stored twice
    sources: list[Source] = field(default_factory=list)
    numbers: list[tuple[str, str]] = field(default_factory=list)  # (label, value)
    extra: dict[str, Any] = field(default_factory=dict)
    llm_meta: dict[str, Any] | None = None

    def payload(self) -> dict[str, Any]:
        return {
            "sources": [{"name": s.name, "url": s.url} for s in self.sources],
            "numbers": [{"label": label, "value": value} for label, value in self.numbers],
            **self.extra,
        }

    def source_urls(self) -> list[str]:
        return [s.url for s in self.sources if s.url]
