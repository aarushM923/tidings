// Company (SPEC 12.2, with the owner's design change of 2026-12-09).
//
// The top card shows the name, price and change, an interactive chart and the 1D, 1W, 1M
// and 1Y buttons. The card and chart are tinted green or red by the chosen range's change.
// Drag across the chart to read the price at any point; a dot marks a day with an event,
// and tapping it shows that event under the chart. Below: what happened (event cards), next
// earnings and analysts side by side, insider activity, and "Remove from watchlist".
// Everything is read from Supabase each time the screen comes into view.
import { logEvent } from '@/lib/analytics';
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { View } from 'react-native';

import { AnalystBar, buyShare } from '@/components/AnalystBar';
import { Button } from '@/components/Button';
import { SharesField } from '@/components/SharesField';
import { useCheckupAccess } from '@/lib/useCheckupAccess';
import { Card, CardHeading, CardLine, CardStack, type CardTone } from '@/components/Card';
import { ChangeBadge } from '@/components/ChangeBadge';
import { EventCard } from '@/components/EventCard';
import { PriceChart } from '@/components/PriceChart';
import { RangePicker } from '@/components/RangePicker';
import { Screen } from '@/components/Screen';
import { Para } from '@/components/Section';
import { Txt } from '@/components/Txt';
import { buildRange, markersFor, type Marker, nyDate, type Range, RANGES } from '@/lib/chartRanges';
import { formatChangeMoney, formatCompactMoney, formatDate, formatPrice, formatTime } from '@/lib/format';
import { dayChange } from '@/lib/market';
import { useCompany, useNow } from '@/state/market';
import { useStore } from '@/state/store';
import { fonts, space } from '@/theme';
import type { AnalystCounts, Earnings, MarketEvent } from '@/types';

const HOUR_LABELS: Record<NonNullable<Earnings['hour']>, string> = {
  bmo: 'before the open',
  amc: 'after the close',
  dmh: 'during market hours',
};

// What to say when a range has fewer than two points to draw.
const EMPTY_CHART: Record<Range, string> = {
  '1D': 'The 1D chart fills in as prices are recorded through the day.',
  '1W': 'The 1W chart fills in as prices are recorded.',
  '1M': 'The chart fills in as daily closes are recorded.',
  '1Y': 'The chart fills in as daily closes are recorded.',
};

function toneOf(fraction: number): CardTone {
  const rounded = Number((fraction * 100).toFixed(2));
  return rounded > 0 ? 'up' : rounded < 0 ? 'down' : 'plain';
}

