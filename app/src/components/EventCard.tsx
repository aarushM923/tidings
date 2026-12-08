// One event as a card: the ticker (in lists that mix stocks), the one-line text, and the
// time, source and "Important" for tier 1. A price move shows its signed change on a badge.
// Tapping it opens the event.
import { router } from 'expo-router';
import { View } from 'react-native';

import { formatAge, formatTime } from '@/lib/format';
import type { MarketEvent } from '@/types';

import { Card } from './Card';
import { ChangeBadge } from './ChangeBadge';
import { Txt } from './Txt';

type Props = { event: MarketEvent; now: Date; showTicker?: boolean; timeStyle?: 'clock' | 'age' };

// The percent of a price move as a fraction, read from its "Change" number, which the
// worker writes as "−$22.83 (−6.19%)". Other events have none.
export function moveFraction(event: MarketEvent): number | null {
  if (event.kind !== 'price_move') return null;
  const row = event.numbers.find((n) => n.label === 'Change');
  const m = row?.value.match(/\(([−+-]?[\d.,]+)%\)/);
  if (!m?.[1]) return null;
  const n = Number(m[1].replace('−', '-').replace(/[+,]/g, ''));
  return Number.isFinite(n) ? n / 100 : null;
}

export function EventCard({ event, now, showTicker = true, timeStyle = 'clock' }: Props) {
  const when = timeStyle === 'clock' ? formatTime(event.occurredAt) : formatAge(event.occurredAt, now);
  const source = event.sources[0]?.name;
  const move = moveFraction(event);
  return (
    <Card
      onPress={() => router.push({ pathname: '/event/[id]', params: { id: event.id } })}
      accessibilityLabel={`${showTicker ? `${event.symbol}. ` : ''}${event.title}. ${when}`}
    >
      <View style={{ flexDirection: 'row', gap: 12, alignItems: 'flex-start' }}>
        <View style={{ flex: 1, gap: 4 }}>
          {showTicker ? <Txt variant="secondaryStrong">{event.symbol}</Txt> : null}
          <Txt>{event.title}</Txt>
          <Txt variant="small" tone="muted">
            {when}
            {source ? ` · ${source}` : ''}
            {event.tier === 1 ? ' · Important' : ''}
          </Txt>
        </View>
        {move !== null ? <ChangeBadge fraction={move} variant="small" /> : null}
      </View>
    </Card>
  );
}
