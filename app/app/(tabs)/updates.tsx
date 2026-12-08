// Updates (SPEC 12.2, cards since the owner's design change of 2026-12-09): every event for the user's stocks, newest first, under day headings.
// Filter: All, or Important only (tier 1). Reads the last 30 days of events each time the
// tab comes into view.
import { useState } from 'react';
import { View } from 'react-native';

import { CardStack } from '@/components/Card';
import { EventCard } from '@/components/EventCard';
import { LeadStory } from '@/components/LeadStory';
import { Screen } from '@/components/Screen';
import { Segmented } from '@/components/Segmented';
import { Txt } from '@/components/Txt';
import { formatDateline, formatDayHeading } from '@/lib/format';
import { groupByDay, pickLead } from '@/lib/market';
import { useEvents, useNow } from '@/state/market';
import { useStore } from '@/state/store';
import { space } from '@/theme';

const FILTERS = [
  { value: 'all', label: 'All' },
  { value: 'important', label: 'Important only' },
] as const;

export default function Updates() {
  const { watchlist, nameFor } = useStore();
  const now = useNow();
  const [filter, setFilter] = useState<'all' | 'important'>('all');
  const { data: events, loading, failed } = useEvents(watchlist);
  const mine = events.filter((e) => filter === 'all' || e.tier === 1);
  const heading = (d: Date) => formatDayHeading(d, now);
  const lead = pickLead(mine, (d) => heading(d) === 'Today');
  // The lead story is shown on its own at the top, so leave it out of the list below.
  const groups = groupByDay(
    mine.filter((e) => e.id !== lead?.id),
    heading,
  );

  return (
    <Screen title="Updates" dateline={formatDateline(now)}>
      <Segmented options={FILTERS} value={filter} onChange={setFilter} accessibilityLabel="Filter" />
      {lead ? <LeadStory event={lead} companyName={nameFor(lead.symbol) ?? lead.symbol} /> : null}
      {groups.length === 0 && !lead ? (
        <View style={{ padding: space.side }}>
          <Txt tone="muted">
            {watchlist.length === 0
              ? 'Add stocks to your watchlist to see updates here.'
              : loading
                ? 'Loading updates.'
                : failed
                  ? 'Updates could not load. Check your connection and open this tab again.'
                  : filter === 'important'
                    ? 'Nothing important for your stocks in the last 30 days.'
                    : 'Nothing new for your stocks in the last 30 days.'}
          </Txt>
        </View>
      ) : null}
      {groups.map((g) => (
        <View key={g.title}>
          <View style={{ paddingHorizontal: space.side, paddingTop: 22, paddingBottom: 8 }}>
            <Txt variant="secondaryStrong" tone="muted" accessibilityRole="header">
              {g.title}
            </Txt>
          </View>
          <CardStack>
            {g.data.map((e) => (
              <EventCard key={e.id} event={e} now={now} />
            ))}
          </CardStack>
        </View>
      ))}
    </Screen>
  );
}
