// The app's check-up helpers (src/lib/checkup.ts): reading shares, the stored result, and
// the small bits of text around it. Expected values worked out by hand.
import { dollarsText, otherNote, parseShares, ratioText, resultFromRow } from '../src/lib/checkup';

describe('shares typed by the user', () => {
  it.each([
    ['12', 12],
    ['3.5', 3.5],
    ['1,200', 1200],
    [' 7 ', 7],
    ['', null], // blank: watched, not owned
    ['   ', null],
  ])('"%s" is %p', (text, expected) => expect(parseShares(text)).toBe(expected));

  it.each(['abc', '-3', '0', '1.2.3', '5e3', '0.0000001'])('"%s" is not accepted', (text) =>
    expect(parseShares(text)).toBeUndefined(),
  );
});

describe('the stored result', () => {
  it('reads numbers stored as text', () => {
    const r = resultFromRow({
      computed_at: '2026-12-08T22:30:00Z',
      total_value: '10000',
      findings: [{ kind: 'fee', sentence: 'ARKK charges 0.75% a year, about $23 on your $3,000.' }],
      funds: [
        { symbol: 'ARKK', value: '3000', expense_ratio: '0.0075', yearly_cost: '22.5' },
        { symbol: 'SPY', value: '4500', expense_ratio: null, yearly_cost: null },
      ],
      other_pct: '0.105',
      fund_holdings_as_of: '2026-09-30',
    });
    expect(r.totalValue).toBe(10000);
    expect(r.funds[0]).toEqual({ symbol: 'ARKK', value: 3000, expenseRatio: 0.0075, yearlyCost: 22.5 });
    expect(r.funds[1]!.yearlyCost).toBeNull(); // shown as "Cost not found"
    expect(r.otherPct).toBe(0.105);
    expect(r.fundHoldingsAsOf?.toISOString()).toBe('2026-09-30T12:00:00.000Z');
  });

  it('formats costs and ratios', () => {
    expect(ratioText(0.0075)).toBe('0.75%');
    expect(ratioText(0.0003)).toBe('0.03%');
    expect(dollarsText(22.5)).toBe('$23');
    expect(dollarsText(15000)).toBe('$15,000');
  });

  it('mentions unmatched positions only past 5%', () => {
    expect(otherNote(0.05)).toBeNull();
    expect(otherNote(0.105)).toBe(
      '11% of your money is in fund positions that are not shares of a company Tidings could match, such as cash and bonds. They count as Other.',
    );
  });
});
