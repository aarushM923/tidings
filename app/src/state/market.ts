// Market data for the screens: events, quotes and company details.
//
// In account mode each hook reads Supabase when its screen comes into view, so coming back
// to a tab shows what the worker wrote since. In sample mode it returns the fixed data in
// src/fake/market.ts at once (tests and design screenshots).
// While the first read is in flight `loading` is true and the data is empty; if a read
// fails, `failed` is true and the last data that did load is kept.
import { useFocusEffect } from 'expo-router';
import { useCallback, useMemo, useState } from 'react';

import * as fake from '@/fake/market';
import * as mq from '@/lib/marketQueries';
import { newestFirst } from '@/lib/market';
import { useStore } from '@/state/store';
import type { AnalystCounts, CompanyDetail, IntradayPoint, MarketEvent, Quote, Security } from '@/types';

export type Loaded<T> = { data: T; loading: boolean; failed: boolean };

const WATCHLIST_QUOTE_DAYS = 40; // enough for the one-month line on each watchlist row
const COMPANY_QUOTE_DAYS = 370; // one year for the 1Y chart
const INTRADAY_DAYS = 10; // the worker keeps 10 days of 15-minute prices

// "Now" for ages and day headings: the fixed sample time in sample mode.
export function useNow(): Date {
  const { remote } = useStore();
  // Taken once per render; the screens refresh on focus, which renders again.
  return remote ? new Date() : fake.FAKE_NOW;
}

// Runs `load` each time the screen comes into view (account mode only).
function useLoad<T>(remote: boolean, key: string, sample: () => T, load: () => Promise<T>, empty: T): Loaded<T> {
  // Also loads again when the server finishes filling a stock that was just added.
  const { dataVersion } = useStore();
  const [state, setState] = useState<Loaded<T>>({ data: empty, loading: remote, failed: false });

  useFocusEffect(
    useCallback(() => {
      if (!remote) return;
      // Cleared when the screen loses focus or the key changes, so a late answer for an
      // older key (the user moved on) is ignored.
      let active = true;
      load()
        .then((data) => {
          if (active) setState({ data, loading: false, failed: false });
        })
        .catch(() => {
          if (active) setState((s) => ({ ...s, loading: false, failed: true }));
        });
      return () => {
        active = false;
      };
      // `load` is rebuilt every render; `key` says when what it loads has changed.
      // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [remote, key, dataVersion]),
  );

  const sampleData = useMemo(() => (remote ? null : sample()), [remote, key]); // eslint-disable-line react-hooks/exhaustive-deps
  return remote ? state : { data: sampleData as T, loading: false, failed: false };
}

const NO_EVENTS: MarketEvent[] = [];
const NO_QUOTES: Record<string, Quote> = {};

// Events for these symbols over the last 30 days, newest first.
export function useEvents(symbols: string[]): Loaded<MarketEvent[]> {
  const { remote } = useStore();
  const key = [...symbols].sort().join(',');
  return useLoad(
    remote,
    key,
    () => newestFirst(fake.events.filter((e) => symbols.includes(e.symbol))),
    () => mq.loadEvents(symbols),
    NO_EVENTS,
  );
}

// Latest price and about a month of daily closes for each symbol.
export function useQuotes(symbols: string[]): Loaded<Record<string, Quote>> {
  const { remote } = useStore();
  const key = [...symbols].sort().join(',');
  return useLoad(
    remote,
    key,
    () => Object.fromEntries(symbols.flatMap((s) => (fake.quotes[s] ? [[s, fake.quotes[s]]] : []))),
    () => mq.loadQuotes(symbols, WATCHLIST_QUOTE_DAYS),
    NO_QUOTES,
  );
}

const NO_ANALYSTS: Record<string, AnalystCounts> = {};

// The latest analyst counts for each symbol that has them.
export function useAnalysts(symbols: string[]): Loaded<Record<string, AnalystCounts>> {
  const { remote } = useStore();
  const key = [...symbols].sort().join(',');
  return useLoad(
    remote,
    key,
    () =>
      Object.fromEntries(
        symbols.flatMap((s) => {
          const a = fake.details[s]?.analysts;
          return a ? [[s, a.thisMonth]] : [];
        }),
      ),
    () => mq.loadAnalysts(symbols),
    NO_ANALYSTS,
  );
}

export type EventPage = { event: MarketEvent | null; recent: MarketEvent[] };

export function useEvent(id: string): Loaded<EventPage> {
  const { remote } = useStore();
  return useLoad(
    remote,
    id,
    () => {
      const event = fake.events.find((e) => e.id === id) ?? null;
      const recent = event
        ? newestFirst(fake.events.filter((e) => e.symbol === event.symbol && e.id !== id)).slice(0, 5)
        : [];
      return { event, recent };
    },
    () => mq.loadEvent(id),
    { event: null, recent: [] },
  );
}

export type CompanyPage = {
  security: Security | null;
  quote: Quote | null;
  intraday: IntradayPoint[]; // 15-minute prices for the 1D and 1W charts
  events: MarketEvent[];
  detail: CompanyDetail | null;
};

export function useCompany(symbol: string): Loaded<CompanyPage> {
  const { remote } = useStore();
  return useLoad(
    remote,
    symbol,
    () => ({
      security: fake.securityFor(symbol) ?? null,
      quote: fake.quotes[symbol] ?? null,
      intraday: fake.intraday(symbol),
      events: newestFirst(fake.events.filter((e) => e.symbol === symbol)),
      detail: fake.details[symbol] ?? null,
    }),
    async () => {
      const [security, quotes, intraday, events, detail] = await Promise.all([
        mq.loadSecurity(symbol),
        mq.loadQuotes([symbol], COMPANY_QUOTE_DAYS),
        mq.loadIntraday(symbol, INTRADAY_DAYS),
        mq.loadEvents([symbol]),
        mq.loadCompanyDetail(symbol),
      ]);
      return { security, quote: quotes[symbol] ?? null, intraday, events, detail };
    },
    { security: null, quote: null, intraday: [], events: [], detail: null },
  );
}

