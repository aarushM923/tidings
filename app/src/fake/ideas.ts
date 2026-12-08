// SAMPLE DATA for Phase 1 design work. These are not real model output; the model is built
// in Phase 7 and published in Phase 8. Ideas are the same for every reader (SPEC 11.6).
import type { FactorLine, Idea, ScoreboardPick } from '@/types';

export const IDEAS_MONTH = 'December';
export const PUBLISHED_ON = new Date('2026-12-07T11:00:00Z'); // first Monday, 6:00 AM New York
export const FIRST_PUBLICATION = 'Oct 5, 2026';
export const FIRST_PUBLICATION_DATE = new Date('2026-10-05T12:00:00Z');

type Raw = {
  symbol: string;
  name: string;
  sector: string;
  reason: string;
  entry: number;
  last: number;
  composite: number;
  q: [number, number]; // gross profit per $1 of assets, percentile
  v: [number, number]; // net income per $1 of market value, percentile
  m: [number, number]; // 11-month price change (fraction), percentile
  context: string[];
  risks: string[];
};

const raw: Raw[] = [
  { symbol: 'AVGO', name: 'Broadcom', sector: 'Information Technology', reason: 'High profit on its assets and a strong 12-month price trend', entry: 381.4, last: 384.6, composite: 1.42, q: [0.38, 81], v: [0.031, 44], m: [0.62, 96], context: ['Analyst ratings: 41 positive, 5 neutral, 0 negative', 'No insider purchases in the last 90 days', 'Next earnings Dec 10'], risks: ['Earnings within 14 days', 'Price swings more than most stocks'] },
  { symbol: 'META', name: 'Meta Platforms', sector: 'Communication Services', reason: 'High profit on its assets at a moderate price for its earnings', entry: 698.2, last: 702.1, composite: 1.31, q: [0.52, 90], v: [0.039, 58], m: [0.34, 82], context: ['Analyst ratings: 60 positive, 7 neutral, 1 negative', 'No insider purchases in the last 90 days', 'Next earnings Jan 28'], risks: [] },
  { symbol: 'XOM', name: 'Exxon Mobil', sector: 'Energy', reason: 'Low price for its earnings', entry: 118.9, last: 118.4, composite: 1.18, q: [0.21, 52], v: [0.072, 93], m: [0.18, 66], context: ['Analyst ratings: 14 positive, 12 neutral, 1 negative', '2 insider purchases in the last 90 days', 'Next earnings Jan 30'], risks: [] },
  { symbol: 'GOOGL', name: 'Alphabet Class A', sector: 'Communication Services', reason: 'Balanced: profitable, fairly priced and rising', entry: 295.1, last: 298.3, composite: 1.12, q: [0.44, 86], v: [0.041, 62], m: [0.29, 77], context: ['Analyst ratings: 55 positive, 10 neutral, 0 negative', 'No insider purchases in the last 90 days', 'Next earnings Feb 2'], risks: [] },
  { symbol: 'WMT', name: 'Walmart', sector: 'Consumer Staples', reason: 'High profit on its assets and a steady price trend', entry: 103.9, last: 104.25, composite: 1.04, q: [0.61, 95], v: [0.027, 35], m: [0.31, 79], context: ['Analyst ratings: 39 positive, 4 neutral, 0 negative', 'No insider purchases in the last 90 days', 'Next earnings Feb 19'], risks: [] },
  { symbol: 'CAT', name: 'Caterpillar', sector: 'Industrials', reason: 'Strong 12-month price trend at a fair price', entry: 579.3, last: 586.9, composite: 0.97, q: [0.29, 66], v: [0.046, 70], m: [0.44, 89], context: ['Analyst ratings: 16 positive, 11 neutral, 2 negative', 'No insider purchases in the last 90 days', 'Next earnings Feb 3'], risks: ['Liabilities over 70% of assets'] },
  { symbol: 'NVDA', name: 'Nvidia', sector: 'Information Technology', reason: 'Very high profit on its assets', entry: 184.0, last: 188.25, composite: 0.93, q: [0.71, 98], v: [0.022, 24], m: [0.27, 74], context: ['Analyst ratings: 58 positive, 4 neutral, 1 negative', 'No insider purchases in the last 90 days', 'Next earnings Feb 24'], risks: ['Price swings more than most stocks'] },
  { symbol: 'LLY', name: 'Eli Lilly', sector: 'Health Care', reason: 'High profit on its assets and a strong price trend', entry: 1006.0, last: 1012.3, composite: 0.88, q: [0.48, 88], v: [0.015, 12], m: [0.41, 87], context: ['Analyst ratings: 27 positive, 5 neutral, 1 negative', 'No insider purchases in the last 90 days', 'Next earnings Feb 5'], risks: [] },
  { symbol: 'KO', name: 'Coca-Cola', sector: 'Consumer Staples', reason: 'Steady profits at a fair price', entry: 71.6, last: 71.3, composite: 0.81, q: [0.27, 61], v: [0.043, 65], m: [0.12, 55], context: ['Analyst ratings: 18 positive, 6 neutral, 0 negative', 'No insider purchases in the last 90 days', 'Next earnings Feb 10'], risks: [] },
  { symbol: 'UNH', name: 'UnitedHealth Group', sector: 'Health Care', reason: 'Low price for its earnings after a long fall', entry: 345.5, last: 341.2, composite: 0.77, q: [0.32, 72], v: [0.068, 90], m: [-0.12, 21], context: ['Analyst ratings: 19 positive, 6 neutral, 1 negative', '3 insider purchases in the last 90 days', 'Next earnings Jan 15'], risks: ['Price 25% or more below its 52-week high'] },
];

