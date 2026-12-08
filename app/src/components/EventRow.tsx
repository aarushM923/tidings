// One event in a list: ticker, the one-line text, then the time and source name.
import { router } from 'expo-router';
import { View } from 'react-native';

import { formatAge, formatTime } from '@/lib/format';
import type { MarketEvent } from '@/types';

import { Row } from './Section';
import { Txt } from './Txt';

type Props = { event: MarketEvent; now: Date; showTicker?: boolean; timeStyle?: 'clock' | 'age' };

export function EventRow({ event, now, showTicker = true, timeStyle = 'clock' }: Props) {
  const when = timeStyle === 'clock' ? formatTime(event.occurredAt) : formatAge(event.occurredAt, now);
  const source = event.sources[0]?.name;
  return (
    <Row
      onPress={() => router.push({ pathname: '/event/[id]', params: { id: event.id } })}
      accessibilityLabel={`${showTicker ? `${event.symbol}. ` : ''}${event.title}. ${when}`}
    >
      <View style={{ flexDirection: 'row', gap: 12 }}>
        {showTicker ? (
          <Txt variant="bodyStrong" style={{ width: 60 }}>
            {event.symbol}
          </Txt>
        ) : null}
        <View style={{ flex: 1, gap: 4 }}>
          <Txt>{event.title}</Txt>
          <Txt variant="small" tone="muted">
            {when}
            {source ? ` · ${source}` : ''}
            {event.tier === 1 ? ' · Important' : ''}
          </Txt>
        </View>
      </View>
    </Row>
  );
}
