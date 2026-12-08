// Ideas tab. Until the lawyer review (gate H10) IDEAS_ENABLED is false and the tab shows
// only "Ideas start after review" and the methodology (SPEC 11.6).
import { router } from 'expo-router';
import { View } from 'react-native';

import { Button } from '@/components/Button';
import { Disclaimer } from '@/components/Disclaimer';
import { IdeasList } from '@/components/IdeasList';
import { IdeasState } from '@/components/IdeasState';
import { Rule } from '@/components/Rule';
import { Screen } from '@/components/Screen';
import { Txt } from '@/components/Txt';
import { IDEAS_ENABLED } from '@/config';
import { formatDateline } from '@/lib/format';
import { useIdeas, useIdeasNow } from '@/lib/ideasHooks';
import { space } from '@/theme';

export default function Ideas() {
  if (IDEAS_ENABLED) return <PublishedIdeas />;
  return <IdeasAfterReview />;
}

function PublishedIdeas() {
  const now = useIdeasNow();
  const { data, loading, failed } = useIdeas();
  return (
    <Screen title="Ideas" dateline={formatDateline(now)}>
      {data ? <IdeasList data={data} /> : <IdeasState loading={loading} failed={failed} />}
      {data ? null : <Disclaimer />}
    </Screen>
  );
}

function IdeasAfterReview() {
  const now = useIdeasNow();
  return (
    <Screen title="Ideas" dateline={formatDateline(now)}>
      <View style={{ paddingHorizontal: space.side, gap: 12, paddingBottom: 16 }}>
        <Txt variant="heading">Ideas start after review</Txt>
        <Txt>
          Once a month we will publish 10 stocks to research, picked by fixed rules on profit, price
          and price trend, with a public scoreboard of every pick against the S&amp;P 500.
        </Txt>
        <Txt tone="muted">
          A securities lawyer reviews this section before it starts. Until then you can read how the
          ideas will be picked.
        </Txt>
      </View>
      <Rule />
      <View style={{ paddingHorizontal: space.side, paddingTop: 8 }}>
        <Button kind="link" label="How these are picked" onPress={() => router.push('/methodology')} />
        {/* Development builds only: lets the owner review the Ideas screens with sample data
            before launch. __DEV__ is false in store builds, so users never see this link. */}
        {__DEV__ ? (
          <Button kind="link" label="Preview the ideas (development only)" onPress={() => router.push('/ideas-preview')} />
        ) : null}
      </View>
      <Disclaimer />
    </Screen>
  );
}
