// The instant part of filling a newly added stock (stock-added function). It turns Tiingo
// and Finnhub answers into the same rows the worker writes, so whichever writes first, the
// other finds the row already there and changes nothing:
//   closes:   worker/tidings/backfill.py (with_prev_close) and market/tiingo.py (parse_daily)
//   quote:    worker/tidings/tick.py (_price_step) and market/finnhub.py (parse_quote)
//   ratings:  worker/tidings/events/analyst.py (build_analyst_event)
//   earnings: worker/tidings/store.py (save_earnings) and market/finnhub.py (parse_earnings)
// Pure functions only: no network, so the tests in app/__tests__/catchupFunction.test.ts can
// check them with hand-made values.

export const YEAR_DAYS = 370; // backfill.YEAR: a year plus a few days
export const MIN_CLOSES = 200; // backfill.MIN_CLOSES: fewer means the history is missing
export const RESULTS_LOOKBACK_DAYS = 4; // earnings_job.RESULTS_LOOKBACK
export const NEXT_DATE_AHEAD_DAYS = 120; // earnings_job.NEXT_DATE_AHEAD

/** The New York calendar day of a moment, as YYYY-MM-DD. */
export function nyDate(at: Date): string {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: 'America/New_York',
  }).format(at);
}

/** A YYYY-MM-DD day moved by some days. */
export function addDays(day: string, days: number): string {
  const d = new Date(`${day}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

/** Tiingo writes share classes with a dash: BRK.B is BRK-B. */
export function tiingoTicker(symbol: string): string {
  return symbol.replace('.', '-');
}

/** A number as the text Postgres numeric gets. String() keeps 250.2 as "250.2". */
const num = (v: unknown): string | null =>
  typeof v === 'number' && Number.isFinite(v)
    ? String(v)
    : typeof v === 'string' && v !== '' && Number.isFinite(Number(v))
      ? v
      : null;

export type CloseRow = {
  symbol: string;
  date: string;
  close: string;
  prev_close: string | null;
};

/** Tiingo daily rows to quotes_daily rows, oldest first, each with the day before's close.
 * Rows without a positive close are skipped, as in parse_daily. */
export function closeRows(symbol: string, data: unknown): CloseRow[] {
  const rows = (Array.isArray(data) ? data : [])
    .map((r) => ({
      date: String(r?.date ?? '').slice(0, 10),
      close: num(r?.close),
    }))
    .filter(
      (r): r is { date: string; close: string } =>
        /^\d{4}-\d{2}-\d{2}$/.test(r.date) && r.close !== null && Number(r.close) > 0,
    )
    .sort((a, b) => a.date.localeCompare(b.date));
  let prev: string | null = null;
  return rows.map((r) => {
    const out = { symbol, date: r.date, close: r.close, prev_close: prev };
    prev = r.close;
    return out;
  });
}

export type QuoteRows = {
  daily: CloseRow & { prev_close: string };
  intraday: { symbol: string; at: string; price: string };
};

/** Finnhub /quote to today's quotes_daily row and an intraday point. Finnhub answers an
 * unknown symbol with zeros, which gives null. */
export function quoteRows(symbol: string, data: unknown): QuoteRows | null {
  const q = (data ?? {}) as Record<string, unknown>;
  const price = num(q.c);
  const prev = num(q.pc);
  const t = typeof q.t === 'number' ? q.t : 0;
  if (!price || !prev || Number(price) === 0 || Number(prev) === 0 || !t) return null;
  const at = new Date(t * 1000);
  return {
    daily: { symbol, date: nyDate(at), close: price, prev_close: prev },
    intraday: { symbol, at: at.toISOString(), price },
  };
}

type Counts = { buy: number; hold: number; sell: number };
const int = (v: unknown) => (typeof v === 'number' && Number.isFinite(v) ? Math.trunc(v) : 0);

/** Strong buy counts as buy and strong sell as sell, so the line stays short. */
function counts(r: Record<string, unknown>): Counts {
  return {
    buy: int(r.strongBuy) + int(r.buy),
    hold: int(r.hold),
    sell: int(r.sell) + int(r.strongSell),
  };
}

const ANALYST_SOURCE = {
  name: 'Finnhub recommendation trends',
  url: 'https://finnhub.io/docs/api/recommendation-trends',
};

/** The analyst_trend event for the newest month against the month before, exactly as
 * build_analyst_event writes it. Needs two months. */
export function analystEvent(symbol: string, data: unknown, now: Date) {
  const recs = (Array.isArray(data) ? data : [])
    .filter((r) => r?.symbol && /^\d{4}-\d{2}-\d{2}$/.test(String(r?.period ?? '')))
    .sort((a, b) => String(b.period).localeCompare(String(a.period)));
  if (recs.length < 2) return null;
  const [thisMonth, lastMonth] = [recs[0], recs[1]];
  const t = counts(thisMonth);
  const l = counts(lastMonth);
  const line = `Analysts rate it ${t.buy} buy, ${t.hold} hold, ${t.sell} sell`;
  const period = String(thisMonth.period);
  return {
    symbol,
    kind: 'analyst_trend',
    tier: 3,
    occurred_at: now.toISOString(),
    title: line,
    summary: `${line}, against ${l.buy} buy, ${l.hold} hold, ${l.sell} sell last month.`,
    source_urls: [ANALYST_SOURCE.url],
    payload: {
      sources: [ANALYST_SOURCE],
      numbers: [
        {
          label: 'This month',
          value: `${t.buy} buy, ${t.hold} hold, ${t.sell} sell`,
        },
        {
          label: 'Last month',
          value: `${l.buy} buy, ${l.hold} hold, ${l.sell} sell`,
        },
      ],
      period,
      this_month: t,
      last_month: l,
    },
    dedupe_key: `analyst_trend:${symbol}:${period}`,
    llm_meta: null,
  };
}

/** Finnhub /calendar/earnings to earnings_calendar rows for this symbol. */
export function earningsRows(symbol: string, data: unknown, now: Date) {
  const rows = ((data as { earningsCalendar?: unknown })?.earningsCalendar ?? []) as Record<string, unknown>[];
  return (Array.isArray(rows) ? rows : [])
    .filter((r) => r?.symbol === symbol && /^\d{4}-\d{2}-\d{2}$/.test(String(r?.date ?? '')))
    .map((r) => ({
      symbol,
      year: int(r.year),
      quarter: int(r.quarter),
      report_date: String(r.date),
      hour: typeof r.hour === 'string' && r.hour !== '' ? r.hour : null, // "" means unknown
      eps_estimate: num(r.epsEstimate),
      eps_actual: num(r.epsActual),
      revenue_estimate: num(r.revenueEstimate),
      revenue_actual: num(r.revenueActual),
      updated_at: now.toISOString(),
    }));
}
