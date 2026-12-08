// Reads of the shared market tables the worker fills: events, quotes_daily,
// earnings_calendar and securities. Every signed-in user can read these (SPEC 7); the
// app never writes them. Each function throws on a database error.
import {
  analystsFromEvent,
  EVENT_COLUMNS,
  type EarningsRow,
  type EventRow,
  insiderFromEvent,
  type IntradayRow,
  type QuoteRow,
  rowsToIntraday,
  rowsToQuotes,
  rowToEarnings,
  rowToEvent,
} from './marketRows';
import { supabase } from './supabase';

import type { AnalystCounts, CompanyDetail, IntradayPoint, MarketEvent, Quote, Security } from '@/types';

const DAY_MS = 86_400_000;
const EVENTS_DAYS = 30; // Updates and the Company timeline cover the last 30 days
const INSIDER_DAYS = 90; // SPEC 12.2: insider activity over 90 days
const MAX_EVENTS = 300;
// The database returns at most 1,000 rows per request, so quotes are read for a few
// symbols at a time: 20 symbols x 40 days stays well under it.
const QUOTE_CHUNK = 20;

function daysAgo(days: number, now = new Date()): string {
  return new Date(now.getTime() - days * DAY_MS).toISOString();
}

function isoDate(d: Date): string {
  return d.toISOString().slice(0, 10);
}

// Events for these symbols over the last 30 days, newest first.
export async function loadEvents(symbols: string[]): Promise<MarketEvent[]> {
  if (symbols.length === 0) return [];
  const { data, error } = await supabase()
    .from('events')
    .select(EVENT_COLUMNS)
    .in('symbol', symbols)
    .gte('occurred_at', daysAgo(EVENTS_DAYS))
    .order('occurred_at', { ascending: false })
    .limit(MAX_EVENTS)
    .returns<EventRow[]>();
  if (error) throw error;
  return data.map(rowToEvent);
}

// One event and up to five other recent events for the same company.
export async function loadEvent(id: string): Promise<{ event: MarketEvent | null; recent: MarketEvent[] }> {
  const { data, error } = await supabase()
    .from('events')
    .select(EVENT_COLUMNS)
    .eq('id', id)
    .maybeSingle<EventRow>();
  if (error) throw error;
  if (!data) return { event: null, recent: [] };
  const others = await supabase()
    .from('events')
    .select(EVENT_COLUMNS)
    .eq('symbol', data.symbol)
    .neq('id', id)
    .order('occurred_at', { ascending: false })
    .limit(5)
    .returns<EventRow[]>();
  if (others.error) throw others.error;
  return { event: rowToEvent(data), recent: others.data.map(rowToEvent) };
}

// Latest price and daily closes for each symbol, going back `days` calendar days.
export async function loadQuotes(symbols: string[], days: number): Promise<Record<string, Quote>> {
  const since = isoDate(new Date(Date.now() - days * DAY_MS));
  const rows: QuoteRow[] = [];
  for (let i = 0; i < symbols.length; i += QUOTE_CHUNK) {
    const { data, error } = await supabase()
      .from('quotes_daily')
      .select('symbol, date, close, prev_close, fetched_at')
      .in('symbol', symbols.slice(i, i + QUOTE_CHUNK))
      .gte('date', since)
      .order('date')
      .returns<QuoteRow[]>();
    if (error) throw error;
    rows.push(...data);
  }
  return rowsToQuotes(rows);
}

// Prices recorded through the day over the last `days` days, oldest first (1D and 1W charts).
export async function loadIntraday(symbol: string, days: number): Promise<IntradayPoint[]> {
  const { data, error } = await supabase()
    .from('quotes_intraday')
    .select('at, price')
    .eq('symbol', symbol)
    .gte('at', new Date(Date.now() - days * DAY_MS).toISOString())
    .order('at')
    .returns<IntradayRow[]>();
  if (error) throw error;
  return rowsToIntraday(data);
}

// The newest analyst counts for each symbol (for the watchlist cards). Counts arrive once a
// month, so the last 120 days always hold the latest month.
export async function loadAnalysts(symbols: string[]): Promise<Record<string, AnalystCounts>> {
  if (symbols.length === 0) return {};
  const { data, error } = await supabase()
    .from('events')
    .select(EVENT_COLUMNS)
    .in('symbol', symbols)
    .eq('kind', 'analyst_trend')
    .gte('occurred_at', daysAgo(120))
    .order('occurred_at', { ascending: false })
    .limit(MAX_EVENTS)
    .returns<EventRow[]>();
  if (error) throw error;
  const out: Record<string, AnalystCounts> = {};
  for (const r of data) {
    const counts = analystsFromEvent(r)?.thisMonth;
    if (counts && !out[r.symbol]) out[r.symbol] = counts; // newest first, so keep the first
  }
  return out;
}

export async function loadSecurity(symbol: string): Promise<Security | null> {
  const { data, error } = await supabase()
    .from('securities')
    .select('symbol, name, kind, sector')
    .eq('symbol', symbol)
    .maybeSingle<{ symbol: string; name: string; kind: Security['kind']; sector: string | null }>();
  if (error) throw error;
  return data ? { ...data, sector: data.sector ?? '' } : null;
}

// Next earnings date, insider trades over 90 days and the latest analyst counts.
export async function loadCompanyDetail(symbol: string): Promise<CompanyDetail> {
  const client = supabase();
  const [earnings, insiders, analysts] = await Promise.all([
    client
      .from('earnings_calendar')
      .select('report_date, hour, eps_estimate, revenue_estimate')
      .eq('symbol', symbol)
      .gte('report_date', isoDate(new Date()))
      .order('report_date')
      .limit(1)
      .returns<EarningsRow[]>(),
    client
      .from('events')
      .select(EVENT_COLUMNS)
      .eq('symbol', symbol)
      .in('kind', ['insider_buy', 'insider_sell'])
      .gte('occurred_at', daysAgo(INSIDER_DAYS))
      .order('occurred_at', { ascending: false })
      .returns<EventRow[]>(),
    client
      .from('events')
      .select(EVENT_COLUMNS)
      .eq('symbol', symbol)
      .eq('kind', 'analyst_trend')
      .order('occurred_at', { ascending: false })
      .limit(1)
      .returns<EventRow[]>(),
  ]);
  for (const r of [earnings, insiders, analysts]) if (r.error) throw r.error;
  const next = earnings.data?.[0];
  const latestAnalysts = analysts.data?.[0];
  return {
    symbol,
    nextEarnings: next ? rowToEarnings(next) : null,
    insiders: (insiders.data ?? []).flatMap((r) => insiderFromEvent(r) ?? []),
    analysts: latestAnalysts ? analystsFromEvent(latestAnalysts) : null,
  };
}
