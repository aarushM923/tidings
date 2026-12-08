// The points behind the Company chart for each range, and which events sit on which point.
// Kept apart from the drawing so it can be tested with hand-checked values.
//
// 1D and 1W use the prices the worker records every 15 minutes (quotes_intraday).
// 1M and 1Y use daily closes (quotes_daily). When there are not enough intraday prices yet
// (a new stock, or before the first tick of the day), 1W falls back to daily closes.
import { DEFAULT_TZ, formatDate, formatTime } from '@/lib/format';
import { lastDays } from '@/lib/market';
import type { IntradayPoint, MarketEvent, Quote } from '@/types';

export type Range = '1D' | '1W' | '1M' | '1Y';
export const RANGES: readonly Range[] = ['1D', '1W', '1M', '1Y'];

export type ChartPoint = { at: Date; value: number; label: string };

export type RangeData = {
  points: ChartPoint[];
  base: number; // what the change is measured from: the previous close for 1D, else the first point
  period: string; // "today", "past week", "since Nov 7"
  intraday: boolean; // points are 15-minute prices, not daily closes
};

const DAY_MS = 24 * 60 * 60 * 1000;

// The New York calendar date of a moment, as "2026-12-08".
export function nyDate(d: Date, tz = DEFAULT_TZ): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit' }).format(d);
}

// A daily close is drawn at noon UTC on its date, so it falls on the same New York day.
function closeAt(date: string): Date {
  return new Date(`${date}T12:00:00Z`);
}

function dailyPoints(quote: Quote, days: number, now: Date): ChartPoint[] {
  const today = quote.history[quote.history.length - 1]?.date ?? '';
  const rows = days > 0 ? lastDays(quote.history, days, today) : quote.history;
  return rows.map((h) => ({ at: closeAt(h.date), value: h.close, label: formatDate(closeAt(h.date), now) }));
}

export function buildRange(range: Range, quote: Quote, intraday: IntradayPoint[], now: Date): RangeData {
  const sorted = [...intraday].sort((a, b) => a.at.getTime() - b.at.getTime());
  if (range === '1D') {
    // The latest trading day in the data, which on a weekend is Friday.
    const last = sorted[sorted.length - 1];
    const day = last ? nyDate(last.at) : '';
    const points = sorted
      .filter((p) => nyDate(p.at) === day)
      .map((p) => ({ at: p.at, value: p.price, label: formatTime(p.at) }));
    return { points, base: quote.prevClose, period: 'today', intraday: true };
  }
  if (range === '1W') {
    const since = (sorted[sorted.length - 1]?.at.getTime() ?? 0) - 7 * DAY_MS;
    const week = sorted.filter((p) => p.at.getTime() > since);
    // Use intraday prices only when they cover more than one day; otherwise daily closes.
    const days = new Set(week.map((p) => nyDate(p.at)));
    const points =
      days.size > 1
        ? week.map((p) => ({ at: p.at, value: p.price, label: `${formatDate(p.at, now)}, ${formatTime(p.at)}` }))
        : dailyPoints(quote, 8, now);
    return { points, base: points[0]?.value ?? quote.close, period: 'past week', intraday: days.size > 1 };
  }
  const want = range === '1M' ? 31 : 366;
  const points = dailyPoints(quote, range === '1M' ? 31 : 0, now);
  const first = points[0];
  // A year of closes is only there after the backfill; until then say how far back it goes.
  const covers = first ? (points[points.length - 1]!.at.getTime() - first.at.getTime()) / DAY_MS : 0;
  const period =
    first && covers < want * 0.9 ? `since ${formatDate(first.at, now)}` : range === '1M' ? 'past month' : 'past year';
  return { points, base: first?.value ?? quote.close, period, intraday: false };
}

// The index of the point nearest to x, for a chart `width` wide with `n` evenly spaced points.
export function indexAt(x: number, width: number, n: number): number {
  if (n <= 1 || width <= 0) return 0;
  const i = Math.round((x / width) * (n - 1));
  return Math.max(0, Math.min(n - 1, i));
}

export type Marker = { index: number; event: MarketEvent };

// Each event in the chart's time span, placed on the nearest point. For daily closes an event
// goes on its own New York date; for intraday prices, on the closest time. When two events
// land on one point, the more important one (lower tier) is kept.
export function markersFor(points: ChartPoint[], events: MarketEvent[], intraday: boolean): Marker[] {
  if (points.length < 2) return [];
  const start = points[0]!.at.getTime();
  const end = points[points.length - 1]!.at.getTime();
  const byIndex = new Map<number, MarketEvent>();
  for (const e of events) {
    let index = -1;
    if (intraday) {
      const t = e.occurredAt.getTime();
      if (t < start - 15 * 60 * 1000 || t > end + 15 * 60 * 1000) continue;
      let best = Infinity;
      points.forEach((p, i) => {
        const d = Math.abs(p.at.getTime() - t);
        if (d < best) {
          best = d;
          index = i;
        }
      });
    } else {
      const day = nyDate(e.occurredAt);
      index = points.findIndex((p) => nyDate(p.at) === day);
    }
    if (index < 0) continue;
    const kept = byIndex.get(index);
    if (!kept || e.tier < kept.tier) byIndex.set(index, e);
  }
  return [...byIndex.entries()].sort((a, b) => a[0] - b[0]).map(([index, event]) => ({ index, event }));
}
