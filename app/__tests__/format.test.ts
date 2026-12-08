// Hand-checked values for every number and date format the screens use.
import {
  formatAge,
  formatChangeMoney,
  formatChangePct,
  formatCompactMoney,
  formatDate,
  formatDateline,
  formatDayHeading,
  formatPrice,
  formatTime,
  MINUS,
} from '../src/lib/format';

describe('prices and changes', () => {
  test('price has a dollar sign, thousands separator and two decimals', () => {
    expect(formatPrice(345.87)).toBe('$345.87');
    expect(formatPrice(1234.5)).toBe('$1,234.50');
    expect(formatPrice(0.5)).toBe('$0.50');
  });

  test('percent change always carries its sign', () => {
    // 345.87 / 368.70 - 1 = -0.061920... -> -6.19%
    expect(formatChangePct(345.87 / 368.7 - 1)).toBe(`${MINUS}6.19%`);
    expect(formatChangePct(0.0124)).toBe('+1.24%');
    expect(formatChangePct(0.0309, 1)).toBe('+3.1%');
  });

  test('a change that rounds to zero has no sign', () => {
    expect(formatChangePct(0)).toBe('0.00%');
    expect(formatChangePct(-0.000001)).toBe('0.00%');
  });

  test('money change carries its sign', () => {
    expect(formatChangeMoney(-22.83)).toBe(`${MINUS}$22.83`);
    expect(formatChangeMoney(5.65)).toBe('+$5.65');
    expect(formatChangeMoney(0.001)).toBe('$0.00');
  });

  test('large amounts are shortened with a unit', () => {
    expect(formatCompactMoney(94.9e9)).toBe('$94.9B');
    expect(formatCompactMoney(2.1e6)).toBe('$2.1M');
    expect(formatCompactMoney(419_892)).toBe('$420K');
    expect(formatCompactMoney(1.2e12)).toBe('$1.2T');
    expect(formatCompactMoney(950)).toBe('$950');
    expect(formatCompactMoney(-6.4e6)).toBe(`${MINUS}$6.4M`);
  });
});

describe('dates in New York time', () => {
  // Tue Dec 8, 2026, 4:30 PM in New York (21:30 UTC, winter time is UTC-5).
  const now = new Date('2026-12-08T21:30:00Z');

  test('dateline at the top of each tab', () => {
    expect(formatDateline(now)).toBe('Tuesday, December 8');
    // 03:00 UTC on Dec 8 is still Monday evening in New York.
    expect(formatDateline(new Date('2026-12-08T03:00:00Z'))).toBe('Monday, December 7');
  });

  test('clock time', () => {
    expect(formatTime(new Date('2026-12-08T21:05:00Z'))).toBe('4:05 PM');
    expect(formatTime(new Date('2026-12-08T13:02:00Z'))).toBe('8:02 AM');
    // Noon and midnight in New York (UTC-5 in December).
    expect(formatTime(new Date('2026-12-08T17:00:00Z'))).toBe('12:00 PM');
    expect(formatTime(new Date('2026-12-09T05:00:00Z'))).toBe('12:00 AM');
    // Summer time (UTC-4) and another zone.
    expect(formatTime(new Date('2026-07-01T13:30:00Z'))).toBe('9:30 AM');
    expect(formatTime(new Date('2026-12-08T21:05:00Z'), 'Asia/Kolkata')).toBe('2:35 AM');
  });

  test('day headings: today, yesterday, then weekday and date', () => {
    expect(formatDayHeading(new Date('2026-12-08T14:30:00Z'), now)).toBe('Today');
    expect(formatDayHeading(new Date('2026-12-07T22:15:00Z'), now)).toBe('Yesterday');
    expect(formatDayHeading(new Date('2026-12-04T21:30:00Z'), now)).toBe('Fri Dec 4');
  });

  test('the day is decided in New York, not UTC', () => {
    // 03:00 UTC on Dec 8 is still 10:00 PM on Dec 7 in New York.
    expect(formatDayHeading(new Date('2026-12-08T03:00:00Z'), now)).toBe('Yesterday');
  });

  test('dates show the year only when it is not this year', () => {
    expect(formatDate(new Date('2026-12-07T11:00:00Z'), now)).toBe('Dec 7');
    expect(formatDate(new Date('2027-01-28T21:30:00Z'), now)).toBe('Jan 28, 2027');
  });

  test('ages for list rows', () => {
    expect(formatAge(new Date('2026-12-08T21:29:40Z'), now)).toBe('now');
    expect(formatAge(new Date('2026-12-08T21:05:00Z'), now)).toBe('25m');
    expect(formatAge(new Date('2026-12-08T19:30:00Z'), now)).toBe('2h');
    expect(formatAge(new Date('2026-12-05T21:30:00Z'), now)).toBe('3d');
    expect(formatAge(new Date('2026-11-20T21:30:00Z'), now)).toBe('Nov 20');
  });
});
