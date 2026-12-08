// The ask function's logic (supabase/functions/_shared/ask.ts): which questions it declines,
// the numbered sources, the answer checks, the daily and monthly limits. Expected values are
// worked out by hand.
import {
  buildSources,
  checkAnswer,
  costUsd,
  dayLabel,
  declineText,
  isAdviceQuestion,
  money,
  NO_ANSWER,
  numbersIn,
  nyDayStart,
  nyMonthStart,
} from '../../supabase/functions/_shared/ask';

describe('questions it declines', () => {
  it.each([
    'Should I buy Apple?',
    'should i sell my shares',
    'Is AAPL a good investment?',
    'Is it a good time to get in?',
    'Will the stock go up after earnings?',
    'What is the price target?',
    'Is it undervalued?',
    'Buy or sell?',
    'Is it worth buying?',
  ])('declines "%s"', (q) => expect(isAdviceQuestion(q)).toBe(true));

  it.each([
    'What did the last 8-K say?',
    'When are the next earnings?',
    'How much revenue did they make last year?',
    'Did any insiders sell shares recently?', // a fact about the past, not advice
    'Why did the price move today?',
    'What changed in the risk factors?',
  ])('answers "%s"', (q) => expect(isAdviceQuestion(q)).toBe(false));

  it('lists the recent facts instead', () => {
    expect(declineText(['Nov 3, 2026: Filed a 10-K'])).toBe(
      'Tidings does not say whether to buy, sell or hold, or where a price is going. Here is what happened recently:\n- Nov 3, 2026: Filed a 10-K',
    );
    expect(declineText([])).toContain('Nothing in the last 90 days.');
  });
});

describe('sources', () => {
  const sources = buildSources(
    [{ title: 'Down 6.2% today', summary: 'Fell after a report on export limits.', occurred_at: '2026-12-08T15:30:00Z', source_urls: ['https://news.test/1'] }],
    [
      { form: '10-K', filed_at: '2026-11-03T21:00:00Z', url: 'https://sec.test/10k', text_excerpt: 'The Company faces new tariffs.' },
      { form: '8-K', filed_at: '2026-10-30T20:00:00Z', url: 'https://sec.test/8k', text_excerpt: null }, // nothing stored: left out
    ],
    [{ concept: 'Revenues', period_end: '2026-09-26', fiscal_period: 'FY', value: '416161000000', form: '10-K' }],
    [
      { date: '2025-12-09', close: '180' },
      { date: '2026-06-01', close: '250.5' },
      { date: '2026-12-08', close: '231.25' },
    ],
  );

  it('numbers each kind of stored fact from 1', () => {
    expect(sources.map((s) => s.id)).toEqual([1, 2, 3, 4]);
    expect(sources[0]!.text).toBe('Dec 8, 2026: Down 6.2% today. Fell after a report on export limits.');
    expect(sources[1]!.name).toBe('10-K filed Nov 3, 2026');
    expect(sources[2]!.text).toBe('Revenue for the fiscal year ending Sep 26, 2026: $416.2 billion (10-K)');
    expect(sources[3]!.text).toBe('Last close Dec 8, 2026: $231.25. Since Dec 9, 2025, the highest close was $250.50 and the lowest $180.00.');
  });

  it('formats money and days', () => {
    expect(money(416_161_000_000)).toBe('$416.2 billion');
    expect(money(-25_400_000)).toBe('-$25.4 million');
    expect(money(950_000)).toBe('$950,000');
    expect(dayLabel('2026-01-05')).toBe('Jan 5, 2026');
  });

  it('checks answers against the cited sources', () => {
    const ok = { text: 'Revenue was $416.2 billion for the fiscal year ending Sep 26, 2026.', source_ids: [3] };
    expect(checkAnswer(ok, sources)).toBeNull();
    // The same number with the wrong source cited.
    expect(checkAnswer({ ...ok, source_ids: [1] }, sources)).toBe('number 416.2 is not in the cited sources');
    // A made-up number.
    expect(checkAnswer({ text: 'The stock fell 7.1% on Dec 8, 2026.', source_ids: [1] }, sources)).toBe('number 7.1 is not in the cited sources');
    expect(checkAnswer({ text: 'It fell 6.2% on Dec 8, 2026 after the export report.', source_ids: [1] }, sources)).toBeNull();
    expect(checkAnswer({ text: 'Something.', source_ids: [9] }, sources)).toBe('unknown source');
    expect(checkAnswer({ text: 'Something.', source_ids: [] }, sources)).toBe('no sources');
    expect(checkAnswer({ text: 'You should buy it before the 10-K.', source_ids: [2] }, sources)).toBe('advice words');
    expect(checkAnswer({ text: NO_ANSWER, source_ids: [] }, sources)).toBeNull();
    expect(checkAnswer({ text: Array(81).fill('word').join(' '), source_ids: [1] }, sources)).toBe('too long');
  });

  it('reads numbers like the worker does', () => {
    expect([...numbersIn('$13 billion, 6.2%, Q3, 8-K, 10b5-1, 2,500 shares')]).toEqual([13, 13e9, 6.2, 2500]);
  });
});

describe('limits', () => {
  it('prices tokens', () => {
    // 2,000 input and 100 output tokens on Haiku 5.5: 2000 * 0.10 / 1e6 + 100 * 0.50 / 1e6.
    expect(costUsd('claude-haiku-5-5', 2000, 100)).toBeCloseTo(0.00025, 10);
    // An unknown model is priced high so it reaches the cap early.
    expect(costUsd('mystery', 1_000_000, 0)).toBe(5);
  });

  it('counts days and months from midnight in New York', () => {
    // 3:00 UTC on Dec 9 is still Dec 8 in New York (UTC-5).
    expect(nyDayStart(new Date('2026-12-09T03:00:00Z')).toISOString()).toBe('2026-12-08T05:00:00.000Z');
    expect(nyMonthStart(new Date('2026-12-09T03:00:00Z')).toISOString()).toBe('2026-12-01T05:00:00.000Z');
    // In summer the offset is UTC-4.
    expect(nyDayStart(new Date('2026-07-15T16:00:00Z')).toISOString()).toBe('2026-07-15T04:00:00.000Z');
  });
});
