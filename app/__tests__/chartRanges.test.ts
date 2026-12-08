// The Company chart's ranges, drag position and event dots, with hand-checked values.
import { moveFraction } from '../src/components/EventCard';
import { buildRange, indexAt, markersFor } from '../src/lib/chartRanges';
import type { IntradayPoint, MarketEvent, Quote } from '../src/types';

const NOW = new Date('2026-12-08T21:30:00Z'); // 4:30 PM in New York

function quote(history: [string, number][], prevClose = 100): Quote {
  const close = history[history.length - 1]?.[1] ?? 0;
  return {
    symbol: 'TEST',
    close,
    prevClose,
    asOf: new Date('2026-12-08T21:00:00Z'),
    history: history.map(([date, c]) => ({ date, close: c })),
  };
}

function event(id: string, at: string, tier: 1 | 2 | 3 = 2, change?: string): MarketEvent {
  return {
    id,
    symbol: 'TEST',
    kind: change ? 'price_move' : 'filing_8k',
    tier,
    occurredAt: new Date(at),
    title: id,
    summary: '',
    sources: [],
    numbers: change ? [{ label: 'Change', value: change }] : [],
  };
}

const pt = (at: string, price: number): IntradayPoint => ({ at: new Date(at), price });

describe('indexAt: which point is under the finger', () => {
  test('left edge, middle, right edge and outside the chart', () => {
    // 11 points over 300 points of width: one every 30.
    expect(indexAt(0, 300, 11)).toBe(0);
    expect(indexAt(150, 300, 11)).toBe(5);
    expect(indexAt(44, 300, 11)).toBe(1); // 44 / 30 = 1.47, nearest is 1
    expect(indexAt(46, 300, 11)).toBe(2); // 1.53, nearest is 2
    expect(indexAt(300, 300, 11)).toBe(10);
    expect(indexAt(-20, 300, 11)).toBe(0);
    expect(indexAt(999, 300, 11)).toBe(10);
  });
  test('a single point or no width is index 0', () => {
    expect(indexAt(50, 300, 1)).toBe(0);
    expect(indexAt(50, 0, 5)).toBe(0);
  });
});

describe('buildRange', () => {
  const history: [string, number][] = [
    ['2026-12-01', 90],
    ['2026-12-02', 92],
    ['2026-12-03', 91],
    ['2026-12-04', 95],
    ['2026-12-07', 100],
    ['2026-12-08', 103],
  ];

  test('1D uses only the latest day of intraday prices and measures from the previous close', () => {
    const intraday = [
      pt('2026-12-07T20:45:00Z', 99),
      pt('2026-12-08T14:45:00Z', 101),
      pt('2026-12-08T14:30:00Z', 100.5), // out of order on purpose
      pt('2026-12-08T15:00:00Z', 102),
    ];
    const r = buildRange('1D', quote(history), intraday, NOW);
    expect(r.points.map((p) => p.value)).toEqual([100.5, 101, 102]);
    expect(r.points.map((p) => p.label)).toEqual(['9:30 AM', '9:45 AM', '10:00 AM']);
    expect(r.base).toBe(100);
    expect(r.period).toBe('today');
    expect(r.intraday).toBe(true);
  });

  test('1W uses intraday prices when they cover more than one day', () => {
    const intraday = [pt('2026-12-04T15:00:00Z', 95), pt('2026-12-07T15:00:00Z', 98), pt('2026-12-08T15:00:00Z', 102)];
    const r = buildRange('1W', quote(history), intraday, NOW);
    expect(r.points.map((p) => p.value)).toEqual([95, 98, 102]);
    expect(r.base).toBe(95);
    expect(r.intraday).toBe(true);
  });

  test('1W falls back to daily closes when intraday prices cover one day or less', () => {
    const r = buildRange('1W', quote(history), [pt('2026-12-08T15:00:00Z', 102)], NOW);
    // 8 days back from Dec 8 is Nov 30, so every close from Dec 1 on.
    expect(r.points.map((p) => p.value)).toEqual([90, 92, 91, 95, 100, 103]);
    expect(r.base).toBe(90);
    expect(r.intraday).toBe(false);
  });

  test('1M says "since" when the closes cover less than a month', () => {
    const r = buildRange('1M', quote(history), [], NOW);
    expect(r.points).toHaveLength(6);
    expect(r.base).toBe(90);
    expect(r.period).toBe('since Dec 1');
  });

  test('1M says "past month" when a full month is there', () => {
    const full: [string, number][] = [['2026-11-08', 80], ['2026-11-20', 85], ...history];
    const r = buildRange('1M', quote(full), [], NOW);
    expect(r.points[0]?.value).toBe(80); // Nov 8 is 30 days before Dec 8
    expect(r.period).toBe('past month');
  });
});

describe('markersFor: dots for events', () => {
  const daily = buildRange('1M', quote([['2026-12-04', 95], ['2026-12-07', 100], ['2026-12-08', 103]]), [], NOW).points;

  test('an event goes on its own New York date; the more important one wins a shared point', () => {
    const markers = markersFor(
      daily,
      [
        event('late-dec-7', '2026-12-08T01:00:00Z'), // 8 PM on Dec 7 in New York
        event('dec-8-filing', '2026-12-08T13:00:00Z', 2),
        event('dec-8-move', '2026-12-08T21:05:00Z', 1),
        event('too-old', '2026-11-01T15:00:00Z'),
      ],
      false,
    );
    expect(markers.map((m) => [m.index, m.event.id])).toEqual([
      [1, 'late-dec-7'],
      [2, 'dec-8-move'],
    ]);
  });

  test('intraday events go on the nearest 15-minute price, within 15 minutes of the range', () => {
    const points = buildRange(
      '1D',
      quote([['2026-12-08', 103]]),
      [pt('2026-12-08T14:30:00Z', 100), pt('2026-12-08T14:45:00Z', 101), pt('2026-12-08T15:00:00Z', 102)],
      NOW,
    ).points;
    const markers = markersFor(
      points,
      [
        event('at-9-50', '2026-12-08T14:50:00Z'), // nearest is 9:45
        event('pre-market', '2026-12-08T13:02:00Z'), // 8:02 AM, too early
        event('at-10-10', '2026-12-08T15:10:00Z'), // 10 minutes after the last price
      ],
      true,
    );
    expect(markers.map((m) => [m.index, m.event.id])).toEqual([
      [1, 'at-9-50'],
      [2, 'at-10-10'],
    ]);
  });

  test('no dots on a chart with fewer than two points', () => {
    expect(markersFor(daily.slice(0, 1), [event('x', '2026-12-04T15:00:00Z')], false)).toEqual([]);
  });
});

describe('moveFraction: the percent on a price move badge', () => {
  test('reads the percent in brackets from the Change number', () => {
    expect(moveFraction(event('a', '2026-12-08T21:00:00Z', 1, '−$22.83 (−6.19%)'))).toBeCloseTo(-0.0619, 10);
    expect(moveFraction(event('b', '2026-12-08T21:00:00Z', 1, '+$5.65 (+3.09%)'))).toBeCloseTo(0.0309, 10);
  });
  test('other events have none', () => {
    expect(moveFraction(event('c', '2026-12-08T21:00:00Z'))).toBeNull();
  });
});