function factorLines(r: Raw): FactorLine[] {
  const pct = (n: number) => `${Math.round(n * 100)}%`;
  return [
    {
      name: 'Quality',
      text: `Earns $${r.q[0].toFixed(2)} of gross profit per $1 of assets, more than ${r.q[1]}% of companies in the list.`,
      percentile: r.q[1],
    },
    {
      name: 'Value',
      text: `Earns ${(r.v[0] * 100).toFixed(1)} cents of profit per $1 of market value, more than ${r.v[1]}% of companies in the list.`,
      percentile: r.v[1],
    },
    {
      name: 'Momentum',
      text: `Price ${r.m[0] >= 0 ? 'rose' : 'fell'} ${pct(Math.abs(r.m[0]))} from Nov 2025 to Oct 2026, ${r.m[0] >= 0 ? 'more' : 'less'} than ${r.m[0] >= 0 ? r.m[1] : 100 - r.m[1]}% of companies in the list.`,
      percentile: r.m[1],
    },
  ];
}

export const ideas: Idea[] = raw.map((r, i) => ({
  rank: i + 1,
  symbol: r.symbol,
  name: r.name,
  sector: r.sector,
  reason: r.reason,
  entryPrice: r.entry,
  lastPrice: r.last,
  composite: r.composite,
  factors: factorLines(r),
  context: r.context,
  risks: r.risks,
  summary: `${r.name} ranks ${i + 1} of 10 this month with a combined score of ${r.composite.toFixed(2)}. Its strongest factor is ${
    [...factorLines(r)].sort((a, b) => b.percentile - a.percentile)[0]?.name.toLowerCase() ?? 'quality'
  }, where it ranks above ${Math.max(r.q[1], r.v[1], r.m[1])}% of the list.`,
}));

// Portfolio and SPY index values, both starting at 100 on the first publication day.
function indexSeries(days: number, drift: number, seed: number): number[] {
  let v = 100;
  let s = seed;
  const out = [100];
  for (let i = 1; i < days; i++) {
    s = (s * 9301 + 49297) % 233280; // tiny repeatable random sequence
    v *= 1 + drift + (s / 233280 - 0.5) * 0.018;
    out.push(Number(v.toFixed(2)));
  }
  return out;
}

export const scoreboardSeries = {
  portfolio: indexSeries(46, 0.0011, 11),
  spy: indexSeries(46, 0.0007, 29),
};

const pickRow = (month: string, symbol: string, name: string, r: number, spy: number, current: boolean): ScoreboardPick => ({
  month,
  symbol,
  name,
  returnPct: r,
  spyPct: spy,
  current,
});

export const scoreboardPicks: ScoreboardPick[] = [
  ...ideas.map((i) => pickRow('Dec 2026', i.symbol, i.name, i.lastPrice / i.entryPrice - 1, 0.001, true)),
  pickRow('Nov 2026', 'AVGO', 'Broadcom', 0.084, 0.021, false),
  pickRow('Nov 2026', 'META', 'Meta Platforms', 0.052, 0.021, false),
  pickRow('Nov 2026', 'XOM', 'Exxon Mobil', -0.031, 0.021, false),
  pickRow('Nov 2026', 'WMT', 'Walmart', 0.027, 0.021, false),
  pickRow('Nov 2026', 'MCK', 'McKesson', 0.046, 0.021, false),
  pickRow('Nov 2026', 'NVDA', 'Nvidia', -0.064, 0.021, false),
  pickRow('Nov 2026', 'GOOGL', 'Alphabet Class A', 0.038, 0.021, false),
  pickRow('Nov 2026', 'CAT', 'Caterpillar', 0.071, 0.021, false),
  pickRow('Nov 2026', 'ABBV', 'AbbVie', -0.012, 0.021, false),
  pickRow('Nov 2026', 'PG', 'Procter & Gamble', 0.004, 0.021, false),
  pickRow('Oct 2026', 'AVGO', 'Broadcom', 0.112, 0.018, false),
  pickRow('Oct 2026', 'MSFT', 'Microsoft', 0.019, 0.018, false),
  pickRow('Oct 2026', 'XOM', 'Exxon Mobil', 0.025, 0.018, false),
  pickRow('Oct 2026', 'COST', 'Costco Wholesale', -0.022, 0.018, false),
  pickRow('Oct 2026', 'LLY', 'Eli Lilly', 0.091, 0.018, false),
  pickRow('Oct 2026', 'META', 'Meta Platforms', 0.033, 0.018, false),
  pickRow('Oct 2026', 'CAT', 'Caterpillar', -0.041, 0.018, false),
  pickRow('Oct 2026', 'TJX', 'TJX Companies', 0.015, 0.018, false),
  pickRow('Oct 2026', 'MRK', 'Merck', -0.057, 0.018, false),
  pickRow('Oct 2026', 'KO', 'Coca-Cola', 0.008, 0.018, false),
];

// The owner's disclosure on the methodology screen (SPEC 11.6). Filled from a settings row
// later; sample value here.
export const OWNER_HOLDINGS: string[] = [];
