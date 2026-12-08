// The top of the Updates tab: today's most important update as a large card with a serif
// headline and its one or two sentence summary. A price move tints the card green or red
// and shows its signed change on a badge.
import { router } from 'expo-router';
import { View } from 'react-native';

import { formatTime } from '@/lib/format';
import { space } from '@/theme';
import type { MarketEvent } from '@/types';

import { Card } from './Card';
import { ChangeBadge } from './ChangeBadge';
import { moveFraction } from './EventCard';
import { Txt } from './Txt';

export function LeadStory({ event, companyName }: { event: MarketEvent; companyName: string }) {
  const source = event.sources[0]?.name;
  const move = moveFraction(event);
  const tone = move === null || Number((move * 100).toFixed(2)) === 0 ? 'plain' : move > 0 ? 'up' : 'down';
  return (
    <View style={{ paddingHorizontal: space.side, paddingTop: 8 }}>
      <Card
        tone={tone}
        onPress={() => router.push({ pathname: '/event/[id]', params: { id: event.id } })}
        accessibilityLabel={`Top story. ${event.symbol}. ${event.title}`}
        style={{ gap: 8, paddingVertical: 18 }}
      >
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
          <Txt variant="small" tone="muted" style={{ flexShrink: 1 }}>
            Top story · {companyName} ({event.symbol})
          </Txt>
          {move !== null ? <ChangeBadge fraction={move} variant="small" /> : null}
        </View>
        <Txt variant="title">{event.title}</Txt>
        <Txt variant="body">{event.summary}</Txt>
        <Txt variant="small" tone="muted">
          {formatTime(event.occurredAt)}
          {source ? ` · ${source}` : ''}
        </Txt>
      </Card>
    </View>
  );
}
