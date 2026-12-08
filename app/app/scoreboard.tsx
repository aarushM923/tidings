// Scoreboard (SPEC 11.5, 12.2): the ideas portfolio against SPY since the first
// publication, both starting at 100, then every pick ever published, winners and losers.
import { View } from 'react-native';

import { Change } from '@/components/Change';
import { Disclaimer } from '@/components/Disclaimer';
import { LineChart } from '@/components/LineChart';
import { Rule } from '@/components/Rule';
import { Screen } from '@/components/Screen';
import { Para, SectionHeading } from '@/components/Section';
import { Txt } from '@/components/Txt';
import { formatDate } from '@/lib/format';
import { useIdeasNow, useScoreboard } from '@/lib/ideasHooks';
import { space } from '@/theme';

export default function Scoreboard() {
  const now = useIdeasNow();
  const { data, loading, failed } = useScoreboard();
  if (!data.firstPublication) {
    return (
      <Screen hasHeader>
        <Para tone="muted">
          {loading
            ? 'Loading.'
            : failed
              ? 'The scoreboard could not load. Check your connection and try again.'
              : 'No ideas have been published yet, so there is nothing to score.'}
        </Para>
        <Disclaimer />
      </Screen>
    );
  }
  const scoreboardPicks = data.picks;
  const p = data.portfolio;
  const s = data.spy;
  const pLast = p[p.length - 1] ?? 100;
  const sLast = s[s.length - 1] ?? 100;
  const months = [...new Set(scoreboardPicks.map((x) => x.month))];

  return (
    <Screen hasHeader>
      <View style={{ paddingHorizontal: space.side, gap: 6 }}>
        <Txt variant="title" accessibilityRole="header">
          Every idea so far
        </Txt>
        <Txt variant="secondary" tone="muted">
          Equal amounts in each month&apos;s 10 ideas against the S&amp;P 500 fund (SPY), both starting at
          100 on {formatDate(data.firstPublication, now)}. Real prices, no backtest.
        </Txt>
      </View>
      <View style={{ paddingHorizontal: space.side, paddingTop: 16 }}>
        <LineChart
          series={[
            { values: p, label: 'Ideas', tone: 'ink' },
            { values: s, label: 'SPY', tone: 'muted' },
          ]}
          formatValue={(n) => n.toFixed(1)}
          accessibilityLabel={`Ideas index ${pLast.toFixed(1)} against SPY ${sLast.toFixed(1)}, both starting at 100`}
        />
      </View>

      {months.map((m) => (
        <View key={m}>
          <SectionHeading note={m === months[0] ? 'Current ideas, return so far.' : 'Final return, held one month.'}>
            {m}
          </SectionHeading>
          <View style={{ paddingHorizontal: space.side, paddingBottom: 6, flexDirection: 'row' }}>
            <Txt variant="small" tone="muted" style={{ flex: 1 }}>
              Idea
            </Txt>
            <Txt variant="small" tone="muted" align="right" style={{ width: 76 }}>
              Return
            </Txt>
            <Txt variant="small" tone="muted" align="right" style={{ width: 76 }}>
              SPY
            </Txt>
          </View>
          <Rule />
          {scoreboardPicks
            .filter((x) => x.month === m)
            .map((x) => (
              <View key={`${m}${x.symbol}`}>
                <View style={{ paddingHorizontal: space.side, paddingVertical: 10, flexDirection: 'row', alignItems: 'center' }}>
                  <View style={{ flex: 1, minWidth: 0 }}>
                    <Txt variant="secondaryStrong">{x.symbol}</Txt>
                    <Txt variant="small" tone="muted" numberOfLines={1}>
                      {x.name}
                    </Txt>
                  </View>
                  <View style={{ width: 76, alignItems: 'flex-end' }}>
                    <Change fraction={x.returnPct} digits={1} />
                  </View>
                  <View style={{ width: 76, alignItems: 'flex-end' }}>
                    <Change fraction={x.spyPct} digits={1} />
                  </View>
                </View>
                <Rule />
              </View>
            ))}
        </View>
      ))}
      <Para variant="small" tone="muted">
        The backtest from 2012 is reported separately and labeled &quot;Backtest, not real money&quot;.
      </Para>
      <Disclaimer />
    </Screen>
  );
}
