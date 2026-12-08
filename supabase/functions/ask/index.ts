// ask: answers a signed-in user's question about one company (SPEC 13, Phase 10).
//
//   POST {"symbol": "AAPL", "question": "What did the last 8-K say?"}
//   -> {"outcome": "answered" | "declined" | "no_answer" | "limit" | "budget",
//       "text": "...", "sources": [{"name", "url"}], "remaining": 17}
//
// It uses only what Tidings has stored for that company: its events from the last 90 days,
// the excerpts of its 3 newest filings, its yearly SEC numbers and a year of closing prices.
// The model's answer must cite those sources and pass the same checks as the worker's
// summaries (_shared/ask.ts); after two failed tries the user gets a plain "nothing stored
// answers this" instead. Questions about buying, selling or where the price is going get a
// short explanation and the recent facts, without calling the model.
//
// Limits: 20 questions a user per New York day, and the shared $20 a month LLM cap (SPEC 16).
// The question text is never stored or logged; ask_log keeps only who, which company, when
// and what happened.
import Anthropic from 'npm:@anthropic-ai/sdk@1';
import { createClient } from 'npm:@supabase/supabase-js@2';

import {
  type Answer,
  ASK_PROMPT_VERSION,
  askPrompt,
  buildSources,
  checkAnswer,
  costUsd,
  DAILY_LIMIT,
  declineText,
  dayLabel,
  type EventIn,
  type FactIn,
  type FilingIn,
  isAdviceQuestion,
  MAX_QUESTION_CHARS,
  MONTHLY_LLM_CAP_USD,
  NO_ANSWER,
  nyDayStart,
  nyMonthStart,
  type QuoteIn,
} from '../_shared/ask.ts';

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
const DEFAULT_MODEL = 'claude-haiku-5-5'; // same as the worker; LLM_MODEL overrides it
const ANSWER_SCHEMA = {
  type: 'object',
  properties: { text: { type: 'string' }, source_ids: { type: 'array', items: { type: 'integer' } } },
  required: ['text', 'source_ids'],
  additionalProperties: false,
};
const FACT_CONCEPTS = ['Revenues', 'RevenueFromContractWithCustomerExcludingAssessedTax', 'GrossProfit', 'NetIncomeLoss', 'Assets', 'Liabilities'];

