// App-side shapes of the data the screens show. They mirror the tables in SPEC 7; Phase 2
// and 3 fill them from Supabase instead of the sample data in src/fake/.

export type Security = {
  symbol: string;
  name: string;
  kind: 'stock' | 'etf' | 'adr';
  sector: string;
};

export type Quote = {
  symbol: string;
  close: number;
  prevClose: number;
  asOf: Date; // the time of the close
  history: { date: string; close: number }[]; // daily closes, oldest first, one year
};

// A price recorded during the day by the worker's tick (every 15 minutes), for 1D and 1W.
export type IntradayPoint = { at: Date; price: number };

export type EventKind =
  | 'price_move'
  | 'earnings_upcoming'
  | 'earnings_result'
  | 'filing_8k'
  | 'filing_6k'
  | 'insider_buy'
  | 'insider_sell'
  | 'analyst_trend'
  | 'risk_factors_changed';

export type Source = { name: string; url: string };

export type MarketEvent = {
  id: string;
  symbol: string;
  kind: EventKind;
  tier: 1 | 2 | 3;
  occurredAt: Date;
  title: string; // one line, for lists
  summary: string; // one or two sentences
  sources: Source[];
  numbers: { label: string; value: string }[]; // the numbers behind the text
};

export type Earnings = {
  date: Date;
  hour?: 'bmo' | 'amc' | 'dmh' | null; // before the open, after the close, during the day
  epsEstimate: number | null;
  revenueEstimate: number | null;
};

export type InsiderTrade = {
  date: Date;
  who: string;
  role: string;
  side: 'buy' | 'sell';
  value: number; // dollars
  plan10b5: boolean;
};

export type AnalystCounts = { buy: number; hold: number; sell: number };

export type CompanyDetail = {
  symbol: string;
  nextEarnings: Earnings | null;
  insiders: InsiderTrade[]; // last 90 days
  analysts: { thisMonth: AnalystCounts; lastMonth: AnalystCounts } | null;
};

export type FactorLine = { name: string; text: string; percentile: number };

export type Idea = {
  rank: number;
  symbol: string;
  name: string;
  sector: string;
  reason: string; // one line
  entryPrice: number;
  lastPrice: number;
  composite: number;
  factors: FactorLine[];
  context: string[]; // facts that are not part of the score
  risks: string[];
  summary: string; // two sentences
};

export type ScoreboardPick = {
  month: string; // "Oct 2026"
  symbol: string;
  name: string;
  returnPct: number; // fraction since entry, or final if retired
  spyPct: number; // SPY over the same days
  current: boolean;
};

export type Sensitivity = 'fewer' | 'normal' | 'more';
export type Reach = 'email' | 'text' | 'both';

export type Profile = {
  name: string;
  email: string;
  phone: string | null;
  reach: Reach;
  pushOn: boolean;
  instantEmailOn: boolean;
  digestOn: boolean;
  weeklyOn: boolean;
  briefingOn: boolean; // the 9:00 morning briefing notification
  sensitivity: Sensitivity;
  quietStart: string; // "21:00"
  quietEnd: string; // "07:00"
};
