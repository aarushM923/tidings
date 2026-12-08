// The top of the Updates tab: today's most important update shown like a front-page
// story, with a serif headline and its one or two sentence summary.
import { router } from 'expo-router';
import { Pressable, View } from 'react-native';

import { formatTime } from '@/lib/format';
import { space, useTheme } from '@/theme';
import type { MarketEvent } from '@/types';

import { Rule } from './Rule';
import { Txt } from './Txt';

export function LeadStory({ event, companyName }: { event: MarketEvent; companyName: string }) {
  const colors = useTheme();
  const source = event.sources[0]?.name;
  return (
    <View>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`Top story. ${event.symbol}. ${event.title}`}
        onPress={() => router.push({ pathname: '/event/[id]', params: { id: event.id } })}
        style={({ pressed }) => ({
          paddingHorizontal: space.side,
          paddingTop: 16,
          paddingBottom: 18,
          gap: 8,
          backgroundColor: pressed ? colors.rule : 'transparent',
        })}
      >
        <Txt variant="small" tone="muted">
          Top story · {companyName} ({event.symbol})
        </Txt>
        <Txt variant="title">
          {event.title}
        </Txt>
        <Txt variant="body">{event.summary}</Txt>
        <Txt variant="small" tone="muted">
          {formatTime(event.occurredAt)}
          {source ? ` · ${source}` : ''}
        </Txt>
      </Pressable>
      <Rule />
    </View>
  );
}
