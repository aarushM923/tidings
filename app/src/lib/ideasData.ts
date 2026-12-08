// Ideas data from the database (SPEC 11.5): the month's picks, the scoreboard and the
// owner's holdings. Row-level security decides what comes back: nothing until Ideas is
// turned on (gate H10), except a dry run for the owner's own account.
//
// Ideas are the same for every reader. Nothing here sends or reads the user's watchlist or
// activity; the only inputs are the picks, prices and the scoreboard (SPEC 11.6).
import { loadQuotes } from './marketQueries';
import { supabase } from './supabase';

import type { FactorLine, Idea, ScoreboardPick } from '@/types';

export type IdeasMonth = {
  month: string; // "December"
  publishedOn: Date;
  ideas: Idea[];
  dryRun: boolean;
};

export type ScoreboardData = {
  firstPublication: Date | null;
  portfolio: number[];
  spy: number[];
  picks: ScoreboardPick[];
};

export type PickRow = {
  month: string; // "2026-12-01"
  published_on: string;
  symbol: string;
  rank: number;
  entry_price: number | string;
  composite: number | string;
  evidence: {
    name?: string;
    sector?: string;
    reason?: string;
    factors?: FactorLine[];
    context?: string[];
    risks?: string[];
    summary?: string;
  };
  explanation: string;
  exit_price: number | string | null;
  retired_on: string | null;
  dry_run: boolean;
};

export type IndexRow = { date: string; portfolio_index: number | string; spy_index: number | string };

// Dates without a time are read as noon UTC, so they show the same day in every time zone.
export function dayOf(iso: string): Date {
  return new Date(`${iso.slice(0, 10)}T12:00:00Z`);
}

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];

export function monthName(iso: string): string {
  return MONTHS[Number(iso.slice(5, 7)) - 1] ?? '';
}

export function shortMonth(iso: string): string {
  return `${monthName(iso).slice(0, 3)} ${iso.slice(0, 4)}`;
}

export function ideaFromRow(row: PickRow, lastClose: number | undefined): Idea {
  const e = row.evidence ?? {};
  const entry = Number(row.entry_price);
  return {
    rank: row.rank,
    symbol: row.symbol,
    name: e.name ?? row.symbol,
    sector: e.sector ?? '',
    reason: e.reason ?? '',
    entryPrice: entry,
    lastPrice: lastClose ?? entry,
    composite: Number(row.composite),
    factors: e.factors ?? [],
    context: e.context ?? [],
    risks: e.risks ?? [],
    summary: row.explanation || e.summary || '',
  };
}

// The newest month's picks, in rank order. Null when none can be seen.
export function latestMonth(rows: PickRow[], closes: Record<string, number>): IdeasMonth | null {
  if (rows.length === 0) return null;
  const month = rows.reduce((m, r) => (r.month > m ? r.month : m), rows[0]!.month);
  const current = rows.filter((r) => r.month === month).sort((a, b) => a.rank - b.rank);
  return {
    month: monthName(month),
    publishedOn: dayOf(current[0]!.published_on),
    ideas: current.map((r) => ideaFromRow(r, closes[r.symbol])),
    dryRun: current.some((r) => r.dry_run),
  };
}

// The index on a day, or the last one before it (weekends and holidays have no row).
function indexOn(rows: IndexRow[], day: string, field: 'spy_index'): number | undefined {
  let found: number | undefined;
  for (const r of rows) {
    if (r.date <= day) found = Number(r[field]);
    else break;
  }
  return found;
}

export function scoreboardFrom(rows: PickRow[], index: IndexRow[], closes: Record<string, number>): ScoreboardData {
  const sorted = [...index].sort((a, b) => a.date.localeCompare(b.date));
  const lastDay = sorted[sorted.length - 1]?.date;
  const picks: ScoreboardPick[] = [...rows]
    .filter((r) => !r.dry_run)
    .sort((a, b) => (a.month === b.month ? a.rank - b.rank : b.month.localeCompare(a.month)))
    .map((r) => {
      const entry = Number(r.entry_price);
      const end = r.exit_price !== null ? Number(r.exit_price) : (closes[r.symbol] ?? entry);
      const endDay = r.retired_on ?? lastDay ?? r.published_on;
      const spyStart = indexOn(sorted, r.published_on, 'spy_index');
      const spyEnd = indexOn(sorted, endDay, 'spy_index');
      return {
        month: shortMonth(r.month),
        symbol: r.symbol,
        name: r.evidence?.name ?? r.symbol,
        returnPct: entry > 0 ? end / entry - 1 : 0,
        spyPct: spyStart && spyEnd ? spyEnd / spyStart - 1 : 0,
        current: r.retired_on === null,
      };
    });
  return {
    firstPublication: sorted[0] ? dayOf(sorted[0].date) : null,
    portfolio: sorted.map((r) => Number(r.portfolio_index)),
    spy: sorted.map((r) => Number(r.spy_index)),
    picks,
  };
}

const PICK_COLUMNS =
  'month, published_on, symbol, rank, entry_price, composite, evidence, explanation, exit_price, retired_on, dry_run';

async function loadPicks(): Promise<PickRow[]> {
  const { data, error } = await supabase()
    .from('picks')
    .select(PICK_COLUMNS)
    .order('month', { ascending: false })
    .order('rank')
    .returns<PickRow[]>();
  if (error) throw error;
  return data;
}

async function lastCloses(symbols: string[]): Promise<Record<string, number>> {
  if (symbols.length === 0) return {};
  const quotes = await loadQuotes(symbols, 10);
  return Object.fromEntries(Object.entries(quotes).map(([s, q]) => [s, q.close]));
}

export async function loadIdeas(): Promise<IdeasMonth | null> {
  const rows = await loadPicks();
  const latest = rows.length ? rows.reduce((m, r) => (r.month > m ? r.month : m), rows[0]!.month) : '';
  const current = rows.filter((r) => r.month === latest);
  return latestMonth(current, await lastCloses(current.map((r) => r.symbol)));
}

export async function loadScoreboard(): Promise<ScoreboardData> {
  const [rows, index] = await Promise.all([
    loadPicks(),
    supabase()
      .from('scoreboard_daily')
      .select('date, portfolio_index, spy_index')
      .order('date')
      .returns<IndexRow[]>()
      .then(({ data, error }) => {
        if (error) throw error;
        return data;
      }),
  ]);
  const current = rows.filter((r) => r.retired_on === null && !r.dry_run).map((r) => r.symbol);
  return scoreboardFrom(rows, index, await lastCloses(current));
}

// The owner's holdings of current picks (SPEC 11.6), from the settings row he fills in.
export async function loadOwnerHoldings(): Promise<string[]> {
  const { data, error } = await supabase()
    .from('settings')
    .select('value')
    .eq('key', 'owner_holdings')
    .maybeSingle<{ value: unknown }>();
  if (error) throw error;
  return Array.isArray(data?.value) ? data.value.filter((x): x is string => typeof x === 'string') : [];
}