export default function Company() {
  const { symbol = '' } = useLocalSearchParams<{ symbol: string }>();
  useEffect(() => logEvent('view_company', { symbol }), [symbol]);
  const { watchlist, add, remove, nameFor } = useStore();
  const checkup = useCheckupAccess();
  const now = useNow();
  const { data, loading, failed } = useCompany(symbol);
  const { security: sec, quote: q, intraday, events: timeline, detail: d } = data;
  const [picked, setPicked] = useState<Range | null>(null);
  const [scrubIndex, setScrubIndex] = useState<number | null>(null);
  const [selected, setSelected] = useState<MarketEvent | null>(null);
  const watching = watchlist.includes(symbol);
  const name = sec?.name ?? nameFor(symbol) ?? symbol;
  // "AAPL · Information Technology", "INFY · ADR"; funds and ADRs have no sector.
  const subtitle = [symbol, sec?.kind === 'adr' ? 'ADR' : null, sec?.sector || null].filter(Boolean).join(' · ');

  // Open on the first range that has a line to draw, in this order (1D during the day).
  const opening = useMemo<Range>(() => {
    if (!q) return '1M';
    const order: Range[] = ['1D', '1M', '1Y', '1W'];
    return order.find((x) => buildRange(x, q, intraday, now).points.length >= 2) ?? '1M';
  }, [q, intraday, now]);
  const range: Range = picked ?? opening;
  const r = useMemo(() => (q ? buildRange(range, q, intraday, now) : null), [q, intraday, now, range]);
  const markers = useMemo(() => (r ? markersFor(r.points, timeline, r.intraday) : []), [r, timeline]);

  const last = r?.points[r.points.length - 1];
  const scrub = scrubIndex !== null ? r?.points[scrubIndex] : undefined;
  // The change shown on the badge: to the point under the finger, else to the latest price.
  const end = scrub?.value ?? (range === '1D' ? q?.close : last?.value) ?? q?.close ?? 0;
  const base = r?.base ?? q?.prevClose ?? 0;
  const change = base ? end / base - 1 : 0;
  const tone = q ? toneOf(r && r.points.length >= 2 ? (last?.value ?? 0) / base - 1 : dayChange(q)) : 'plain';
  // While the finger is on a dot, show that event under the chart.
  const scrubEvent = scrubIndex !== null ? markers.find((m) => m.index === scrubIndex)?.event : undefined;
  const shown = scrubEvent ?? selected;

  const pick = (next: Range) => {
    setPicked(next);
    setSelected(null);
  };

  return (
    <Screen hasHeader>
      <CardStack style={{ paddingTop: 4 }}>
        <Card tone={tone}>
          <View style={{ flexDirection: 'row', alignItems: 'flex-start', gap: 12 }}>
            <View style={{ flex: 1 }}>
              <Txt variant="heading" accessibilityRole="header">
                {name}
              </Txt>
              <Txt variant="small" tone="muted">
                {subtitle}
              </Txt>
            </View>
            {q ? <ChangeBadge fraction={change} /> : null}
          </View>

          {q ? (
            <>
              <Txt numeric style={{ fontFamily: fonts.sansMedium, fontSize: 34, lineHeight: 42, marginTop: 10 }}>
                {formatPrice(end)}
              </Txt>
              {scrub ? (
                <Txt variant="secondary" tone="muted" numeric>
                  {scrub.label}
                </Txt>
              ) : (
                <Txt variant="secondary" numeric tone={tone === 'up' ? 'up' : tone === 'down' ? 'down' : 'muted'}>
                  {formatChangeMoney(end - base)} {r?.period ?? 'today'}
                  <Txt variant="secondary" tone="muted">
                    {` · as of ${formatTime(q.asOf)} ET`}
                  </Txt>
                </Txt>
              )}

              <View style={{ marginTop: 12, marginHorizontal: -6 }}>
                {r && r.points.length >= 2 ? (
                  <PriceChart
                    points={r.points}
                    tone={tone === 'up' ? 'up' : tone === 'down' ? 'down' : 'flat'}
                    markers={markers}
                    baseline={range === '1D' ? q.prevClose : undefined}
                    scrubIndex={scrubIndex}
                    onScrub={setScrubIndex}
                    onMarker={(m: Marker) => setSelected(m.event)}
                    accessibilityLabel={`${name} price, ${r.period}, from ${formatPrice(r.points[0]?.value ?? 0)} to ${formatPrice(last?.value ?? 0)}`}
                  />
                ) : (
                  <View style={{ height: 120, justifyContent: 'center', paddingHorizontal: 6 }}>
                    <Txt variant="secondary" tone="muted">
                      {EMPTY_CHART[range]}
                    </Txt>
                  </View>
                )}
              </View>
              <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginTop: 10, flexWrap: 'wrap', gap: 8 }}>
                <RangePicker ranges={RANGES} value={range} onChange={pick} />
                {markers.length > 0 ? (
                  <Txt variant="small" tone="muted">
                    Dots mark events
                  </Txt>
                ) : null}
              </View>
            </>
          ) : null}
        </Card>

        {shown ? <EventCard event={shown} now={now} showTicker={false} timeStyle="age" /> : null}
      </CardStack>

      {loading ? <Para tone="muted">Loading.</Para> : null}
      {failed && !q && timeline.length === 0 ? (
        <Para tone="muted">This page could not load. Check your connection and try again.</Para>
      ) : null}
      {!loading && !failed && !q ? (
        <Para tone="muted">
          No price for {symbol} yet. Prices are checked every 15 minutes while the market is open.
        </Para>
      ) : null}

      {d && (d.nextEarnings || d.analysts) ? (
        <CardStack style={{ flexDirection: 'row', flexWrap: 'wrap', paddingTop: space.gap }}>
          {d.nextEarnings ? <EarningsCard e={d.nextEarnings} now={now} /> : null}
          {d.analysts ? <AnalystsCard thisMonth={d.analysts.thisMonth} lastMonth={d.analysts.lastMonth} /> : null}
        </CardStack>
      ) : null}

      <CardHeading>What happened</CardHeading>
      <CardStack>
        {!loading && timeline.length === 0 ? (
          <Txt variant="secondary" tone="muted">
            Nothing new in the last 30 days.
          </Txt>
        ) : null}
        {timeline.map((e) => (
          <EventCard key={e.id} event={e} now={now} showTicker={false} timeStyle="age" />
        ))}
      </CardStack>

      {sec?.kind !== 'etf' ? (
        <>
          <CardHeading note="Open-market trades reported on Form 4, last 90 days.">Insider activity</CardHeading>
          <CardStack>
            <Card>
              {d && d.insiders.length > 0 ? (
                d.insiders.map((t, i) => (
                  <CardLine
                    key={i}
                    label={`${formatDate(t.date, now)} · ${t.role}${t.plan10b5 ? ' · planned sale' : ''}`}
                    value={`${t.side === 'buy' ? 'Bought' : 'Sold'} ${formatCompactMoney(t.value)}`}
                  />
                ))
              ) : (
                <Txt variant="secondary" tone="muted">
                  No open-market buys of $100,000 or more, or sales of $1M or more.
                </Txt>
              )}
            </Card>
          </CardStack>
        </>
      ) : null}

      {watching && checkup.visible ? (
        <View style={{ paddingHorizontal: space.side, paddingTop: 24 }}>
          <SharesField key={`${symbol}:${checkup.shares[symbol]}`} symbol={symbol} initial={checkup.shares[symbol]} />
        </View>
      ) : null}
      <View style={{ paddingHorizontal: space.side, paddingTop: 20 }}>
        <Button
          kind="link"
          label={`Ask a question about ${symbol}`}
          onPress={() => router.push({ pathname: '/ask/[symbol]', params: { symbol } })}
        />
      </View>
      <View style={{ paddingHorizontal: space.side, paddingTop: 8 }}>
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

