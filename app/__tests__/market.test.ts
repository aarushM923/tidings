// Hand-checked values for the watchlist and chart calculations.
import { guideValues, linePath, niceTicks, tickLabel, valueRange, xFor, yFor } from '../src/lib/chart';
import { dayChange, groupByDay, lastDays, pickLead, sortSymbols, symbolsToFill } from '../src/lib/market';
import { stocksButtonLabel } from '../src/lib/onboarding';
import { toE164US } from '../src/lib/validate';
import type { MarketEvent, Quote } from '../src/types';

const q = (close: number, prevClose: number): Quote => ({
  symbol: 'X',
  close,
  prevClose,
  asOf: new Date(0),
  history: [],
});

test('day change is close over previous close minus one', () => {
  // (110 - 100) / 100 = 0.10
  expect(dayChange(q(110, 100))).toBeCloseTo(0.1, 12);
  // (95 - 100) / 100 = -0.05
  expect(dayChange(q(95, 100))).toBeCloseTo(-0.05, 12);
});

test('watchlist sorts by size of move, up or down, then A to Z', () => {
  const quotes = { AAA: q(101, 100), BBB: q(94, 100), CCC: q(103, 100), DDD: undefined };
  // Moves: AAA 1%, BBB 6%, CCC 3%, DDD unknown (last).
  expect(sortSymbols(['AAA', 'BBB', 'CCC', 'DDD'], quotes, 'move')).toEqual(['BBB', 'CCC', 'AAA', 'DDD']);
  expect(sortSymbols(['CCC', 'AAA', 'BBB'], quotes, 'az')).toEqual(['AAA', 'BBB', 'CCC']);
});

test('events are grouped under day headings, newest first', () => {
  const ev = (id: string, iso: string): MarketEvent => ({
    id,
    symbol: 'X',
    kind: 'price_move',
    tier: 1,
    occurredAt: new Date(iso),
    title: id,
    summary: '',
    sources: [],
    numbers: [],
  });
  const groups = groupByDay(
    [ev('a', '2026-12-07T10:00:00Z'), ev('b', '2026-12-08T10:00:00Z'), ev('c', '2026-12-08T15:00:00Z')],
    (d) => d.toISOString().slice(0, 10),
  );
  expect(groups).toEqual([
    { title: '2026-12-08', data: [expect.objectContaining({ id: 'c' }), expect.objectContaining({ id: 'b' })] },
    { title: '2026-12-07', data: [expect.objectContaining({ id: 'a' })] },
  ]);
});

test('the lead story is the newest important event from today', () => {
  const ev = (id: string, tier: 1 | 2 | 3, iso: string): MarketEvent => ({
    id,
    symbol: 'X',
    kind: 'price_move',
    tier,
    occurredAt: new Date(iso),
    title: id,
    summary: '',
    sources: [],
    numbers: [],
  });
  const isToday = (d: Date) => d.toISOString().startsWith('2026-12-08');
  const list = [
    ev('old-important', 1, '2026-12-07T20:00:00Z'),
    ev('today-early', 1, '2026-12-08T14:00:00Z'),
    ev('today-late', 1, '2026-12-08T20:00:00Z'),
    ev('today-minor', 2, '2026-12-08T21:00:00Z'),
  ];
  expect(pickLead(list, isToday)?.id).toBe('today-late');
  // Nothing important today means no lead story.
  expect(pickLead([ev('a', 2, '2026-12-08T14:00:00Z'), list[0]!], isToday)).toBeUndefined();
});

test('last N days keeps only dates after the cutoff', () => {
  const h = [{ date: '2026-11-07' }, { date: '2026-11-08' }, { date: '2026-11-09' }, { date: '2026-12-08' }];
  // 30 days before Dec 8 is Nov 8, which is excluded; Nov 9 and later are kept.
  expect(lastDays(h, 30, '2026-12-08')).toEqual([{ date: '2026-11-09' }, { date: '2026-12-08' }]);
});

