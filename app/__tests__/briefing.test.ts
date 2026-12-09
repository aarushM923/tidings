// The morning briefing in the app (src/lib/briefing.ts): reading the stored row and the
// small bits of text around it. Values worked out by hand.
import {
  briefingLoadError,
  nextBriefingNote,
  nyDay,
  rowToBriefing,
  shortDay,
} from "../src/lib/briefing";
import { routeFor } from "../src/lib/pushRoute";

const row = {
  briefing_date: "2026-12-09",
  headline: "2 updates since the close. MSFT reports earnings today.",
  content: {
    as_of: "2026-12-09T14:00:00+00:00",
    since: "2026-12-08T21:00:00+00:00",
    overnight: [
      {
        event_id: "abc",
        symbol: "AAPL",
        kind: "filing_8k",
        tier: 1,
        line: "Apple named a new CFO.",
      },
    ],
    earnings_today: [
      {
        symbol: "MSFT",
        name: "Microsoft",
        date: "2026-12-09",
        when: "before the open",
      },
    ],
    earnings_ahead: [],
    stocks: [
      { symbol: "AAPL", name: "Apple", close: "345.87", change: "-0.0619" },
      { symbol: "ZZZ", name: "New Co", close: null, change: null },
    ],
    market: [
      {
        symbol: "SPY",
        name: "SPDR S&P 500",
        close: "594.00",
        change: "-0.0100",
      },
    ],
  },
};

test("reads the stored briefing, numbers stored as text", () => {
  const b = rowToBriefing(row);
  expect(b.day).toBe("2026-12-09");
  expect(b.overnight[0]).toEqual({
    eventId: "abc",
    symbol: "AAPL",
    kind: "filing_8k",
    tier: 1,
    line: "Apple named a new CFO.",
  });
  expect(b.stocks[0]).toEqual({
    symbol: "AAPL",
    name: "Apple",
    close: 345.87,
    change: -0.0619,
  });
  expect(b.stocks[1]!.close).toBeNull(); // shown as "No close yet"
  expect(b.since.toISOString()).toBe("2026-12-08T21:00:00.000Z");
});

test("days are New York days", () => {
  // 02:00 UTC on Dec 10 is still Dec 9 in New York.
  expect(nyDay(new Date("2026-12-10T02:00:00Z"))).toBe("2026-12-09");
  expect(shortDay("2026-12-15")).toBe("Tuesday Dec 15");
});

test("an older briefing says when the next one comes", () => {
  const b = rowToBriefing(row);
  expect(nextBriefingNote(b, new Date("2026-12-09T20:00:00Z"))).toBeNull();
  expect(nextBriefingNote(b, new Date("2026-12-10T13:00:00Z"))).toBe(
    "The next briefing comes at 9:00 AM New York time on the next trading day.",
  );
});

test("the 9:00 notification opens the Briefing tab", () => {
  expect(routeFor("tidings://briefing")).toBe("/briefing");
});

test("only a request that never reached the server is called a connection problem", () => {
  expect(briefingLoadError(new TypeError("Network request failed"))).toBe(
    "The briefing could not load. Check your connection and open this tab again.",
  );
  // What the server says before the database update: the table does not exist yet.
  expect(
    briefingLoadError({
      code: "PGRST205",
      message: "Could not find the table 'public.briefings'",
    }),
  ).toBe(
    "The briefing is not available right now. Try again in a few minutes.",
  );
});
