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
import { events, FAKE_NOW, securityFor } from '@/fake/market';
import { formatDate, formatTime } from '@/lib/format';
import { newestFirst } from '@/lib/market';
import { space } from '@/theme';

export default function EventScreen() {
  const { id = '' } = useLocalSearchParams<{ id: string }>();
  const e = events.find((x) => x.id === id);
  if (!e) {
    return (
      <Screen hasHeader>
        <Para tone="muted">This update is no longer available.</Para>
      </Screen>
    );
  }
  const name = securityFor(e.symbol)?.name ?? e.symbol;
  const recent = newestFirst(events.filter((x) => x.symbol === e.symbol && x.id !== e.id)).slice(0, 5);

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
          {formatDate(e.occurredAt, FAKE_NOW)}, {formatTime(e.occurredAt)} ET
          {e.tier === 1 ? ' · Important' : ''}
        </Txt>
        <Txt style={{ marginTop: 6 }}>{e.summary}</Txt>
      </View>

      <SectionHeading>The numbers</SectionHeading>
      <Rule />
      {e.numbers.map((n) => (
        <KeyValue key={n.label} label={n.label} value={n.value} />
      ))}

      <SectionHeading>Sources</SectionHeading>
      <View style={{ paddingHorizontal: space.side }}>
        {e.sources.map((s) => (
          <Button key={s.name} kind="link" label={s.name} onPress={() => Linking.openURL(s.url)} />
        ))}
      </View>

      {recent.length > 0 ? (
        <>
          <SectionHeading>{`More on ${e.symbol}`}</SectionHeading>
          <Rule />
          {recent.map((r) => (
            <EventRow key={r.id} event={r} now={FAKE_NOW} showTicker={false} timeStyle="age" />
          ))}
        </>
      ) : null}
    </Screen>
  );
}
