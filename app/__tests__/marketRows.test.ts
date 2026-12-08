// Database rows to screen shapes. The rows are in the form the worker writes them.
import {
  analystsFromEvent,
  type EventRow,
  insiderFromEvent,
  rowsToIntraday,
  rowsToQuotes,
  rowToEarnings,
  rowToEvent,
} from '../src/lib/marketRows';

const price: EventRow = {
  id: 'e1',
  symbol: 'MSFT',
  kind: 'price_move',
  tier: 1,
  occurred_at: '2026-12-08T17:45:00+00:00',
  title: 'Up 3.1% to $472.56',
  summary: 'Microsoft shares rose after Brad Smith outlined a five-point proposal on policy.',
  payload: {
    sources: [{ name: 'Yahoo', url: 'https://finnhub.io/api/news?id=1' }],
    numbers: [
      { label: 'Price', value: '$472.56' },
      { label: 'Previous close', value: '$458.57' },
    ],
    price: '472.56',
    largest_change: '0.0305',
  },
};

test('an event keeps its text, sources and numbers', () => {
  const e = rowToEvent(price);
  expect(e.occurredAt.toISOString()).toBe('2026-12-08T17:45:00.000Z');
  expect(e.tier).toBe(1);
  expect(e.sources).toEqual([{ name: 'Yahoo', url: 'https://finnhub.io/api/news?id=1' }]);
  expect(e.numbers.map((n) => n.label)).toEqual(['Price', 'Previous close']);
});

test('a malformed payload gives empty lists, not a crash', () => {
  const e = rowToEvent({ ...price, payload: { sources: 'x', numbers: [{ label: 1 }] } });
  expect(e.sources).toEqual([]);
  expect(e.numbers).toEqual([]);
  expect(rowToEvent({ ...price, payload: null }).sources).toEqual([]);
});

test('quotes: latest close and previous close, history oldest first', () => {
  const quotes = rowsToQuotes([
    { symbol: 'MSFT', date: '2026-12-08', close: '472.5600', prev_close: '458.5700', fetched_at: '2026-12-08T17:46:00Z' },
    { symbol: 'MSFT', date: '2026-12-07', close: 458.57, prev_close: 455.1, fetched_at: '2026-12-07T21:15:00Z' },
    { symbol: 'SPY', date: '2026-12-08', close: '722.97', prev_close: null, fetched_at: '2026-12-08T17:46:00Z' },
  ]);
  const msft = quotes.MSFT;
  if (!msft) throw new Error('MSFT quote missing');
  expect(msft.close).toBe(472.56);
  expect(msft.prevClose).toBe(458.57);
  // 472.56 / 458.57 - 1 = 0.0305...
  expect(msft.close / msft.prevClose - 1).toBeCloseTo(0.030508, 6);
  expect(msft.history).toEqual([
    { date: '2026-12-07', close: 458.57 },
    { date: '2026-12-08', close: 472.56 },
  ]);
  expect(msft.asOf.toISOString()).toBe('2026-12-08T17:46:00.000Z');
  // No previous close: no day change to show, so no quote.
  expect(quotes.SPY).toBeUndefined();
});

test('earnings date stays on the report day, with its time of day', () => {
  const e = rowToEarnings({ report_date: '2027-01-27', hour: 'amc', eps_estimate: '2.9581', revenue_estimate: null });
  expect(e.date.toISOString().slice(0, 10)).toBe('2027-01-27');
  expect(e.hour).toBe('amc');
  expect(e.epsEstimate).toBe(2.9581);
  expect(e.revenueEstimate).toBeNull();
  expect(rowToEarnings({ report_date: '2027-01-26', hour: null, eps_estimate: null, revenue_estimate: null }).hour).toBeNull();
});

test('insider trades from insider events', () => {
  const row: EventRow = {
    ...price,
    kind: 'insider_sell',
    occurred_at: '2026-12-04T21:00:00Z',
    payload: { role: 'CEO', side: 'sell', value: '9133741.4199', plan_10b5_1: true },
  };
  expect(insiderFromEvent(row)).toEqual({
    date: new Date('2026-12-04T21:00:00Z'),
    who: 'CEO',
    role: 'CEO',
    side: 'sell',
    value: 9133741.4199,
    plan10b5: true,
  });
  expect(insiderFromEvent({ ...row, payload: { ...row.payload, role: 'executive' } })?.role).toBe('Executive');
  expect(insiderFromEvent({ ...row, payload: { side: 'sell' } })).toBeNull();
});

test('analyst counts from the latest analyst event', () => {
  const row: EventRow = {
    ...price,
    kind: 'analyst_trend',
    payload: {
      this_month: { buy: 33, hold: 13, sell: 5 },
      last_month: { buy: 30, hold: 15, sell: 4 },
    },
  };
  expect(analystsFromEvent(row)).toEqual({
    thisMonth: { buy: 33, hold: 13, sell: 5 },
    lastMonth: { buy: 30, hold: 15, sell: 4 },
  });
  expect(analystsFromEvent({ ...row, payload: { this_month: { buy: 1 } } })).toBeNull();
});

describe('rowsToIntraday', () => {
  test('turns rows into points, oldest first, skipping rows without a price', () => {
    const points = rowsToIntraday([
      { at: '2026-12-08T15:00:00+00:00', price: '188.2500' },
      { at: '2026-12-08T14:45:00+00:00', price: 187.1 },
      { at: '2026-12-08T15:15:00+00:00', price: '' },
    ]);
    expect(points.map((p) => [p.at.toISOString(), p.price])).toEqual([
      ['2026-12-08T14:45:00.000Z', 187.1],
      ['2026-12-08T15:00:00.000Z', 188.25],
    ]);
  });
});
