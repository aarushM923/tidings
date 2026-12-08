// The portfolio check-up in the app (SPEC 19): who can see it, the shares a user owns, and
// the latest result the checkup job stored. The numbers are worked out by the worker
// (worker/tidings/checkup/math.py) after each trading day's close; the app only shows them.
import { CHECKUP_ENABLED } from '@/config';

import { backendConfigured, supabase } from './supabase';

export const CHECKUP_DISCLAIMER =
  'This check-up describes your own holdings using public data. It is not advice to buy, sell or switch anything.';
export const TOO_FEW = 'Add the number of shares you own for at least 2 stocks or funds to see a check-up.';
export const NOTHING_STANDS_OUT = 'Nothing stands out in your holdings today.';
export const OTHER_NOTE_ABOVE = 0.05;

export type Finding = { kind: 'company' | 'sector' | 'overlap' | 'fee'; sentence: string };
export type FundRow = { symbol: string; value: number; expenseRatio: number | null; yearlyCost: number | null };
export type CheckupResult = {
  computedAt: Date;
  totalValue: number;
  findings: Finding[];
  funds: FundRow[];
  otherPct: number;
  fundHoldingsAsOf: Date | null;
};

export type ResultRow = {
  computed_at: string;
  total_value: number | string;
  findings: { kind: Finding['kind']; sentence: string }[];
  funds: { symbol: string; value: string; expense_ratio: string | null; yearly_cost: string | null }[];
  other_pct: number | string;
  fund_holdings_as_of: string | null;
};

export function resultFromRow(row: ResultRow): CheckupResult {
  return {
    computedAt: new Date(row.computed_at),
    totalValue: Number(row.total_value),
    findings: row.findings.map((f) => ({ kind: f.kind, sentence: f.sentence })),
    funds: row.funds.map((f) => ({
      symbol: f.symbol,
      value: Number(f.value),
      expenseRatio: f.expense_ratio === null ? null : Number(f.expense_ratio),
      yearlyCost: f.yearly_cost === null ? null : Number(f.yearly_cost),
    })),
    otherPct: Number(row.other_pct),
    fundHoldingsAsOf: row.fund_holdings_as_of ? new Date(`${row.fund_holdings_as_of}T12:00:00Z`) : null,
  };
}

// "0.75%" for an expense ratio, "$23" for a yearly cost.
export const ratioText = (r: number) => `${(r * 100).toFixed(2)}%`;
export const dollarsText = (n: number) => `$${Math.round(n).toLocaleString('en-US')}`;

// Shown past 5%: how much of the money sits in fund positions that could not be matched.
export function otherNote(otherPct: number): string | null {
  if (otherPct <= OTHER_NOTE_ABOVE) return null;
  return `${Math.round(otherPct * 100)}% of your money is in fund positions that are not shares of a company Tidings could match, such as cash and bonds. They count as Other.`;
}

// --- Who sees it ---------------------------------------------------------------------------

let visible: Promise<boolean> | null = null;

// True when the check-up is on for everyone (gate H12), or this user is a preview user. In
// sample mode it shows in development builds only, for the design review.
export function checkupVisible(): Promise<boolean> {
  if (CHECKUP_ENABLED) return Promise.resolve(true);
  if (!backendConfigured) return Promise.resolve(__DEV__);
  visible ??= Promise.resolve(supabase().rpc('checkup_visible'))
    .then(({ data, error }) => !error && data === true)
    .catch(() => false);
  return visible;
}

// After signing out, so the next account asks again.
export function forgetCheckupVisible(): void {
  visible = null;
}

// --- Shares --------------------------------------------------------------------------------

const sampleShares = new Map<string, number>([
  ['NVDA', 10],
  ['AAPL', 5],
]);

export async function loadShares(): Promise<Record<string, number>> {
  if (!backendConfigured) return Object.fromEntries(sampleShares);
  const { data, error } = await supabase()
    .from('holdings')
    .select('symbol, shares')
    .returns<{ symbol: string; shares: number | string }[]>();
  if (error) throw error;
  return Object.fromEntries(data.map((r) => [r.symbol, Number(r.shares)]));
}

// Blank (null) means watched, not owned: the row is removed.
export async function saveShares(symbol: string, shares: number | null): Promise<void> {
  if (!backendConfigured) {
    if (shares === null) sampleShares.delete(symbol);
    else sampleShares.set(symbol, shares);
    return;
  }
  const client = supabase();
  if (shares === null) {
    const { error } = await client.from('holdings').delete().eq('symbol', symbol);
    if (error) throw error;
    return;
  }
  const { data: auth } = await client.auth.getUser();
  if (!auth.user) throw new Error('Sign in again to save shares.');
  const { error } = await client
    .from('holdings')
    .upsert({ user_id: auth.user.id, symbol, shares, updated_at: new Date().toISOString() });
  if (error) throw error;
}

// "12", "12.5", "1,200" -> a number of shares; "" -> null (not owned); anything else ->
// undefined (not a number we accept).
export function parseShares(text: string): number | null | undefined {
  const t = text.replace(/,/g, '').trim();
  if (!t) return null;
  if (!/^\d+(\.\d{1,6})?$/.test(t)) return undefined;
  const n = Number(t);
  return n > 0 ? n : undefined;
}

// --- Result --------------------------------------------------------------------------------

// The worker's hand-checked example (worker/tests/unit/test_checkup.py), for sample mode.
const SAMPLE: ResultRow = {
  computed_at: '2026-12-08T22:30:00Z',
  total_value: 10000,
  findings: [
    { kind: 'fee', sentence: 'ARKK charges 0.75% a year, about $23 on your $3,000.' },
    { kind: 'sector', sentence: 'Information Technology is 55% of your money. The S&P 500 is 33% information technology.' },
    { kind: 'company', sentence: 'NVIDIA is 27% of your money: 15% from shares you own and 12% through ARKK and QQQ.' },
  ],
  funds: [
    { symbol: 'ARKK', value: '3000', expense_ratio: '0.0075', yearly_cost: '22.5' },
    { symbol: 'QQQ', value: '4500', expense_ratio: null, yearly_cost: null },
  ],
  other_pct: 0.105,
  fund_holdings_as_of: '2026-09-30',
};

export async function loadCheckup(): Promise<CheckupResult | null> {
  if (!backendConfigured) return resultFromRow(SAMPLE);
  const { data, error } = await supabase()
    .from('checkup_results')
    .select('computed_at, total_value, findings, funds, other_pct, fund_holdings_as_of')
    .maybeSingle<ResultRow>();
  if (error) throw error;
  return data ? resultFromRow(data) : null;
}
