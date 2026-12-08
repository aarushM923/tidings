// The logic of the ask function (SPEC 13, Phase 10), kept apart from the server code so Jest
// can test it. The function answers a question about one company using only what Tidings
// has stored: its events, filing excerpts and SEC numbers. Every answer cites the numbered
// sources it used, and is checked before it is shown.

export const ASK_PROMPT_VERSION = 'ASK_V1';
export const DAILY_LIMIT = 20;
export const MONTHLY_LLM_CAP_USD = 20; // SPEC 16, shared with the worker
export const MAX_ANSWER_WORDS = 80;
export const MAX_QUESTION_CHARS = 300;
export const NO_ANSWER = 'Tidings has nothing stored that answers this question.';

// Dollars per million tokens. Same table as worker/tidings/llm/budget.py.
export const PRICES: Record<string, { input: number; output: number }> = {
  'claude-haiku-5-5': { input: 0.1, output: 0.5 },
};
const UNKNOWN_MODEL = { input: 5, output: 25 }; // counts high, so an unknown model hits the cap early

export function costUsd(model: string, inputTokens: number, outputTokens: number): number {
  const p = PRICES[model] ?? UNKNOWN_MODEL;
  return (inputTokens * p.input + outputTokens * p.output) / 1_000_000;
}

// --- Questions Tidings does not answer --------------------------------------------------

// Asking what to do with the stock, or where its price is going.
// Asking what to do with the stock, or where its price is going. A question about what
// insiders bought or sold is a fact and is answered.
const ADVICE_RE = new RegExp(
  [
    '\\bshould (i|we|you)\\b',
    '\\b(buy|sell|hold)( it| this| now|ing it| or (buy|sell|hold))\\b',
    '\\btime to (buy|sell|get in|get out)\\b',
    '\\bgood (buy|investment|time)\\b',
    '\\bworth (buying|it|investing)\\b',
    '\\binvest in\\b',
    '\\bprice target\\b',
    '\\bgo(ing)? (up|down)\\b',
    '\\bwill (it|the stock|the price|shares|the shares) (rise|fall|go|drop|climb|recover)\\b',
    '\\b(under|over)valued\\b',
  ].join('|'),
  'i',
);

export function isAdviceQuestion(question: string): boolean {
  return ADVICE_RE.test(question);
}

export function declineText(facts: string[]): string {
  const head =
    "Tidings does not say whether to buy, sell or hold, or where a price is going. Here is what happened recently:";
  return facts.length ? `${head}\n${facts.map((f) => `- ${f}`).join('\n')}` : `${head}\n- Nothing in the last 90 days.`;
}

// --- Sources ---------------------------------------------------------------------------

export type Source = { id: number; name: string; url: string | null; text: string };

export type EventIn = { title: string; summary: string; occurred_at: string; source_urls: string[] };
export type FilingIn = { form: string; filed_at: string; url: string; text_excerpt: string | null };
export type FactIn = { concept: string; period_end: string; fiscal_period: string | null; value: number | string; form: string };
export type QuoteIn = { date: string; close: number | string };

const CONCEPT_LABEL: Record<string, string> = {
  Revenues: 'Revenue',
  RevenueFromContractWithCustomerExcludingAssessedTax: 'Revenue',
  GrossProfit: 'Gross profit',
  NetIncomeLoss: 'Net income',
  Assets: 'Total assets',
  Liabilities: 'Total liabilities',
};

const FILING_CHARS = 4000; // per filing, so the prompt stays small

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

// "2026-11-03..." -> "Nov 3, 2026". Dates are written out so a day in an answer can be
// checked against the sources (the number check skips the parts of "2026-11-03").
export function dayLabel(iso: string): string {
  const [y, m, d] = iso.slice(0, 10).split('-');
  return `${MONTHS[Number(m) - 1]} ${Number(d)}, ${y}`;
}

export function money(value: number): string {
  const abs = Math.abs(value);
  const sign = value < 0 ? '-' : '';
  if (abs >= 1e9) return `${sign}$${(abs / 1e9).toFixed(1)} billion`;
  if (abs >= 1e6) return `${sign}$${(abs / 1e6).toFixed(1)} million`;
  return `${sign}$${abs.toLocaleString('en-US')}`;
}

// Everything the model may use, numbered from 1. Events newest first, then filings, then
// the SEC numbers, then the price.
export function buildSources(
  events: EventIn[],
  filings: FilingIn[],
  facts: FactIn[],
  quotes: QuoteIn[],
): Source[] {
  const out: Omit<Source, 'id'>[] = [];
  for (const e of events) {
    const day = dayLabel(e.occurred_at);
    out.push({ name: `${e.title} (${day})`, url: e.source_urls[0] ?? null, text: `${day}: ${e.title}. ${e.summary}` });
  }
  for (const f of filings) {
    if (!f.text_excerpt) continue;
    const day = dayLabel(f.filed_at);
    out.push({ name: `${f.form} filed ${day}`, url: f.url, text: `${f.form} filed ${day}: ${f.text_excerpt.slice(0, FILING_CHARS)}` });
  }
  if (facts.length) {
    const lines = facts.map((x) => {
      const label = CONCEPT_LABEL[x.concept] ?? x.concept;
      const period = x.fiscal_period === 'FY' || !x.fiscal_period ? 'fiscal year' : x.fiscal_period;
      return `${label} for the ${period} ending ${dayLabel(x.period_end)}: ${money(Number(x.value))} (${x.form})`;
    });
    out.push({ name: 'SEC financial data', url: null, text: lines.join('. ') });
  }
  if (quotes.length) {
    const closes = quotes.map((q) => Number(q.close));
    const last = quotes[quotes.length - 1]!;
    out.push({
      name: 'Daily closing prices',
      url: null,
      text: `Last close ${dayLabel(last.date)}: $${Number(last.close).toFixed(2)}. Since ${dayLabel(quotes[0]!.date)}, the highest close was $${Math.max(...closes).toFixed(2)} and the lowest $${Math.min(...closes).toFixed(2)}.`,
    });
  }
  return out.map((s, i) => ({ ...s, id: i + 1 }));
}