describe('chart math', () => {
  test('range pads 15% below and 5% above', () => {
    // min 100, max 200, span 100 -> 85 to 205
    expect(valueRange([[100, 150], [200]])).toEqual({ min: 85, max: 205 });
  });

  test('a flat line gets room on both sides', () => {
    // 50 becomes 49..51, span 2 -> 48.7 to 51.1
    const r = valueRange([[50, 50]]);
    expect(r.min).toBeCloseTo(48.7, 10);
    expect(r.max).toBeCloseTo(51.1, 10);
  });

  test('the price scale uses round prices inside the range', () => {
    // Steps of 10 give only $350 and $360, so the next step down, 5, is used.
    expect(niceTicks({ min: 341.2, max: 364.03 })).toEqual({ ticks: [345, 350, 355, 360], step: 5 });
    // Steps of 5 give $100 and $105; 2.5 gives four labels.
    expect(niceTicks({ min: 100, max: 109 })).toEqual({ ticks: [100, 102.5, 105, 107.5], step: 2.5 });
    // A cheap stock: 0.5 and 0.25 give one or two labels, 0.2 gives three.
    expect(niceTicks({ min: 4.1, max: 4.7 })).toEqual({ ticks: [4.2, 4.4, 4.6], step: 0.2 });
    // A wide range keeps big round steps: $100 to $400 in steps of 100.
    expect(niceTicks({ min: 90, max: 410 })).toEqual({ ticks: [100, 200, 300, 400], step: 100 });
    expect(niceTicks({ min: 5, max: 5 }).ticks).toEqual([5]);
  });

  test('price scale labels keep cents only when the steps need them', () => {
    expect(tickLabel(350, 10)).toBe('$350');
    expect(tickLabel(1250, 50)).toBe('$1,250');
    expect(tickLabel(102.5, 2.5)).toBe('$102.50');
    expect(tickLabel(4.2, 0.2)).toBe('$4.20');
  });

  test('guides are at bottom, middle and top', () => {
    expect(guideValues({ min: 0, max: 10 })).toEqual([0, 5, 10]);
  });

  test('values map to pixels inside the box', () => {
    const box = { width: 110, height: 120, top: 10, bottom: 10, left: 0, right: 10 };
    const range = { min: 0, max: 100 };
    // Plot area is 100 wide and 100 tall, starting 10 from the top.
    expect(yFor(100, range, box)).toBe(10);
    expect(yFor(0, range, box)).toBe(110);
    expect(yFor(25, range, box)).toBe(85);
    expect(xFor(0, 3, box)).toBe(0);
    expect(xFor(2, 3, box)).toBe(100);
    expect(linePath([0, 50, 100], range, box)).toBe('M0.0,110.0 L50.0,60.0 L100.0,10.0');
  });
});

test('the add-stocks button explains why 3 stocks help', () => {
  expect(stocksButtonLabel(0)).toBe('Add at least 3 to get useful updates');
  expect(stocksButtonLabel(2)).toBe('Add at least 3 to get useful updates');
  expect(stocksButtonLabel(3)).toBe('Continue with 3 stocks');
});

test('US phone numbers become E.164', () => {
  expect(toE164US('(415) 555-0123')).toBe('+14155550123');
  expect(toE164US('1 415 555 0123')).toBe('+14155550123');
  expect(toE164US('415555012')).toBeNull(); // 9 digits
  expect(toE164US('(015) 555-0123')).toBeNull(); // area code cannot start with 0
});

describe('stocks the server should fill', () => {
  it('are the watchlist stocks with no price stored, in watchlist order', () => {
    // FATE was added before the fill was live: no closes at all.
    const quotes = { AAPL: q(278, 280), FATE: undefined };
    expect(symbolsToFill(['FATE', 'AAPL', 'HELE'], quotes)).toEqual(['FATE', 'HELE']);
    expect(symbolsToFill(['AAPL'], quotes)).toEqual([]);
  });
});
