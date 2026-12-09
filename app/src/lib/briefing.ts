// The morning briefing (owner's request, 2026-12-09). The worker writes one per user at
// 9:00 New York time on trading days (worker/tidings/briefing.py); the Briefing tab shows
// the latest. The app only reads it.
import { backendConfigured, supabase } from "./supabase";

export type BriefingEvent = {
  eventId: string;
  symbol: string;
  kind: string;
  tier: number;
  line: string;
};
export type BriefingEarnings = {
  symbol: string;
  name: string;
  date: string;
  when: string;
};
export type BriefingClose = {
  symbol: string;
  name: string;
  close: number | null;
  change: number | null;
};
export type Briefing = {
  day: string; // "2026-12-09", the New York trading day
  asOf: Date;
  since: Date;
  headline: string;
  overnight: BriefingEvent[];
  earningsToday: BriefingEarnings[];
  earningsAhead: BriefingEarnings[];
  stocks: BriefingClose[];
  market: BriefingClose[];
};

type Row = {
  briefing_date: string;
  headline: string;
  content: {
    as_of: string;
    since: string;
    overnight: {
      event_id: string;
      symbol: string;
      kind: string;
      tier: number;
      line: string;
    }[];
    earnings_today: BriefingEarnings[];
    earnings_ahead: BriefingEarnings[];
    stocks: {
      symbol: string;
      name: string;
      close: string | null;
      change: string | null;
    }[];
    market: {
      symbol: string;
      name: string;
      close: string | null;
      change: string | null;
    }[];
  };
};

const num = (s: string | null) => (s === null ? null : Number(s));
const close = (c: Row["content"]["stocks"][number]): BriefingClose => ({
  symbol: c.symbol,
  name: c.name,
  close: num(c.close),
  change: num(c.change),
});

export function rowToBriefing(row: Row): Briefing {
  const c = row.content;
  return {
    day: row.briefing_date,
    asOf: new Date(c.as_of),
    since: new Date(c.since),
    headline: row.headline,
    overnight: c.overnight.map((o) => ({
      eventId: o.event_id,
      symbol: o.symbol,
      kind: o.kind,
      tier: o.tier,
      line: o.line,
    })),
    earningsToday: c.earnings_today,
    earningsAhead: c.earnings_ahead,
    stocks: c.stocks.map(close),
    market: c.market.map(close),
  };
}

// "2026-12-09" for a time, in New York.
export function nyDay(date: Date): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "America/New_York",
  }).format(date);
}

// What to say under an older briefing: today's is not out yet, or there is none today.
export function nextBriefingNote(
  briefing: Briefing | null,
  now: Date,
): string | null {
  if (briefing && briefing.day === nyDay(now)) return null;
  return "The next briefing comes at 9:00 AM New York time on the next trading day.";
}

// "Tuesday Dec 15" from "2026-12-15", read as a New York date.
export function shortDay(day: string): string {
  const d = new Date(`${day}T12:00:00Z`);
  return new Intl.DateTimeFormat("en-US", {
    timeZone: "UTC",
    weekday: "long",
    month: "short",
    day: "numeric",
  })
    .format(d)
    .replace(",", "");
}

// Sample mode: a briefing for the sample watchlist, worded the way the worker writes it.
const SAMPLE: Row = {
  briefing_date: "2026-12-09",
  headline:
    "2 updates since the close. Biggest move yesterday: AAPL \u22126.2%.",
  content: {
    as_of: "2026-12-09T14:00:00Z",
    since: "2026-12-08T21:00:00Z",
    overnight: [
      {
        event_id: "e4",
        symbol: "MSFT",
        kind: "filing_8k",
        tier: 1,
        line: "Microsoft said its chief financial officer will leave at the end of January. The deputy CFO will serve as interim CFO while the company searches.",
      },
      {
        event_id: "e7",
        symbol: "JPM",
        kind: "insider_buy",
        tier: 2,
        line: "A JPMorgan Chase director bought 1,320 shares at an average of $318.10 on the open market.",
      },
    ],
    earnings_today: [],
    earnings_ahead: [
      {
        symbol: "HDB",
        name: "HDFC Bank",
        date: "2026-12-10",
        when: "before the open",
      },
    ],
    stocks: [
      { symbol: "AAPL", name: "Apple", close: "345.87", change: "-0.0619" },
      { symbol: "NVDA", name: "Nvidia", close: "188.25", change: "0.0309" },
      { symbol: "HDB", name: "HDFC Bank", close: "74.80", change: "-0.0151" },
      {
        symbol: "AMZN",
        name: "Amazon.com",
        close: "241.10",
        change: "-0.0074",
      },
    ],
    market: [
      {
        symbol: "SPY",
        name: "SPDR S&P 500",
        close: "594.00",
        change: "-0.0100",
      },
      { symbol: "QQQ", name: "Invesco QQQ", close: "505.00", change: "0.0100" },
    ],
  },
};

export async function loadBriefing(): Promise<Briefing | null> {
  if (!backendConfigured) return rowToBriefing(SAMPLE);
  const { data, error } = await supabase()
    .from("briefings")
    .select("briefing_date, headline, content")
    .order("briefing_date", { ascending: false })
    .limit(1)
    .maybeSingle<Row>();
  if (error) throw error;
  return data ? rowToBriefing(data) : null;
}

/**
 * What the tab says when the briefing did not load. Only a request that never reached the
 * server is a connection problem; anything the server answered with (a missing table before
 * the database update, an outage) is not something the reader can fix by changing networks.
 */
export function briefingLoadError(err: unknown): string {
  const message =
    err instanceof Error
      ? err.message
      : String((err as { message?: unknown })?.message ?? "");
  const offline =
    /network request failed|failed to fetch|load failed|network error/i.test(
      message,
    );
  return offline
    ? "The briefing could not load. Check your connection and open this tab again."
    : "The briefing is not available right now. Try again in a few minutes.";
}
