// Company (SPEC 12.2): serif name, ticker, price and change with an "as of" time, a 1M or
// 1Y line chart, a "What happened" timeline, next earnings with estimates, insider
// activity over 90 days, analyst counts against last month, and "Remove from watchlist".
// Everything is read from Supabase each time the screen comes into view.
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { Button } from '@/components/Button';
import { Change } from '@/components/Change';
import { EventRow } from '@/components/EventRow';
import { LineChart } from '@/components/LineChart';
import { Rule } from '@/components/Rule';
import { Screen } from '@/components/Screen';
import { KeyValue, Para, SectionHeading } from '@/components/Section';
import { Segmented } from '@/components/Segmented';
import { Txt } from '@/components/Txt';
import {
  formatChangeMoney,
  formatCompactMoney,
  formatDate,
  formatPrice,
  formatTime,
} from '@/lib/format';
import { dayChange, lastDays } from '@/lib/market';
import { useCompany, useNow } from '@/state/market';
import { useStore } from '@/state/store';
import { fonts, space } from '@/theme';
import type { Earnings } from '@/types';

const RANGES = [
  { value: '1M', label: '1M' },
  { value: '1Y', label: '1Y' },
] as const;

const HOUR_LABELS: Record<NonNullable<Earnings['hour']>, string> = {
  bmo: 'before the open',
  amc: 'after the close',
  dmh: 'during market hours',
};

