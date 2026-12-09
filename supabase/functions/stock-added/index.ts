// stock-added: the app calls this right after someone adds a stock to their watchlist, and
// waits for it (a few seconds).
//
//   POST {"symbol": "AMZN"}  ->  {"filled": true | false, "started": true | false, ...}
//
// A stock nobody watched before has nothing stored. This fills what the Watchlist and
// Company screens need before it answers: a year of daily closes (Tiingo), the latest price,
// the analyst ratings and the next earnings date (Finnhub), written exactly as the worker
// writes them (_shared/catchup.ts). The slower part, the yearly SEC numbers and the filings
// from the last 7 days, runs in the `catchup` GitHub workflow, which this starts when
// GITHUB_DISPATCH_TOKEN and GITHUB_REPO are set; without them the next tick does it.
// worker/tidings/catchup.py then marks the stock done (securities.caught_up_at).
//
// Secrets: FINNHUB_API_KEY and TIINGO_API_KEY for the instant part. A missing key or a failed
// call skips that part; the worker fills it later, so the add itself never fails here.
import { createClient, type SupabaseClient } from 'npm:@supabase/supabase-js@2';

import {
  addDays,
  analystEvent,
  closeRows,
  earningsRows,
  MIN_CLOSES,
  NEXT_DATE_AHEAD_DAYS,
  nyDate,
  quoteRows,
  RESULTS_LOOKBACK_DAYS,
  tiingoTicker,
  YEAR_DAYS,
} from '../_shared/catchup.ts';

const CORS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
  'Access-Control-Allow-Methods': 'POST, OPTIONS',
};

function reply(body: Record<string, unknown>, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...CORS, 'Content-Type': 'application/json' },
  });
}

const env = (name: string) => Deno.env.get(name) ?? '';

Deno.serve(async (req) => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: CORS });
  if (req.method !== 'POST') return reply({ error: 'Use POST' }, 405);

  const admin = createClient(env('SUPABASE_URL'), env('SUPABASE_SERVICE_ROLE_KEY'), {
    auth: { persistSession: false, autoRefreshToken: false },
  });
  const token = (req.headers.get('Authorization') ?? '').replace(/^Bearer\s+/i, '');
  const { data: auth } = await admin.auth.getUser(token);
  const user = auth?.user;
  if (!user) return reply({ error: 'Sign in first.' }, 401);

  let symbol = '';
  try {
    const body = await req.json();
    symbol = typeof body?.symbol === 'string' ? body.symbol.trim().toUpperCase() : '';
  } catch {
    return reply({ error: 'Send {"symbol": "..."}' }, 400);
  }
  if (!/^[A-Z0-9.\-]{1,10}$/.test(symbol)) return reply({ error: 'Unknown symbol' }, 400);

  // Only a stock on the caller's own watchlist that has never been caught up does anything,
  // so this cannot be used to fetch data or start workflows at will.
  const { data: item } = await admin
    .from('watchlist_items')
    .select('symbol, securities!inner(kind, caught_up_at)')
    .eq('user_id', user.id)
    .eq('symbol', symbol)
    .maybeSingle();
  if (!item)
    return reply({
      filled: false,
      started: false,
      reason: 'not on your watchlist',
    });
  const sec = item.securities as unknown as {
    kind: string;
    caught_up_at: string | null;
  };
  if (sec.caught_up_at) return reply({ filled: false, started: false, reason: 'already filled' });

  const [filled, started] = await Promise.all([fillNow(admin, symbol, sec.kind !== 'etf'), startCatchup()]);
  return reply({ filled: true, started, ...filled });
});

/** GET a JSON answer, or null on any failure (logged without keys or users). */
async function getJson(url: string, what: string, headers: Record<string, string> = {}): Promise<unknown> {
  try {
    const res = await fetch(url, {
      headers: { Accept: 'application/json', ...headers },
      signal: AbortSignal.timeout(8000),
    });
    if (!res.ok) {
      console.error(`stock-added: ${what} answered ${res.status}`);
      return null;
    }
    return await res.json();
  } catch {
    console.error(`stock-added: ${what} failed`);
    return null;
  }
}

