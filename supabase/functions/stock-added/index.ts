// stock-added: the app calls this right after someone adds a stock to their watchlist.
//
//   POST {"symbol": "AMZN"}  ->  {"started": true | false, "reason"?: "..."}
//
// If no one has watched that stock before, its history, analyst ratings, next earnings date,
// yearly SEC numbers and recent filings are not stored yet (worker/tidings/catchup.py). This
// starts the `catchup` GitHub workflow, which fills them within a couple of minutes instead of
// at the next tick or on Sunday. Stocks already caught up start nothing.
//
// Needs two secrets on the function: GITHUB_DISPATCH_TOKEN (a fine-grained GitHub token with
// Actions: read and write on this repository only) and GITHUB_REPO ("owner/name"). Without
// them it answers {"started": false} and the next tick does the catch-up instead.
import { createClient } from 'npm:@supabase/supabase-js@2';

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

  // Only a stock on the caller's own watchlist that has never been caught up starts a run,
  // so this cannot be used to start workflows at will.
  const { data: item } = await admin
    .from('watchlist_items')
    .select('symbol, securities!inner(caught_up_at)')
    .eq('user_id', user.id)
    .eq('symbol', symbol)
    .maybeSingle();
  if (!item) return reply({ started: false, reason: 'not on your watchlist' });
  const sec = item.securities as unknown as { caught_up_at: string | null };
  if (sec.caught_up_at) return reply({ started: false, reason: 'already filled' });

  const ghToken = env('GITHUB_DISPATCH_TOKEN');
  const repo = env('GITHUB_REPO');
  if (!ghToken || !repo) return reply({ started: false, reason: 'not set up; the next tick fills it' });

  // The workflow catches up every watched stock that needs it, so two adds in a row are
  // covered even if GitHub drops one of the two queued runs.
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
  if (!res.ok) {
    // The status only, never the token or the user.
    console.error(`stock-added: GitHub answered ${res.status}`);
    return reply({ started: false, reason: 'could not start; the next tick fills it' });
  }
  return reply({ started: true });
});
