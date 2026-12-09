// Small calculations on quotes and events, shared by the screens and tested on their own.
import type { MarketEvent, Quote } from '@/types';

// Day change as a fraction: close 345.87 against 368.70 -> -0.0619...
export function dayChange(q: Pick<Quote, 'close' | 'prevClose'>): number {
  return q.close / q.prevClose - 1;
}

export type SortMode = 'move' | 'az';

// Watchlist order: biggest move first (by size, up or down), or A to Z by ticker.
// Symbols with no quote go last in "move" order.
// Watchlist stocks with no price stored, which the server should fill (stock-added).
export function symbolsToFill(watchlist: string[], quotes: Record<string, Quote | undefined>): string[] {
  return watchlist.filter((s) => !quotes[s]);
}

export function sortSymbols(symbols: string[], quotes: Record<string, Quote | undefined>, mode: SortMode): string[] {
  const copy = [...symbols];
  if (mode === 'az') return copy.sort((a, b) => a.localeCompare(b));
  const size = (s: string) => {
    const q = quotes[s];
    return q ? Math.abs(dayChange(q)) : -1;
  };
  return copy.sort((a, b) => size(b) - size(a) || a.localeCompare(b));
}

// Newest first.
export function newestFirst(events: MarketEvent[]): MarketEvent[] {
  return [...events].sort((a, b) => b.occurredAt.getTime() - a.occurredAt.getTime());
}

export function latestFor(symbol: string, events: MarketEvent[]): MarketEvent | undefined {
  return newestFirst(events.filter((e) => e.symbol === symbol))[0];
}

// Group events under day headings, keeping order. `heading` turns a date into a label.
export function groupByDay(events: MarketEvent[], heading: (d: Date) => string): { title: string; data: MarketEvent[] }[] {
  const groups: { title: string; data: MarketEvent[] }[] = [];
  for (const e of newestFirst(events)) {
    const title = heading(e.occurredAt);
    const last = groups[groups.length - 1];
    if (last && last.title === title) last.data.push(e);
    else groups.push({ title, data: [e] });
  }
  return groups;
}

// The last `days` calendar days of a daily history (for the 1M chart).
export function lastDays<T extends { date: string }>(history: T[], days: number, until: string): T[] {
  const end = new Date(`${until}T00:00:00Z`).getTime();
  const start = end - days * 86_400_000;
  return history.filter((h) => new Date(`${h.date}T00:00:00Z`).getTime() > start);
}

// The lead story for the Updates tab: the newest important (tier 1) event that passes
// `isToday`. Undefined when nothing important happened today.
export function pickLead(events: MarketEvent[], isToday: (d: Date) => boolean): MarketEvent | undefined {
  return newestFirst(events).find((e) => e.tier === 1 && isToday(e.occurredAt));
}
