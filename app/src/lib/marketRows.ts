// Turns database rows (events, quotes_daily, earnings_calendar) into the shapes the screens
// use. Pure functions, so they are tested without a database (__tests__/marketRows.test.ts).
//
// The worker writes each event's numbers and sources into its `payload` column:
//   { "sources": [{name, url}], "numbers": [{label, value}], ...kind-specific fields }
// Insider events add role, side, value (dollars, as a string) and plan_10b5_1. Analyst
// events add this_month and last_month counts.
import type { AnalystCounts, Earnings, EventKind, InsiderTrade, IntradayPoint, MarketEvent, Quote, Source } from '@/types';

export type EventRow = {
  id: string;
  symbol: string;
  kind: EventKind;
  tier: number;
  occurred_at: string;
  title: string;
  summary: string;
  payload: Record<string, unknown> | null;
};

export type QuoteRow = {
  symbol: string;
  date: string; // YYYY-MM-DD, the trading day
  close: number | string; // numeric columns can arrive as strings
  prev_close: number | string | null;
  fetched_at: string;
};

export type IntradayRow = { at: string; price: number | string };

// Rows of quotes_intraday as chart points, oldest first; rows without a price are skipped.
export function rowsToIntraday(rows: IntradayRow[]): IntradayPoint[] {
  return rows
    .flatMap((r) => {
      const price = num(r.price);
      return price === null ? [] : [{ at: new Date(r.at), price }];
    })
    .sort((a, b) => a.at.getTime() - b.at.getTime());
}

export type EarningsRow = {
  report_date: string;
  hour: string | null;
  eps_estimate: number | string | null;
  revenue_estimate: number | string | null;
};

// The columns the app reads from events, in one place so every query asks for the same.
export const EVENT_COLUMNS = 'id, symbol, kind, tier, occurred_at, title, summary, payload';

function num(v: unknown): number | null {
  if (v === null || v === undefined || v === '') return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

function list<T>(v: unknown, keep: (x: Record<string, unknown>) => T | null): T[] {
  if (!Array.isArray(v)) return [];
  return v.flatMap((x) => {
    if (typeof x !== 'object' || x === null) return [];
    const item = keep(x as Record<string, unknown>);
    return item === null ? [] : [item];
  });
}

export function rowToEvent(r: EventRow): MarketEvent {
  const p = r.payload ?? {};
  const sources = list<Source>(p.sources, (s) =>
    typeof s.name === 'string' && typeof s.url === 'string' ? { name: s.name, url: s.url } : null,
  );
  const numbers = list(p.numbers, (n) =>
    typeof n.label === 'string' && typeof n.value === 'string' ? { label: n.label, value: n.value } : null,
  );
  const tier = r.tier === 1 || r.tier === 2 ? r.tier : 3;
  return {
    id: r.id,
    symbol: r.symbol,
    kind: r.kind,
    tier,
    occurredAt: new Date(r.occurred_at),
    title: r.title,
    summary: r.summary,
    sources,
    numbers,
  };
}

// One Quote per symbol: the latest day's close and previous close, and every day's close
// (oldest first) for the charts. Days without a previous close are skipped for the latest.
export function rowsToQuotes(rows: QuoteRow[]): Record<string, Quote> {
  const bySymbol = new Map<string, QuoteRow[]>();
  for (const r of rows) {
    const all = bySymbol.get(r.symbol) ?? [];
    all.push(r);
    bySymbol.set(r.symbol, all);
  }
  const out: Record<string, Quote> = {};
  for (const [symbol, all] of bySymbol) {
    const sorted = [...all].sort((a, b) => a.date.localeCompare(b.date));
    const latest = sorted[sorted.length - 1];
    if (!latest) continue;
    const close = num(latest.close);
    const prevClose = num(latest.prev_close);
    if (close === null || prevClose === null || prevClose === 0) continue;
    out[symbol] = {
      symbol,
      close,
      prevClose,
      asOf: new Date(latest.fetched_at),
      history: sorted.flatMap((r) => {
        const c = num(r.close);
        return c === null ? [] : [{ date: r.date, close: c }];
      }),
    };
  }
  return out;
}

const HOURS = ['bmo', 'amc', 'dmh'] as const;

export function rowToEarnings(r: EarningsRow): Earnings {
  const hour = HOURS.find((h) => h === r.hour) ?? null;
  return {
    // Noon UTC is the same calendar day everywhere in the Americas and Asia, so the date
    // shown is the report date whatever the phone's time zone.
    date: new Date(`${r.report_date}T12:00:00Z`),
    hour,
    epsEstimate: num(r.eps_estimate),
    revenueEstimate: num(r.revenue_estimate),
  };
}

const ROLE_LABELS: Record<string, string> = {
  CEO: 'CEO',
  CFO: 'CFO',
  executive: 'Executive',
  director: 'Director',
  '10% owner': '10% owner',
  insider: 'Insider',
};

export function insiderFromEvent(r: EventRow): InsiderTrade | null {
  const p = r.payload ?? {};
  const value = num(p.value);
  const side = p.side === 'buy' || p.side === 'sell' ? p.side : null;
  if (value === null || side === null) return null;
  const role = typeof p.role === 'string' ? (ROLE_LABELS[p.role] ?? p.role) : 'Insider';
  return {
    date: new Date(r.occurred_at),
    who: role,
    role,
    side,
    value,
    plan10b5: p.plan_10b5_1 === true,
  };
}

function counts(v: unknown): AnalystCounts | null {
  if (typeof v !== 'object' || v === null) return null;
  const c = v as Record<string, unknown>;
  const buy = num(c.buy);
  const hold = num(c.hold);
  const sell = num(c.sell);
  return buy === null || hold === null || sell === null ? null : { buy, hold, sell };
}

export function analystsFromEvent(r: EventRow): { thisMonth: AnalystCounts; lastMonth: AnalystCounts } | null {
  const p = r.payload ?? {};
  const thisMonth = counts(p.this_month);
  const lastMonth = counts(p.last_month);
  return thisMonth && lastMonth ? { thisMonth, lastMonth } : null;
}
