// Updates (SPEC 12.2): every event for the user's stocks, newest first, under day headings.
// Filter: All, or Important only (tier 1).
import { useState } from 'react';
import { View } from 'react-native';

import { EventRow } from '@/components/EventRow';
import { LeadStory } from '@/components/LeadStory';
import { Rule } from '@/components/Rule';
import { Screen } from '@/components/Screen';
import { Segmented } from '@/components/Segmented';
import { Txt } from '@/components/Txt';
import { events, FAKE_NOW, securityFor } from '@/fake/market';
import { formatDateline, formatDayHeading } from '@/lib/format';
import { groupByDay, pickLead } from '@/lib/market';
import { useStore } from '@/state/store';
import { space } from '@/theme';

const FILTERS = [
  { value: 'all', label: 'All' },
  { value: 'important', label: 'Important only' },
] as const;

export default function Updates() {
  const { watchlist } = useStore();
  const [filter, setFilter] = useState<'all' | 'important'>('all');
  const mine = events.filter((e) => watchlist.includes(e.symbol) && (filter === 'all' || e.tier === 1));
  const heading = (d: Date) => formatDayHeading(d, FAKE_NOW);
  const lead = pickLead(mine, (d) => heading(d) === 'Today');
  // The lead story is shown on its own at the top, so leave it out of the list below.
  const groups = groupByDay(
    mine.filter((e) => e.id !== lead?.id),
    heading,
  );

  return (
    <Screen title="Updates" dateline={formatDateline(FAKE_NOW)}>
      <Segmented options={FILTERS} value={filter} onChange={setFilter} accessibilityLabel="Filter" />
      <Rule />
      {lead ? <LeadStory event={lead} companyName={securityFor(lead.symbol)?.name ?? lead.symbol} /> : null}
      {groups.length === 0 && !lead ? (
        <View style={{ padding: space.side }}>
          <Txt tone="muted">
            {watchlist.length === 0
              ? 'Add stocks to your watchlist to see updates here.'
              : 'Nothing new for your stocks this week.'}
          </Txt>
        </View>
      ) : null}
      {groups.map((g) => (
        <View key={g.title}>
          <View style={{ paddingHorizontal: space.side, paddingTop: 20, paddingBottom: 6 }}>
            <Txt variant="secondaryStrong" tone="muted" accessibilityRole="header">
              {g.title}
            </Txt>
          </View>
          <Rule />
          {g.data.map((e) => (
            <EventRow key={e.id} event={e} now={FAKE_NOW} />
          ))}
        </View>
      ))}
    </Screen>
  );
}