// Half-width cards; at large text sizes they wrap to one per line.
const HALF = { flexGrow: 1, flexBasis: 150 } as const;

function EarningsCard({ e, now }: { e: Earnings; now: Date }) {
  // Whole days from today to the report, in New York dates.
  const days = Math.round((Date.parse(nyDate(e.date)) - Date.parse(nyDate(now))) / 86_400_000);
  return (
    <Card style={HALF}>
      <Txt variant="small" tone="muted">
        Next earnings
      </Txt>
      <Txt variant="bodyStrong" style={{ marginTop: 2 }}>
        {formatDate(e.date, now)}
      </Txt>
      <Txt variant="small" tone="muted">
        {days === 0 ? 'Today' : days === 1 ? 'Tomorrow' : `In ${days} days`}
        {e.hour ? `, ${HOUR_LABELS[e.hour]}` : ''}
      </Txt>
      {e.epsEstimate !== null ? (
        <Txt variant="small" tone="muted" numeric style={{ marginTop: 6 }}>
          EPS estimate {formatPrice(e.epsEstimate)}
        </Txt>
      ) : null}
      {e.revenueEstimate !== null ? (
        <Txt variant="small" tone="muted" numeric>
          Revenue estimate {formatCompactMoney(e.revenueEstimate)}
        </Txt>
      ) : null}
    </Card>
  );
}

// Buy, hold and sell as one bar split in three, with the counts printed under it.
function AnalystsCard({ thisMonth: c, lastMonth: l }: { thisMonth: AnalystCounts; lastMonth: AnalystCounts }) {
  return (
    <Card style={HALF}>
      <Txt variant="small" tone="muted">
        Analyst ratings
      </Txt>
      <Txt variant="bodyStrong" numeric style={{ marginTop: 2 }}>
        {buyShare(c)}% rate it buy
      </Txt>
      <View style={{ marginVertical: 8 }}>
        <AnalystBar counts={c} />
      </View>
      <Txt variant="small" numeric>
        {c.buy} buy · {c.hold} hold · {c.sell} sell
      </Txt>
      <Txt variant="small" tone="muted" numeric>
        Last month {l.buy} · {l.hold} · {l.sell}
      </Txt>
    </Card>
  );
}
