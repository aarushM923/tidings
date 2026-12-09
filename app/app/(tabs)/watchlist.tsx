// Watchlist (SPEC 12.2, with the owner's design change of 2026-12-09): one card per stock
// with ticker, name, a month of closes, last price and the day's change on a badge, and one
// line with the latest event and its age. Sort by biggest move or A to Z. Swipe a card
// left to remove it.
import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { View } from 'react-native';

import { Button } from '@/components/Button';
import { AnalystBar } from '@/components/AnalystBar';
import { Card, CardStack } from '@/components/Card';
import { ChangeBadge } from '@/components/ChangeBadge';
import { Screen } from '@/components/Screen';
import { Segmented } from '@/components/Segmented';
import { Sparkline } from '@/components/Sparkline';
import { SwipeRow } from '@/components/SwipeRow';
import { Txt } from '@/components/Txt';
import { formatAge, formatDateline, formatPrice, formatTime } from '@/lib/format';
import { useCheckupAccess } from '@/lib/useCheckupAccess';
import { dayChange, lastDays, latestFor, type SortMode, sortSymbols, symbolsToFill } from '@/lib/market';
import { useAnalysts, useEvents, useNow, useQuotes } from '@/state/market';
import { useStore } from '@/state/store';
import { space } from '@/theme';

const SORTS = [
  { value: 'move', label: 'Biggest move' },
  { value: 'az', label: 'A to Z' },
] as const;

export default function Watchlist() {
  const { watchlist, remove, nameFor, fillMissing } = useStore();
  const now = useNow();
  const [sort, setSort] = useState<SortMode>('move');
  const { data: quotes, loading: quotesLoading } = useQuotes(watchlist);
  // A stock with no prices yet (its fill was missed or failed) is sent to the server to fill;
  // fillMissing remembers what it already asked, so this does not repeat.
  useEffect(() => {
    if (!quotesLoading) fillMissing(symbolsToFill(watchlist, quotes));
  }, [quotesLoading, quotes, watchlist, fillMissing]);
  const { data: events } = useEvents(watchlist);
  const { data: analysts } = useAnalysts(watchlist);
  const checkup = useCheckupAccess();
  const symbols = sortSymbols(watchlist, quotes, sort);
  // The newest price time on screen, for the "as of" line.
  const asOf = Object.values(quotes).reduce<Date | undefined>(
    (latest, q) => (!latest || q.asOf > latest ? q.asOf : latest),
    undefined,
  );

  return (
    <Screen
      title="Watchlist"
      dateline={formatDateline(now)}
      right={<Button kind="link" label="Add" onPress={() => router.push('/add')} />}
    >
      {symbols.length === 0 ? (
        <View style={{ paddingHorizontal: space.side, paddingTop: 24, gap: 20 }}>
          <Txt>Add the stocks you own or follow. We&apos;ll tell you when something important happens.</Txt>
          <Button label="Add stocks" onPress={() => router.push('/add')} />
        </View>
      ) : (
        <>
          {checkup.visible ? (
            <View style={{ paddingHorizontal: space.side, alignItems: 'flex-start' }}>
              <Button kind="link" label="Check-up: your holdings at a glance" onPress={() => router.push('/checkup')} />
            </View>
          ) : null}
          <Segmented options={SORTS} value={sort} onChange={setSort} accessibilityLabel="Sort" />
          <CardStack style={{ paddingTop: 8 }}>
          {symbols.map((symbol) => {
            const q = quotes[symbol];
            const name = nameFor(symbol) ?? symbol;
            const latest = latestFor(symbol, events);
            const rating = analysts[symbol];
            return (
              <SwipeRow key={symbol} label={symbol} onRemove={() => remove(symbol)}>
                <Card
                  onPress={() => router.push({ pathname: '/company/[symbol]', params: { symbol } })}
                  accessibilityLabel={`${symbol}, ${name}`}
                >
                  <View style={{ flexDirection: 'row', gap: 12, alignItems: 'center' }}>
                    <View style={{ flex: 1, minWidth: 0 }}>
                      <Txt variant="bodyStrong">{symbol}</Txt>
                      <Txt variant="secondary" tone="muted" numberOfLines={1}>
                        {name}
                      </Txt>
                    </View>
                    {q ? (
                      <>
                        <Sparkline
                          values={lastDays(q.history, 31, q.history[q.history.length - 1]?.date ?? '').map((h) => h.close)}
                          label={`${symbol} over the last month`}
                        />
                        <View style={{ alignItems: 'flex-end', minWidth: 88 }}>
                          <Txt numeric variant="bodyStrong">
                            {formatPrice(q.close)}
                          </Txt>
                          <View style={{ marginTop: 2 }}>
                            <ChangeBadge fraction={dayChange(q)} variant="small" />
                          </View>
                        </View>
                      </>
                    ) : null}
                  </View>
                  {latest ? (
                    <Txt variant="secondary" numberOfLines={1} style={{ marginTop: 10 }}>
                      {latest.title}
                      <Txt variant="secondary" tone="muted">
                        {` · ${formatAge(latest.occurredAt, now)}`}
                      </Txt>
                    </Txt>
                  ) : null}
                  {rating ? (
                    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginTop: 8 }}>
                      <AnalystBar counts={rating} width={56} />
                      <Txt variant="small" tone="muted" numeric numberOfLines={1} style={{ flexShrink: 1 }}>
                        Analysts {rating.buy} buy · {rating.hold} hold · {rating.sell} sell
                      </Txt>
                    </View>
                  ) : null}
                </Card>
              </SwipeRow>
            );
          })}
          </CardStack>
          {asOf ? (
            <View style={{ paddingHorizontal: space.side, paddingTop: 12 }}>
              <Txt variant="small" tone="muted">
                Prices as of {formatTime(asOf)} ET. Lines show the last month. Swipe a card left
                to remove it.
              </Txt>
            </View>
          ) : null}
        </>
      )}
    </Screen>
  );
}