export default function Company() {
  const { symbol = '' } = useLocalSearchParams<{ symbol: string }>();
  const { watchlist, add, remove, nameFor } = useStore();
  const now = useNow();
  const [range, setRange] = useState<'1M' | '1Y'>('1M');
  const { data, loading, failed } = useCompany(symbol);
  const { security: sec, quote: q, events: timeline, detail: d } = data;
  const watching = watchlist.includes(symbol);
  const name = sec?.name ?? nameFor(symbol) ?? symbol;
  // "AAPL · Information Technology", "INFY · ADR"; funds and ADRs have no sector.
  const subtitle = [symbol, sec?.kind === 'adr' ? 'ADR' : null, sec?.sector || null].filter(Boolean).join(' · ');

  const today = q?.history[q.history.length - 1]?.date ?? '';
  const points = q ? (range === '1M' ? lastDays(q.history, 31, today) : q.history) : [];
  const first = points[0]?.close ?? q?.close ?? 0;

  return (
    <Screen hasHeader>
      <View style={{ paddingHorizontal: space.side, gap: 4, paddingBottom: 12 }}>
        <Txt variant="title" accessibilityRole="header">
          {name}
        </Txt>
        <Txt variant="secondary" tone="muted">
          {subtitle}
        </Txt>
        {q ? (
          <>
            <View style={{ flexDirection: 'row', alignItems: 'baseline', gap: 10, marginTop: 10, flexWrap: 'wrap' }}>
              <Txt variant="title" numeric style={{ fontFamily: fonts.sansMedium }}>
                {formatPrice(q.close)}
              </Txt>
              <Txt
                variant="body"
                numeric
                tone={q.close > q.prevClose ? 'up' : q.close < q.prevClose ? 'down' : 'muted'}
              >
                {formatChangeMoney(q.close - q.prevClose)}
              </Txt>
              <Change fraction={dayChange(q)} variant="body" />
            </View>
            <Txt variant="small" tone="muted">
              Price as of {formatTime(q.asOf)} ET, {formatDate(q.asOf, now)}
            </Txt>
          </>
        ) : null}
      </View>

      {loading ? <Para tone="muted">Loading.</Para> : null}
      {failed && !q && timeline.length === 0 ? (
        <Para tone="muted">This page could not load. Check your connection and try again.</Para>
      ) : null}
      {!loading && !failed && !q ? (
        <Para tone="muted">
          No price for {symbol} yet. Prices are checked every 15 minutes while the market is open.
        </Para>
      ) : null}

      {q && points.length >= 2 ? (
        <>
          <Segmented options={RANGES} value={range} onChange={setRange} accessibilityLabel="Chart range" />
          <View style={{ paddingHorizontal: space.side, paddingTop: 12 }}>
            <LineChart
              series={[{ values: points.map((p) => p.close) }]}
              formatValue={(n) => formatPrice(n)}
              accessibilityLabel={`${name} daily closes over ${range === '1M' ? 'one month' : 'one year'}, from ${formatPrice(first)} to ${formatPrice(q.close)}`}
            />
            <View style={{ flexDirection: 'row', justifyContent: 'space-between', paddingTop: 4 }}>
              <Txt variant="small" tone="muted">
                {range === '1M' ? 'One month' : 'One year'} of daily closes
              </Txt>
              <Change fraction={q.close / first - 1} variant="small" />
            </View>
          </View>
        </>
      ) : q ? (
        <Para tone="muted">The chart fills in as daily closes are recorded.</Para>
      ) : null}

      <SectionHeading>What happened</SectionHeading>
      <Rule />
      {!loading && timeline.length === 0 ? <Para tone="muted">Nothing new in the last 30 days.</Para> : null}
      {timeline.map((e) => (
        <EventRow key={e.id} event={e} now={now} showTicker={false} timeStyle="age" />
      ))}

      {d?.nextEarnings ? (
        <>
          <SectionHeading>Next earnings</SectionHeading>
          <Rule />
          <KeyValue
            label="Date"
            value={`${formatDate(d.nextEarnings.date, now)}${d.nextEarnings.hour ? `, ${HOUR_LABELS[d.nextEarnings.hour]}` : ''}`}
          />
          {d.nextEarnings.epsEstimate !== null ? (
            <KeyValue label="EPS estimate" value={formatPrice(d.nextEarnings.epsEstimate)} />
          ) : null}
          {d.nextEarnings.revenueEstimate !== null ? (
            <KeyValue label="Revenue estimate" value={formatCompactMoney(d.nextEarnings.revenueEstimate)} />
          ) : null}
        </>
      ) : null}

      {sec?.kind !== 'etf' ? (
        <>
          <SectionHeading note="Open-market trades reported on Form 4, last 90 days.">Insider activity</SectionHeading>
          <Rule />
          {d && d.insiders.length > 0 ? (
            d.insiders.map((t, i) => (
              <KeyValue
                key={i}
                label={`${formatDate(t.date, now)} · ${t.role}${t.plan10b5 ? ' · planned sale' : ''}`}
                value={`${t.side === 'buy' ? 'Bought' : 'Sold'} ${formatCompactMoney(t.value)}`}
              />
            ))
          ) : (
            <Para tone="muted">No open-market buys of $100,000 or more, or sales of $1M or more.</Para>
          )}
        </>
      ) : null}

      {d?.analysts ? (
        <>
          <SectionHeading>Analysts</SectionHeading>
          <Rule />
          <View style={{ paddingHorizontal: space.side, paddingVertical: 10, flexDirection: 'row' }}>
            <Txt variant="small" tone="muted" style={{ flex: 1 }}> </Txt>
            {['Buy', 'Hold', 'Sell'].map((h) => (
              <Txt key={h} variant="small" tone="muted" align="right" style={{ width: 64 }}>
                {h}
              </Txt>
            ))}
          </View>
          <Rule />
          {(
            [
              ['This month', d.analysts.thisMonth],
              ['Last month', d.analysts.lastMonth],
            ] as const
          ).map(([label, c]) => (
            <View key={label}>
              <View style={{ paddingHorizontal: space.side, paddingVertical: 12, flexDirection: 'row' }}>
                <Txt variant="secondary" style={{ flex: 1 }}>
                  {label}
                </Txt>
                {[c.buy, c.hold, c.sell].map((n, i) => (
                  <Txt key={i} variant="secondary" numeric align="right" style={{ width: 64 }}>
                    {n}
                  </Txt>
                ))}
              </View>
              <Rule />
            </View>
          ))}
        </>
      ) : null}

      <View style={{ paddingHorizontal: space.side, paddingTop: 32 }}>
        {watching ? (
          <Button
            kind="secondary"
            label="Remove from watchlist"
            onPress={() => {
              remove(symbol);
              router.back();
            }}
          />
        ) : (
          <Button label="Add to watchlist" onPress={() => add(symbol)} />
        )}
      </View>
    </Screen>
  );
}
