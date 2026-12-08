// The month's 10 ideas (SPEC 11.1, 12.2): rank, ticker, name, one-line reason and the
// return since publication, then links to the scoreboard and methodology, then the
// disclaimer. The list is the same for every reader; nothing here reads the user's data.
import { router } from 'expo-router';
import { View } from 'react-native';

import { formatDate } from '@/lib/format';
import type { IdeasMonth } from '@/lib/ideasData';
import { useIdeasNow } from '@/lib/ideasHooks';
import { space } from '@/theme';

import { Button } from './Button';
import { Change } from './Change';
import { Disclaimer } from './Disclaimer';
import { Rule } from './Rule';
import { Row } from './Section';
import { Txt } from './Txt';

export function IdeasList({ data }: { data: IdeasMonth }) {
  const now = useIdeasNow();
  return (
    <View>
      <View style={{ paddingHorizontal: space.side, paddingBottom: 12, gap: 4 }}>
        <Txt variant="heading" accessibilityRole="header">
          {data.month} ideas to research
        </Txt>
        <Txt variant="secondary" tone="muted">
          Published {formatDate(data.publishedOn, now)} by fixed rules. Return is the price change since then.
        </Txt>
      </View>
      <Rule />
      {data.ideas.map((i) => (
        <Row
          key={i.symbol}
          onPress={() => router.push({ pathname: '/idea/[symbol]', params: { symbol: i.symbol } })}
          accessibilityLabel={`Rank ${i.rank}, ${i.symbol}, ${i.name}`}
        >
          <View style={{ flexDirection: 'row', gap: 12 }}>
            <Txt variant="secondary" tone="muted" numeric style={{ width: 22 }}>
              {i.rank}
            </Txt>
            <View style={{ flex: 1, minWidth: 0, gap: 2 }}>
              <View style={{ flexDirection: 'row', gap: 8, alignItems: 'baseline' }}>
                <Txt variant="bodyStrong">{i.symbol}</Txt>
                <Txt variant="secondary" tone="muted" numberOfLines={1} style={{ flexShrink: 1 }}>
                  {i.name}
                </Txt>
              </View>
              <Txt variant="secondary">{i.reason}</Txt>
            </View>
            <Change fraction={i.lastPrice / i.entryPrice - 1} digits={1} />
          </View>
        </Row>
      ))}
      <View style={{ paddingHorizontal: space.side, paddingTop: 12 }}>
        <Button kind="link" label="Scoreboard: every idea so far" onPress={() => router.push('/scoreboard')} />
        <Button kind="link" label="How these are picked" onPress={() => router.push('/methodology')} />
      </View>
      <Disclaimer />
    </View>
  );
}
