// The instant fill in the stock-added function (supabase/functions/_shared/catchup.ts) must
// write exactly what the worker writes. Expected values are worked out by hand and match
// worker/tests/unit/test_catchup.py and the worker's event text.
import {
  addDays,
  analystEvent,
  closeRows,
  earningsRows,
  nyDate,
  quoteRows,
  tiingoTicker,
} from '../../supabase/functions/_shared/catchup';

const NOW = new Date('2026-12-09T01:55:00Z'); // Tuesday 20:55 in New York

test('days are New York days', () => {
  expect(nyDate(NOW)).toBe('2026-12-08');
  expect(addDays('2026-12-08', -370)).toBe('2025-12-03'); // the same start the backfill used
  expect(addDays('2026-12-08', 120)).toBe('2027-04-07');
  expect(tiingoTicker('BRK.B')).toBe('BRK-B');
});

test('closes carry the day before, oldest first, bad rows skipped', () => {
  const rows = closeRows('BRLT', [
    { date: '2026-12-08T00:00:00.000Z', close: 2.31 },
    { date: '2026-12-04T00:00:00.000Z', close: 2.2 },
    { date: '2026-12-07T00:00:00.000Z', close: 0 }, // not a real close
    { date: '2026-12-05T00:00:00.000Z', close: null },
  ]);
  expect(rows).toEqual([
    { symbol: 'BRLT', date: '2026-12-04', close: '2.2', prev_close: null },
    { symbol: 'BRLT', date: '2026-12-08', close: '2.31', prev_close: '2.2' },
  ]);
  expect(closeRows('BRLT', { detail: 'Error' })).toEqual([]);
});

test('a quote becomes the row for its own New York day', () => {
  // t = 1765227600 is 2025-12-08 21:00 UTC, 16:00 in New York.
  const q = quoteRows('BRLT', { c: 2.31, pc: 2.25, t: 1765227600 });
  expect(q).toEqual({
    daily: {
      symbol: 'BRLT',
      date: '2025-12-08',
      close: '2.31',
      prev_close: '2.25',
    },
    intraday: { symbol: 'BRLT', at: '2025-12-08T21:00:00.000Z', price: '2.31' },
  });
  expect(quoteRows('ZZZZ', { c: 0, pc: 0, t: 0 })).toBeNull(); // Finnhub's unknown symbol
});

test('the ratings event matches the worker word for word', () => {
  const e = analystEvent(
    'MSFT',
    [
      {
        symbol: 'MSFT',
        period: '2026-11-01',
        strongBuy: 0,
        buy: 48,
        hold: 8,
        sell: 1,
        strongSell: 0,
      },
      {
        symbol: 'MSFT',
        period: '2026-12-01',
        strongBuy: 0,
        buy: 50,
        hold: 6,
        sell: 1,
        strongSell: 0,
      },
    ],
    NOW,
  );
  expect(e?.dedupe_key).toBe('analyst_trend:MSFT:2026-12-01');
  expect(e?.summary).toBe('Analysts rate it 50 buy, 6 hold, 1 sell, against 48 buy, 8 hold, 1 sell last month.');
  expect(e?.title).toBe('Analysts rate it 50 buy, 6 hold, 1 sell');
  expect(e?.tier).toBe(3);
  expect(e?.payload.numbers).toEqual([
    { label: 'This month', value: '50 buy, 6 hold, 1 sell' },
    { label: 'Last month', value: '48 buy, 8 hold, 1 sell' },
  ]);
  // Strong buy counts as buy, strong sell as sell: 3 + 5 buy, 2 + 1 sell.
  const folded = analystEvent(
    'X',
    [
      {
        symbol: 'X',
        period: '2026-12-01',
        strongBuy: 3,
        buy: 5,
        hold: 4,
        sell: 2,
        strongSell: 1,
      },
      {
        symbol: 'X',
        period: '2026-11-01',
        strongBuy: 0,
        buy: 0,
        hold: 0,
        sell: 0,
        strongSell: 0,
      },
    ],
    NOW,
  );
  expect(folded?.title).toBe('Analysts rate it 8 buy, 4 hold, 3 sell');
  expect(analystEvent('BRLT', [{ symbol: 'BRLT', period: '2026-12-01', buy: 2 }], NOW)).toBeNull(); // one month only
});

test('earnings rows keep only this stock, unknown time of day stored as empty', () => {
  const rows = earningsRows(
    'MSFT',
    {
      earningsCalendar: [
        {
          symbol: 'MSFT',
          date: '2027-01-27',
          hour: '',
          year: 2027,
          quarter: 2,
          epsEstimate: 3.9,
          epsActual: null,
        },
        {
          symbol: 'AAPL',
          date: '2027-01-28',
          hour: 'amc',
          year: 2027,
          quarter: 1,
        },
      ],
    },
    NOW,
  );
  expect(rows).toHaveLength(1);
  expect(rows[0]).toMatchObject({
    symbol: 'MSFT',
    report_date: '2027-01-27',
    hour: null,
    year: 2027,
    quarter: 2,
    eps_estimate: '3.9',
    eps_actual: null,
  });
});
