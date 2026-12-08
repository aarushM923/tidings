// SAMPLE DATA for Phase 1 design work. None of these prices, events or filings are real.
// Phase 2 and 3 replace this file with reads from Supabase.
import type { CompanyDetail, IntradayPoint, MarketEvent, Quote, Security } from '@/types';

// A fixed "now" so every screenshot shows the same ages and day headings:
// Tuesday Dec 8, 2026, 4:30 PM in New York.
export const FAKE_NOW = new Date('2026-12-08T21:30:00Z');

// Close time for today's quotes: 4:00 PM in New York.
const CLOSE = new Date('2026-12-08T21:00:00Z');

export const securities: Security[] = [
  { symbol: 'AAPL', name: 'Apple', kind: 'stock', sector: 'Information Technology' },
  { symbol: 'MSFT', name: 'Microsoft', kind: 'stock', sector: 'Information Technology' },
  { symbol: 'NVDA', name: 'Nvidia', kind: 'stock', sector: 'Information Technology' },
  { symbol: 'AMZN', name: 'Amazon.com', kind: 'stock', sector: 'Consumer Discretionary' },
  { symbol: 'GOOGL', name: 'Alphabet Class A', kind: 'stock', sector: 'Communication Services' },
  { symbol: 'JPM', name: 'JPMorgan Chase', kind: 'stock', sector: 'Financials' },
  { symbol: 'INFY', name: 'Infosys', kind: 'adr', sector: 'Information Technology' },
  { symbol: 'HDB', name: 'HDFC Bank', kind: 'adr', sector: 'Financials' },
  { symbol: 'IBN', name: 'ICICI Bank', kind: 'adr', sector: 'Financials' },
  { symbol: 'META', name: 'Meta Platforms', kind: 'stock', sector: 'Communication Services' },
  { symbol: 'AVGO', name: 'Broadcom', kind: 'stock', sector: 'Information Technology' },
  { symbol: 'LLY', name: 'Eli Lilly', kind: 'stock', sector: 'Health Care' },
  { symbol: 'UNH', name: 'UnitedHealth Group', kind: 'stock', sector: 'Health Care' },
  { symbol: 'XOM', name: 'Exxon Mobil', kind: 'stock', sector: 'Energy' },
  { symbol: 'WMT', name: 'Walmart', kind: 'stock', sector: 'Consumer Staples' },
  { symbol: 'KO', name: 'Coca-Cola', kind: 'stock', sector: 'Consumer Staples' },
  { symbol: 'CAT', name: 'Caterpillar', kind: 'stock', sector: 'Industrials' },
  { symbol: 'TSLA', name: 'Tesla', kind: 'stock', sector: 'Consumer Discretionary' },
  { symbol: 'COST', name: 'Costco Wholesale', kind: 'stock', sector: 'Consumer Staples' },
  { symbol: 'SPY', name: 'SPDR S&P 500 ETF', kind: 'etf', sector: 'Fund' },
  { symbol: 'QQQ', name: 'Invesco QQQ Trust', kind: 'etf', sector: 'Fund' },
];

export const DEFAULT_WATCHLIST = ['AAPL', 'MSFT', 'NVDA', 'AMZN', 'INFY', 'HDB', 'JPM'];

// The tickers suggested under the search box in onboarding (SPEC 12.1).
export const SUGGESTED = ['AAPL', 'MSFT', 'NVDA', 'AMZN', 'GOOGL', 'JPM', 'INFY', 'HDB', 'IBN'];