export function askPrompt(company: string, symbol: string, question: string, sources: Source[]): string {
  return [
    `You answer an investor's question about ${company} (${symbol}) in at most 3 sentences and ${MAX_ANSWER_WORDS} words.`,
    'Use only the numbered sources below. If they do not answer the question, return the text',
    `"${NO_ANSWER}" and an empty list.`,
    'Plain words. No opinions, no predictions, and never say whether to buy, sell or hold.',
    'Return JSON with fields text and source_ids, where source_ids are the source numbers you used.',
    '',
    'Sources:',
    sources.map((s) => `[${s.id}] ${s.text}`).join('\n'),
    '',
    `Question: ${question}`,
  ].join('\n');
}

// --- Checking an answer -------------------------------------------------------------------

export type Answer = { text: string; source_ids: number[] };

const ADVICE_WORDS_RE = /\b(buy|sell|you should|we recommend|recommend|guaranteed?|price target|will (rise|fall|go up|go down))\b/i;

// A number that is not part of a name, the same pattern as the worker's grounding check:
// "Q3", "8-K" and "10b5-1" are labels and are skipped. Groups: 1 whole part, 2 decimals,
// 3 short scale ("$4.5M"), 4 scale word ("$4.5 million").
const NUMBER_RE =
  /(?<![A-Za-z0-9.])(?<![A-Za-z0-9]-)\$?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(?:([KMBT])\b|(?![0-9A-Za-z]|-[A-Za-z])\s*%?(?:\s*(trillion|billion|million|thousand)\b)?)/gi;
const SCALES: Record<string, number> = { thousand: 1e3, million: 1e6, billion: 1e9, trillion: 1e12, k: 1e3, m: 1e6, b: 1e9, t: 1e12 };

// Every number in the text, with big-number words applied: "$13 billion" gives both 13 and
// 13,000,000,000, so either form in a source can back it. Rounded to avoid float noise.
export function numbersIn(text: string): Set<number> {
  const found = new Set<number>();
  const round = (n: number) => Math.round(n * 1000) / 1000;
  for (const m of text.matchAll(NUMBER_RE)) {
    const value = Number(m[1]!.replace(/,/g, '') + (m[2] ?? ''));
    found.add(round(value));
    const word = m[3] ?? m[4];
    if (word) found.add(round(value * SCALES[word.toLowerCase()]!));
  }
  return found;
}

// A reason it fails, or null when it passes. The same checks as the worker's grounding
// (worker/tidings/llm/grounding.py): cited sources exist, every number appears in a cited
// source, short enough, and no advice words.
export function checkAnswer(answer: Answer, sources: Source[]): string | null {
  if (typeof answer.text !== 'string' || !Array.isArray(answer.source_ids)) return 'bad shape';
  const text = answer.text.trim();
  if (text === NO_ANSWER) return null;
  if (!text) return 'empty';
  if (text.split(/\s+/).length > MAX_ANSWER_WORDS) return 'too long';
  if (ADVICE_WORDS_RE.test(text)) return 'advice words';
  if (answer.source_ids.length === 0) return 'no sources';
  const byId = new Map(sources.map((s) => [s.id, s]));
  if (answer.source_ids.some((id) => !byId.has(id))) return 'unknown source';
  const allowed = new Set<number>();
  for (const id of answer.source_ids) for (const n of numbersIn(byId.get(id)!.text)) allowed.add(n);
  for (const n of numbersIn(text)) if (!allowed.has(n)) return `number ${n} is not in the cited sources`;
  return null;
}

// --- Time -----------------------------------------------------------------------------------

// Midnight in New York at the start of `now`'s New York day, or of its month, as a UTC Date.
function nyMidnight(now: Date, firstOfMonth: boolean): Date {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat('en-US', { timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit' })
      .formatToParts(now)
      .map((p) => [p.type, p.value]),
  );
  const day = firstOfMonth ? '01' : parts.day;
  // Try both possible offsets (-5 standard, -4 daylight) and keep the one that is midnight.
  for (const offset of ['-05:00', '-04:00']) {
    const d = new Date(`${parts.year}-${parts.month}-${day}T00:00:00${offset}`);
    const hour = new Intl.DateTimeFormat('en-US', { timeZone: 'America/New_York', hour: '2-digit', hourCycle: 'h23' }).format(d);
    if (hour === '00') return d;
  }
  throw new Error('no New York midnight found');
}

export const nyDayStart = (now: Date) => nyMidnight(now, false);
export const nyMonthStart = (now: Date) => nyMidnight(now, true);
