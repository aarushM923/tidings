// Event (SPEC 12.2): the full text, the numbers behind it, every source link, and the
// company's recent events below. Opened from lists and from notifications
// (tidings://event/<id>).
import { router, useLocalSearchParams } from 'expo-router';
import { Linking, View } from 'react-native';

import { Button } from '@/components/Button';
import { EventRow } from '@/components/EventRow';
import { Rule } from '@/components/Rule';
import { Screen } from '@/components/Screen';
import { KeyValue, Para, SectionHeading } from '@/components/Section';
import { Txt } from '@/components/Txt';
import { formatDate, formatTime } from '@/lib/format';
import { useEvent, useNow } from '@/state/market';
import { useStore } from '@/state/store';
import { space } from '@/theme';

export default function EventScreen() {
  const { id = '' } = useLocalSearchParams<{ id: string }>();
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

  return (
    <Screen hasHeader>
      <View style={{ paddingHorizontal: space.side, gap: 10, paddingBottom: 8 }}>
        <Button
          kind="link"
          label={`${name} (${e.symbol})`}
          onPress={() => router.push({ pathname: '/company/[symbol]', params: { symbol: e.symbol } })}
        />
        <Txt variant="title" accessibilityRole="header">
          {e.title}
        </Txt>
        <Txt variant="secondary" tone="muted">
          {formatDate(e.occurredAt, now)}, {formatTime(e.occurredAt)} ET
          {e.tier === 1 ? ' · Important' : ''}
        </Txt>
        <Txt style={{ marginTop: 6 }}>{e.summary}</Txt>
      </View>

      <SectionHeading>The numbers</SectionHeading>
      <Rule />
      {e.numbers.map((n) => (
        <KeyValue key={n.label} label={n.label} value={n.value} />
      ))}

      {e.sources.length > 0 ? (
        <>
          <SectionHeading>Sources</SectionHeading>
          <View style={{ paddingHorizontal: space.side }}>
            {e.sources.map((s, i) => (
              <Button key={`${i}-${s.url}`} kind="link" label={s.name} onPress={() => Linking.openURL(s.url)} />
            ))}
          </View>
        </>
      ) : null}

      {recent.length > 0 ? (
        <>
          <SectionHeading>{`More on ${e.symbol}`}</SectionHeading>
          <Rule />
          {recent.map((r) => (
            <EventRow key={r.id} event={r} now={now} showTicker={false} timeStyle="age" />
          ))}
        </>
      ) : null}
    </Screen>
  );
}
