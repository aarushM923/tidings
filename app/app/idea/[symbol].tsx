// Idea detail (SPEC 11.5, 12.2): the evidence card and the disclaimer. Every line comes
// from stored numbers; the two-sentence summary is checked against them (Phase 8).
import { logEvent } from '@/lib/analytics';
import { useEffect } from 'react';
import { useLocalSearchParams } from 'expo-router';
import { View } from 'react-native';

import { Change } from '@/components/Change';
import { Disclaimer } from '@/components/Disclaimer';
import { Rule } from '@/components/Rule';
import { Screen } from '@/components/Screen';
import { KeyValue, Para, Row, SectionHeading } from '@/components/Section';
import { Txt } from '@/components/Txt';
import { formatDate, formatPrice } from '@/lib/format';
import { useIdeas, useIdeasNow } from '@/lib/ideasHooks';
import { space } from '@/theme';

export default function IdeaDetail() {
  const { symbol = '' } = useLocalSearchParams<{ symbol: string }>();
  useEffect(() => logEvent('view_idea', { symbol }), [symbol]);
  const now = useIdeasNow();
  const { data, loading, failed } = useIdeas();
  const idea = data?.ideas.find((i) => i.symbol === symbol);
  if (!idea || !data) {
    return (
      <Screen hasHeader>
        <Para tone="muted">
          {loading ? 'Loading.' : failed ? 'This idea could not load. Check your connection.' : 'This idea is no longer listed.'}
        </Para>
        <Disclaimer />
      </Screen>
    );
  }
  return (
    <Screen hasHeader>
      <View style={{ paddingHorizontal: space.side, gap: 4, paddingBottom: 8 }}>
        <Txt variant="small" tone="muted">
          Idea to research · rank {idea.rank} of 10
        </Txt>
        <Txt variant="title" accessibilityRole="header">
          {idea.name}
        </Txt>
        <Txt variant="secondary" tone="muted">
          {idea.symbol} · {idea.sector}
        </Txt>
        <Txt style={{ marginTop: 10 }}>{idea.summary}</Txt>
      </View>

      <SectionHeading>Since publication</SectionHeading>
      <Rule />
      <KeyValue label={`Price on ${formatDate(data.publishedOn, now)}`} value={formatPrice(idea.entryPrice)} />
      <KeyValue label="Last close" value={formatPrice(idea.lastPrice)} />
      <KeyValue label="Change" value={<Change fraction={idea.lastPrice / idea.entryPrice - 1} />} />

      <SectionHeading note={`Combined score ${idea.composite.toFixed(2)}, the average of the three below.`}>
        Why it ranks here
      </SectionHeading>
      <Rule />
      {idea.factors.map((f) => (
        <Row key={f.name}>
          <View style={{ gap: 2 }}>
            <Txt variant="secondaryStrong">{f.name}</Txt>
            <Txt variant="secondary">{f.text}</Txt>
          </View>
        </Row>
      ))}

      <SectionHeading note="Not part of the score.">Context</SectionHeading>
      <Rule />
      {idea.context.map((c) => (
        <Row key={c}>
          <Txt variant="secondary">{c}</Txt>
        </Row>
      ))}

      <SectionHeading>Risks</SectionHeading>
      <Rule />
      {idea.risks.length === 0 ? (
        <Row>
          <Txt variant="secondary" tone="muted">
            None of the four risk checks apply this month.
          </Txt>
        </Row>
      ) : (
        idea.risks.map((r) => (
          <Row key={r}>
            <Txt variant="secondary">{r}</Txt>
          </Row>
        ))
      )}
      <Disclaimer />
    </Screen>
  );
}