/** The instant part. Funds get closes and the price only: no ratings or earnings. */
async function fillNow(admin: SupabaseClient, symbol: string, isStock: boolean): Promise<Record<string, number>> {
  const now = new Date();
  const today = nyDate(now);
  const finnhub = env('FINNHUB_API_KEY');
  const tiingo = env('TIINGO_API_KEY');
  const fh = (path: string) => `https://finnhub.io/api/v1${path}${path.includes('?') ? '&' : '?'}token=${finnhub}`;
  const s = encodeURIComponent(symbol);

  const { count } = await admin
    .from('quotes_daily')
    .select('date', { count: 'exact', head: true })
    .eq('symbol', symbol)
    .gte('date', addDays(today, -YEAR_DAYS));
  const needHistory = tiingo !== '' && (count ?? 0) < MIN_CLOSES;

  const [history, quote, recs, cal] = await Promise.all([
    needHistory
      ? getJson(
          `https://api.tiingo.com/tiingo/daily/${encodeURIComponent(tiingoTicker(symbol))}/prices?startDate=${addDays(today, -YEAR_DAYS)}&endDate=${today}`,
          'Tiingo closes',
          { Authorization: `Token ${tiingo}` },
        )
      : null,
    finnhub ? getJson(fh(`/quote?symbol=${s}`), 'Finnhub quote') : null,
    finnhub && isStock ? getJson(fh(`/stock/recommendation?symbol=${s}`), 'Finnhub ratings') : null,
    finnhub && isStock
      ? getJson(
          fh(
            `/calendar/earnings?from=${addDays(today, -RESULTS_LOOKBACK_DAYS)}&to=${addDays(today, NEXT_DATE_AHEAD_DAYS)}&symbol=${s}`,
          ),
          'Finnhub earnings',
        )
      : null,
  ]);

  const out = { closes: 0, ratings: 0, earnings: 0, price: 0 };
  // Past closes never overwrite one already stored, as in the worker's save_closes.
  const closes = closeRows(symbol, history).map((r) => ({
    ...r,
    fetched_at: now.toISOString(),
  }));
  if (closes.length) {
    const { error } = await admin
      .from('quotes_daily')
      .upsert(closes, { onConflict: 'symbol,date', ignoreDuplicates: true });
    if (!error) out.closes = closes.length;
  }
  // The latest price replaces today's row, as the tick's save_quote does.
  const q = quoteRows(symbol, quote);
  if (q) {
    const { error } = await admin
      .from('quotes_daily')
      .upsert({ ...q.daily, fetched_at: now.toISOString() }, { onConflict: 'symbol,date' });
    await admin.from('quotes_intraday').upsert(q.intraday, { onConflict: 'symbol,at', ignoreDuplicates: true });
    if (!error) out.price = 1;
  }
  const event = analystEvent(symbol, recs, now);
  if (event) {
    const { error } = await admin.from('events').upsert(event, { onConflict: 'dedupe_key', ignoreDuplicates: true });
    if (!error) out.ratings = 1;
  }
  const rows = earningsRows(symbol, cal, now);
  if (rows.length) {
    const { error } = await admin.from('earnings_calendar').upsert(rows, { onConflict: 'symbol,year,quarter' });
    if (!error) out.earnings = rows.length;
  }
  return out;
}

/** Starts the catchup workflow for the SEC part. False when not set up or GitHub refused. */
async function startCatchup(): Promise<boolean> {
  const ghToken = env('GITHUB_DISPATCH_TOKEN');
  const repo = env('GITHUB_REPO');
  if (!ghToken || !repo) return false;
  // The workflow catches up every watched stock that needs it, so two adds in a row are
  // covered even if GitHub drops one of the two queued runs.
  try {
    const res = await fetch(`https://api.github.com/repos/${repo}/actions/workflows/catchup.yml/dispatches`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${ghToken}`,
        Accept: 'application/vnd.github+json',
        'X-GitHub-Api-Version': '2022-11-28',
        'User-Agent': 'tidings-stock-added',
      },
      body: JSON.stringify({ ref: 'main' }),
    });
    if (!res.ok) console.error(`stock-added: GitHub answered ${res.status}`); // the status only
    return res.ok;
  } catch {
    console.error('stock-added: GitHub could not be reached');
    return false;
  }
}