Deno.serve(async (req) => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: CORS });
  if (req.method !== 'POST') return reply({ error: 'Use POST' }, 405);

  const admin = createClient(env('SUPABASE_URL'), env('SUPABASE_SERVICE_ROLE_KEY'), {
    auth: { persistSession: false, autoRefreshToken: false },
  });
  const token = (req.headers.get('Authorization') ?? '').replace(/^Bearer\s+/i, '');
  const { data: auth } = await admin.auth.getUser(token);
  const user = auth?.user;
  if (!user) return reply({ error: 'Sign in to ask questions.' }, 401);

  let body: { symbol?: unknown; question?: unknown };
  try {
    body = await req.json();
  } catch {
    return reply({ error: 'Send JSON.' }, 400);
  }
  const symbol = typeof body.symbol === 'string' ? body.symbol.trim().toUpperCase() : '';
  const question = typeof body.question === 'string' ? body.question.trim() : '';
  if (!symbol || !question) return reply({ error: 'Ask a question about a company.' }, 400);
  if (question.length > MAX_QUESTION_CHARS) {
    return reply({ error: `Keep the question under ${MAX_QUESTION_CHARS} characters.` }, 400);
  }

  const { data: security } = await admin
    .from('securities')
    .select('symbol, name, short_name, cik')
    .eq('symbol', symbol)
    .maybeSingle<{ symbol: string; name: string; short_name: string; cik: string | null }>();
  if (!security) return reply({ error: 'Tidings does not follow that symbol.' }, 404);

  // 20 a day: counted from midnight in New York.
  const now = new Date();
  const { count } = await admin
    .from('ask_log')
    .select('id', { count: 'exact', head: true })
    .eq('user_id', user.id)
    .gte('asked_at', nyDayStart(now).toISOString());
  const used = count ?? 0;
  if (used >= DAILY_LIMIT) {
    return reply({
      outcome: 'limit',
      text: `You have asked ${DAILY_LIMIT} questions today. Questions reset at midnight New York time.`,
      sources: [],
      remaining: 0,
    });
  }
  const remaining = DAILY_LIMIT - used - 1;
  const log = (outcome: string, meta: Record<string, unknown> | null) =>
    admin.from('ask_log').insert({ user_id: user.id, symbol, outcome, llm_meta: meta });

  // What is stored about the company.
  const since = (days: number) => new Date(now.getTime() - days * 86_400_000).toISOString();
  const [events, filings, facts, quotes] = await Promise.all([
    admin
      .from('events')
      .select('title, summary, occurred_at, source_urls')
      .eq('symbol', symbol)
      .gte('occurred_at', since(90))
      .order('occurred_at', { ascending: false })
      .limit(25)
      .returns<EventIn[]>(),
    admin
      .from('filings')
      .select('form, filed_at, url, text_excerpt')
      .eq('symbol', symbol)
      .not('text_excerpt', 'is', null)
      .order('filed_at', { ascending: false })
      .limit(3)
      .returns<FilingIn[]>(),
    security.cik
      ? admin
          .from('fundamentals')
          .select('concept, period_end, fiscal_period, value, form')
          .eq('cik', security.cik)
          .eq('fiscal_period', 'FY')
          .in('concept', FACT_CONCEPTS)
          .order('period_end', { ascending: false })
          .limit(12)
          .returns<FactIn[]>()
      : Promise.resolve({ data: [] as FactIn[], error: null }),
    admin
      .from('quotes_daily')
      .select('date, close')
      .eq('symbol', symbol)
      .gte('date', since(365).slice(0, 10))
      .order('date')
      .returns<QuoteIn[]>(),
  ]);
  for (const r of [events, filings, facts, quotes]) {
    if (r.error) {
      console.error('ask: could not read stored data', r.error.message);
      return reply({ error: 'Could not read the stored data. Try again.' }, 500);
    }
  }

  // "Should I buy it?" and the like: the recent facts instead, no model call.
  if (isAdviceQuestion(question)) {
    const recent = (events.data ?? []).slice(0, 5).map((e) => `${dayLabel(e.occurred_at)}: ${e.title}`);
    await log('declined', null);
    return reply({
      outcome: 'declined',
      text: declineText(recent),
      sources: (events.data ?? []).slice(0, 5).flatMap((e) => (e.source_urls[0] ? [{ name: e.title, url: e.source_urls[0] }] : [])),
      remaining,
    });
  }

  const sources = buildSources(events.data ?? [], filings.data ?? [], facts.data ?? [], quotes.data ?? []);
  if (sources.length === 0) {
    await log('no_answer', null);
    return reply({ outcome: 'no_answer', text: NO_ANSWER, sources: [], remaining });
  }

  // The shared monthly cap. Past it, no model calls until the month turns.
  const { data: spentRows } = await admin
    .from('llm_usage')
    .select('cost_usd')
    .gte('at', nyMonthStart(now).toISOString())
    .returns<{ cost_usd: number | string }[]>();
  const spent = (spentRows ?? []).reduce((t, r) => t + Number(r.cost_usd), 0);
  const apiKey = env('ANTHROPIC_API_KEY');
  if (!apiKey || spent >= MONTHLY_LLM_CAP_USD) {
    await log('budget', null);
    return reply({
      outcome: 'budget',
      text: apiKey
        ? 'Questions are paused until the 1st of next month. The Updates and Company screens still show everything Tidings has stored.'
        : 'Questions are not available yet.',
      sources: [],
      remaining,
    });
  }

  const model = env('LLM_MODEL') || DEFAULT_MODEL;
  const client = new Anthropic({ apiKey, maxRetries: 2, timeout: 30_000 });
  let prompt = askPrompt(security.short_name || security.name, symbol, question, sources);
  let answer: Answer | null = null;
  let failure = '';
  let inputTokens = 0;
  let outputTokens = 0;
  for (let attempt = 1; attempt <= 2 && !answer; attempt++) {
    try {
      const response = await client.messages.create({
        model,
        max_tokens: 1024,
        messages: [{ role: 'user', content: prompt }],
        // Low effort: a short answer from given sources needs little thinking.
        output_config: { effort: 'low', format: { type: 'json_schema', schema: ANSWER_SCHEMA } },
      });
      inputTokens += response.usage.input_tokens;
      outputTokens += response.usage.output_tokens;
      if (response.stop_reason === 'refusal' || response.stop_reason === 'max_tokens') {
        failure = response.stop_reason;
        continue;
      }
      const block = response.content.find((b) => b.type === 'text');
      const parsed = JSON.parse(block && block.type === 'text' ? block.text : '{}') as Answer;
      const problem = checkAnswer(parsed, sources);
      if (problem === null) answer = parsed;
      else {
        failure = problem;
        // One retry, told what was wrong.
        prompt = `${prompt}\n\nYour last answer was rejected: ${problem}. Use only numbers that appear in the sources you cite.`;
      }
    } catch (e) {
      failure = e instanceof Error ? e.name : 'error';
    }
  }

  const cost = costUsd(model, inputTokens, outputTokens);
  if (inputTokens + outputTokens > 0) {
    await admin.from('llm_usage').insert({ source: 'ask', model, input_tokens: inputTokens, output_tokens: outputTokens, cost_usd: cost });
  }
  const meta = { model, prompt_version: ASK_PROMPT_VERSION, input_tokens: inputTokens, output_tokens: outputTokens, ...(answer ? {} : { failure }) };

  if (!answer || answer.text.trim() === NO_ANSWER) {
    await log('no_answer', meta);
    return reply({ outcome: 'no_answer', text: NO_ANSWER, sources: [], remaining });
  }
  const cited = sources.filter((s) => answer!.source_ids.includes(s.id));
  await log('answered', { ...meta, source_ids: answer.source_ids });
  return reply({
    outcome: 'answered',
    text: answer.text.trim(),
    sources: cited.map((s) => ({ name: s.name, url: s.url })),
    remaining,
  });
});