// Small seeded random number generator (mulberry32), so the sample charts look the same
// on every run.
function seeded(seed: number): () => number {
  let a = seed;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// About one year of weekday closes ending at `last`, built backwards as a random walk.
function history(symbol: string, last: number, prev: number): Quote['history'] {
  const rand = seeded([...symbol].reduce((s, c) => s * 31 + c.charCodeAt(0), 7));
  const out: Quote['history'] = [];
  let close = prev;
  const day = new Date('2026-12-08T12:00:00Z');
  out.push({ date: day.toISOString().slice(0, 10), close: last });
  while (out.length < 252) {
    day.setUTCDate(day.getUTCDate() - 1);
    const dow = day.getUTCDay();
    if (dow === 0 || dow === 6) continue; // skip weekends
    out.push({ date: day.toISOString().slice(0, 10), close: Number(close.toFixed(2)) });
    // Step backwards: daily moves of up to about 2%, with a slight upward drift over the year.
    close = close / (1 + (rand() - 0.47) * 0.04);
  }
  return out.reverse();
}

const closes: Record<string, [number, number]> = {
  AAPL: [345.87, 368.7],
  MSFT: [512.4, 509.1],
  NVDA: [188.25, 182.6],
  AMZN: [241.1, 242.9],
  GOOGL: [298.3, 296.0],
  JPM: [318.55, 317.9],
  INFY: [19.42, 19.31],
  HDB: [74.8, 75.95],
  IBN: [33.15, 33.4],
  META: [702.1, 695.5],
  AVGO: [384.6, 379.2],
  LLY: [1012.3, 1004.8],
  UNH: [341.2, 344.0],
  XOM: [118.4, 117.9],
  WMT: [104.25, 103.8],
  KO: [71.3, 71.45],
  CAT: [586.9, 580.1],
  TSLA: [402.5, 410.2],
  COST: [948.0, 951.6],
  SPY: [684.2, 682.9],
  QQQ: [618.4, 615.1],
};

export const quotes: Record<string, Quote> = Object.fromEntries(
  Object.entries(closes).map(([symbol, [close, prevClose]]) => [
    symbol,
    { symbol, close, prevClose, asOf: CLOSE, history: history(symbol, close, prevClose) },
  ]),
);

// Sample 15-minute prices for the last 5 trading days (1D and 1W charts). Each day runs
// from 9:30 AM to 4:00 PM New York time, starting at the day before's close and ending at
// that day's close, with seeded wiggles in between that fade to zero at both ends.
export function intraday(symbol: string): IntradayPoint[] {
  const q = quotes[symbol];
  if (!q) return [];
  const rand = seeded([...symbol].reduce((s, c) => s * 17 + c.charCodeAt(0), 3));
  const days = q.history.slice(-6);
  const out: IntradayPoint[] = [];
  for (let d = 1; d < days.length; d++) {
    const open = days[d - 1]!.close;
    const close = days[d]!.close;
    const steps = 26; // 9:30 to 4:00 in 15-minute steps
    let wiggle = 0;
    for (let k = 0; k <= steps; k++) {
      wiggle += (rand() - 0.5) * open * 0.006;
      const fade = Math.sin((Math.PI * k) / steps); // 0 at the open and the close
      const price = open + ((close - open) * k) / steps + wiggle * fade;
      // 14:30Z is 9:30 AM in New York in winter.
      out.push({ at: new Date(Date.parse(`${days[d]!.date}T14:30:00Z`) + k * 15 * 60 * 1000), price: Number(price.toFixed(2)) });
    }
  }
  return out;
}

const sec = (cik: string) => ({
  name: 'SEC EDGAR',
  url: `https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=${cik}`,
});
const news = (name: string) => ({ name, url: 'https://example.com/sample-article' });

// Times are written in UTC. 14:30Z is 9:30 AM in New York in winter.
export const events: MarketEvent[] = [
  {
    id: 'e1',
    symbol: 'AAPL',
    kind: 'price_move',
    tier: 1,
    occurredAt: new Date('2026-12-08T21:05:00Z'),
    title: 'Down 6.2% after cutting its iPhone forecast',
    summary:
      'Apple fell 6.2% to $345.87 after it lowered its holiday-quarter iPhone sales forecast in a filing before the open.',
    sources: [sec('0000320193'), news('Reuters')],
    numbers: [
      { label: 'Close', value: '$345.87' },
      { label: 'Previous close', value: '$368.70' },
      { label: 'Change', value: '−$22.83 (−6.19%)' },
      { label: 'Your alert level', value: '3%' },
    ],
  },
  {
    id: 'e2',
    symbol: 'AAPL',
    kind: 'filing_8k',
    tier: 2,
    occurredAt: new Date('2026-12-08T13:02:00Z'),
    title: 'Lowered its holiday-quarter iPhone forecast',
    summary:
      'Apple said holiday-quarter iPhone sales will be about 5% lower than it expected in October, citing weaker demand in China.',
    sources: [sec('0000320193')],
    numbers: [
      { label: 'Form', value: '8-K' },
      { label: 'Item', value: '8.01 Other events' },
      { label: 'Filed', value: 'Dec 8, 8:02 AM' },
    ],
  },
  {
    id: 'e3',
    symbol: 'NVDA',
    kind: 'price_move',
    tier: 1,
    occurredAt: new Date('2026-12-08T21:04:00Z'),
    title: 'Up 3.1% after a new data center order',
    summary: 'Nvidia rose 3.1% to $188.25 after a cloud provider announced a large order for its data center chips.',
    sources: [news('Associated Press')],
    numbers: [
      { label: 'Close', value: '$188.25' },
      { label: 'Previous close', value: '$182.60' },
      { label: 'Change', value: '+$5.65 (+3.09%)' },
      { label: 'Your alert level', value: '3%' },
    ],
  },
  {
    id: 'e4',
    symbol: 'MSFT',
    kind: 'filing_8k',
    tier: 1,
    occurredAt: new Date('2026-12-07T22:15:00Z'),
    title: 'CFO steps down; deputy named interim CFO',
    summary:
      'Microsoft said its chief financial officer will leave at the end of January. The deputy CFO will serve as interim CFO while the company searches.',
    sources: [sec('0000789019')],
    numbers: [
      { label: 'Form', value: '8-K' },
      { label: 'Item', value: '5.02 Officer change' },
      { label: 'Filed', value: 'Dec 7, 5:15 PM' },
    ],
  },
  {
    id: 'e5',
    symbol: 'INFY',
    kind: 'filing_6k',
    tier: 2,
    occurredAt: new Date('2026-12-07T12:40:00Z'),
    title: 'Share buyback completed',
    summary: 'Infosys said it finished the share buyback it announced in September, buying back 1.2% of its shares.',
    sources: [sec('0001067491')],
    numbers: [
      { label: 'Form', value: '6-K' },
      { label: 'Shares bought back', value: '1.2% of total' },
    ],
  },
  {
    id: 'e6',
    symbol: 'HDB',
    kind: 'earnings_upcoming',
    tier: 2,
    occurredAt: new Date('2026-12-07T11:00:00Z'),
    title: 'Earnings in 2 trading days, Dec 10',
    summary: 'HDFC Bank reports on Thursday Dec 10. Analysts expect $0.82 a share on $5.1B of revenue.',
    sources: [news('Finnhub earnings calendar')],
    numbers: [
      { label: 'Date', value: 'Thu Dec 10' },
      { label: 'EPS estimate', value: '$0.82' },
      { label: 'Revenue estimate', value: '$5.1B' },
    ],
  },
  {
    id: 'e7',
    symbol: 'JPM',
    kind: 'insider_buy',
    tier: 2,
    occurredAt: new Date('2026-12-04T21:30:00Z'),
    title: 'A director bought $420K of shares',
    summary: 'A JPMorgan Chase director bought 1,320 shares at an average of $318.10 on the open market.',
    sources: [sec('0000019617')],
    numbers: [
      { label: 'Form', value: '4' },
      { label: 'Shares', value: '1,320' },
      { label: 'Average price', value: '$318.10' },
      { label: 'Total', value: '$419,892' },
    ],
  },
  {
    id: 'e8',
    symbol: 'NVDA',
    kind: 'earnings_result',
    tier: 1,
    occurredAt: new Date('2026-12-03T21:20:00Z'),
    title: 'Beat the EPS estimate by 8%',
    summary: 'Beat the EPS estimate by 8% ($1.52 vs $1.41). Revenue $94.9B vs $94.3B expected.',
    sources: [sec('0001045810'), news('Finnhub earnings calendar')],
    numbers: [
      { label: 'EPS', value: '$1.52' },
      { label: 'EPS estimate', value: '$1.41' },
      { label: 'Surprise', value: '+7.8%' },
      { label: 'Revenue', value: '$94.9B' },
      { label: 'Revenue estimate', value: '$94.3B' },
    ],
  },
  {
    id: 'e9',
    symbol: 'AMZN',
    kind: 'insider_sell',
    tier: 3,
    occurredAt: new Date('2026-12-03T22:00:00Z'),
    title: 'An executive sold $6.4M of shares under a 10b5-1 plan',
    summary:
      'An Amazon executive sold 26,500 shares under a 10b5-1 plan, which sets the sale dates in advance.',
    sources: [sec('0001018724')],
    numbers: [
      { label: 'Form', value: '4' },
      { label: 'Shares', value: '26,500' },
      { label: 'Total', value: '$6.4M' },
      { label: 'Planned sale (10b5-1)', value: 'Yes' },
    ],
  },
  {
    id: 'e10',
    symbol: 'MSFT',
    kind: 'analyst_trend',
    tier: 3,
    occurredAt: new Date('2026-12-01T13:00:00Z'),
    title: 'Analysts rate it 52 buy, 5 hold, 0 sell',
    summary: 'Analysts rate it 52 buy, 5 hold, 0 sell, against 50 buy, 6 hold, 1 sell last month.',
    sources: [news('Finnhub recommendation trends')],
    numbers: [
      { label: 'This month', value: '52 buy, 5 hold, 0 sell' },
      { label: 'Last month', value: '50 buy, 6 hold, 1 sell' },
    ],
  },
];

export const details: Record<string, CompanyDetail> = {
  AAPL: {
    symbol: 'AAPL',
    nextEarnings: { date: new Date('2027-01-28T21:30:00Z'), epsEstimate: 2.61, revenueEstimate: 138.4e9 },
    insiders: [
      { date: new Date('2026-11-20T21:00:00Z'), who: 'Executive', role: 'SVP', side: 'sell', value: 3.1e6, plan10b5: true },
    ],
    analysts: { thisMonth: { buy: 32, hold: 8, sell: 1 }, lastMonth: { buy: 30, hold: 9, sell: 2 } },
  },
  MSFT: {
    symbol: 'MSFT',
    nextEarnings: { date: new Date('2027-01-27T21:30:00Z'), epsEstimate: 3.92, revenueEstimate: 81.2e9 },
    insiders: [],
    analysts: { thisMonth: { buy: 52, hold: 5, sell: 0 }, lastMonth: { buy: 50, hold: 6, sell: 1 } },
  },
  NVDA: {
    symbol: 'NVDA',
    nextEarnings: { date: new Date('2027-02-24T21:20:00Z'), epsEstimate: 1.68, revenueEstimate: 101.5e9 },
    insiders: [
      { date: new Date('2026-11-12T21:00:00Z'), who: 'Director', role: 'Director', side: 'sell', value: 12.4e6, plan10b5: true },
    ],
    analysts: { thisMonth: { buy: 58, hold: 4, sell: 1 }, lastMonth: { buy: 57, hold: 5, sell: 1 } },
  },
  AMZN: {
    symbol: 'AMZN',
    nextEarnings: { date: new Date('2027-02-04T21:30:00Z'), epsEstimate: 1.95, revenueEstimate: 205.1e9 },
    insiders: [
      { date: new Date('2026-12-03T22:00:00Z'), who: 'Executive', role: 'CEO of a business unit', side: 'sell', value: 6.4e6, plan10b5: true },
    ],
    analysts: { thisMonth: { buy: 61, hold: 3, sell: 0 }, lastMonth: { buy: 60, hold: 4, sell: 0 } },
  },
  JPM: {
    symbol: 'JPM',
    nextEarnings: { date: new Date('2027-01-13T11:45:00Z'), epsEstimate: 5.12, revenueEstimate: 46.8e9 },
    insiders: [
      { date: new Date('2026-12-04T21:30:00Z'), who: 'Director', role: 'Director', side: 'buy', value: 419_892, plan10b5: false },
    ],
    analysts: { thisMonth: { buy: 17, hold: 9, sell: 2 }, lastMonth: { buy: 16, hold: 10, sell: 2 } },
  },
  INFY: {
    symbol: 'INFY',
    nextEarnings: { date: new Date('2027-01-15T11:00:00Z'), epsEstimate: 0.21, revenueEstimate: 5.0e9 },
    insiders: [],
    analysts: { thisMonth: { buy: 21, hold: 12, sell: 4 }, lastMonth: { buy: 20, hold: 13, sell: 4 } },
  },
  HDB: {
    symbol: 'HDB',
    nextEarnings: { date: new Date('2026-12-10T11:00:00Z'), epsEstimate: 0.82, revenueEstimate: 5.1e9 },
    insiders: [],
    analysts: { thisMonth: { buy: 38, hold: 3, sell: 0 }, lastMonth: { buy: 37, hold: 4, sell: 0 } },
  },
};

export function securityFor(symbol: string): Security | undefined {
  return securities.find((s) => s.symbol === symbol);
}

// Search by ticker or name. Tickers that start with the query come first.
export function searchSecurities(query: string): Security[] {
  const q = query.trim().toUpperCase();
  if (!q) return [];
  const starts = securities.filter((s) => s.symbol.startsWith(q));
  const rest = securities.filter((s) => !s.symbol.startsWith(q) && s.name.toUpperCase().includes(q));
  return [...starts, ...rest].slice(0, 20);
}
