// Mapping stored picks and the scoreboard into what the Ideas screens show
// (src/lib/ideasData.ts). Expected values are worked out by hand.
import { ideaFromRow, latestMonth, type PickRow, scoreboardFrom, shortMonth } from '../src/lib/ideasData';

const row = (over: Partial<PickRow>): PickRow => ({
  month: '2026-12-01',
  published_on: '2026-12-07',
  symbol: 'AAA',
  rank: 1,
  entry_price: '100.0000',
  composite: '1.42',
  evidence: { name: 'Alpha', sector: 'Energy', reason: 'Low price for its earnings', factors: [], context: [], risks: [] },
  explanation: 'Two sentences.',
  exit_price: null,
  retired_on: null,
  dry_run: false,
  ...over,
});

describe('ideas from stored picks', () => {
  it('reads numbers stored as text and uses the latest close', () => {
    const idea = ideaFromRow(row({}), 104.5);
    expect(idea.entryPrice).toBe(100);
    expect(idea.lastPrice).toBe(104.5);
    expect(idea.composite).toBe(1.42);
    expect(idea.name).toBe('Alpha');
    expect(idea.summary).toBe('Two sentences.');
  });

  it('shows no change before the first close after publication', () => {
    expect(ideaFromRow(row({}), undefined).lastPrice).toBe(100);
  });

  it('keeps the newest month only, in rank order, and flags a dry run', () => {
    const m = latestMonth(
      [
        row({ symbol: 'BBB', rank: 2, dry_run: true }),
        row({ symbol: 'AAA', rank: 1, dry_run: true }),
        row({ month: '2026-11-01', published_on: '2026-11-02', symbol: 'OLD' }),
      ],
      {},
    );
    expect(m?.month).toBe('December');
    expect(m?.ideas.map((i) => i.symbol)).toEqual(['AAA', 'BBB']);
    expect(m?.dryRun).toBe(true);
    expect(m?.publishedOn.toISOString()).toBe('2026-12-07T12:00:00.000Z');
    expect(latestMonth([], {})).toBeNull();
  });
});

describe('scoreboard', () => {
  const index = [
    { date: '2026-12-07', portfolio_index: '100', spy_index: '100' },
    { date: '2026-12-08', portfolio_index: '105', spy_index: '101' },
    { date: '2027-01-04', portfolio_index: '100', spy_index: '102' },
    { date: '2027-01-05', portfolio_index: '105', spy_index: '104' },
  ];

  it('gives retired picks their final return and current ones their return so far', () => {
    const data = scoreboardFrom(
      [
        row({ symbol: 'AAA', exit_price: '120', retired_on: '2027-01-04' }),
        row({ month: '2027-01-01', published_on: '2027-01-04', symbol: 'CCC', entry_price: '10' }),
        row({ symbol: 'DRY', dry_run: true }),
      ],
      index,
      { CCC: 11 },
    );
    expect(data.portfolio).toEqual([100, 105, 100, 105]);
    expect(data.picks.map((p) => p.symbol)).toEqual(['CCC', 'AAA']); // newest month first, no dry run
    // CCC: 10 -> 11 is +10%; SPY from Jan 4 (102) to the last day (104): 104 / 102 - 1.
    expect(data.picks[0]!.returnPct).toBeCloseTo(0.1, 10);
    expect(data.picks[0]!.spyPct).toBeCloseTo(104 / 102 - 1, 10);
    expect(data.picks[0]!.current).toBe(true);
    // AAA: 100 -> 120 is +20%; SPY from Dec 7 (100) to Jan 4 (102) is +2%.
    expect(data.picks[1]!.returnPct).toBeCloseTo(0.2, 10);
    expect(data.picks[1]!.spyPct).toBeCloseTo(0.02, 10);
    expect(data.picks[1]!.month).toBe(shortMonth('2026-12-01'));
    expect(data.firstPublication?.toISOString()).toBe('2026-12-07T12:00:00.000Z');
  });

  it('is empty before the first publication', () => {
    expect(scoreboardFrom([], [], {}).firstPublication).toBeNull();
  });
});
