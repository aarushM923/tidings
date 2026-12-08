// Event (SPEC 12.2): the full text, the numbers behind it, every source link, and the
// company's recent events below. Opened from lists and from notifications
// (tidings://event/<id>).
import { logEvent } from '@/lib/analytics';
import { useEffect } from 'react';
import { router, useLocalSearchParams } from 'expo-router';
import { Linking, View } from 'react-native';

import { Button } from '@/components/Button';
import { Card, CardHeading, CardLine, CardStack } from '@/components/Card';
import { ChangeBadge } from '@/components/ChangeBadge';
import { EventCard, moveFraction } from '@/components/EventCard';
import { Screen } from '@/components/Screen';
import { Para } from '@/components/Section';
import { Txt } from '@/components/Txt';
import { formatDate, formatTime } from '@/lib/format';
import { useEvent, useNow } from '@/state/market';
import { useStore } from '@/state/store';
import { space } from '@/theme';

export default function EventScreen() {
  const { id = '' } = useLocalSearchParams<{ id: string }>();
  useEffect(() => logEvent('view_event', { id }), [id]);
  const { nameFor } = useStore();
  const now = useNow();
  const { data, loading, failed } = useEvent(id);
  const e = data.event;
  if (!e) {
    return (
      <Screen hasHeader>
        <Para tone="muted">
          {loading
            ? 'Loading.'
            : failed
              ? 'This update could not load. Check your connection and try again.'
              : 'This update is no longer available.'}
        </Para>
      </Screen>
    );
  }
  const name = nameFor(e.symbol) ?? e.symbol;
  const recent = data.recent;
  const move = moveFraction(e);
  const tone = move === null || Number((move * 100).toFixed(2)) === 0 ? 'plain' : move > 0 ? 'up' : 'down';

  return (
    <Screen hasHeader>
      <CardStack style={{ paddingTop: 4 }}>
        <Card tone={tone} style={{ gap: 10 }}>
          <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
            <View style={{ flexShrink: 1 }}>
              <Button
                kind="link"
                label={`${name} (${e.symbol})`}
                onPress={() => router.push({ pathname: '/company/[symbol]', params: { symbol: e.symbol } })}
              />
            </View>
            {move !== null ? <ChangeBadge fraction={move} /> : null}
          </View>
          <Txt variant="title" accessibilityRole="header">
            {e.title}
          </Txt>
          <Txt variant="secondary" tone="muted">
            {formatDate(e.occurredAt, now)}, {formatTime(e.occurredAt)} ET
            {e.tier === 1 ? ' · Important' : ''}
          </Txt>
          <Txt style={{ marginTop: 4 }}>{e.summary}</Txt>
        </Card>
      </CardStack>

      {e.numbers.length > 0 ? (
        <>
          <CardHeading>The numbers</CardHeading>
          <CardStack>
            <Card>
              {e.numbers.map((n) => (
                <CardLine key={n.label} label={n.label} value={n.value} />
              ))}
            </Card>
          </CardStack>
        </>
      ) : null}

      {e.sources.length > 0 ? (
        <>
          <CardHeading>Sources</CardHeading>
          <View style={{ paddingHorizontal: space.side }}>
            {e.sources.map((s, i) => (
              <Button key={`${i}-${s.url}`} kind="link" label={s.name} onPress={() => Linking.openURL(s.url)} />
            ))}
          </View>
        </>
      ) : null}

      {recent.length > 0 ? (
        <>
          <CardHeading>{`More on ${e.symbol}`}</CardHeading>
          <CardStack>
            {recent.map((r) => (
              <EventCard key={r.id} event={r} now={now} showTicker={false} timeStyle="age" />
            ))}
          </CardStack>
        </>
      ) : null}
    </Screen>
  );
}
