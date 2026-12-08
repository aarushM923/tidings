// Onboarding step 0: what the app does, shown as a few sample updates rather than a
// slogan over a picture.
import { router } from 'expo-router';
import { View } from 'react-native';

import { Button } from '@/components/Button';
import { Rule } from '@/components/Rule';
import { Screen } from '@/components/Screen';
import { Txt } from '@/components/Txt';
import { APP_NAME } from '@/config';
import { MINUS } from '@/lib/format';
import { useStore } from '@/state/store';
import { space } from '@/theme';

const SAMPLES: { symbol: string; text: string; change?: string; up?: boolean }[] = [
  { symbol: 'AAPL', text: 'Fell after cutting its iPhone forecast', change: `${MINUS}6.2%` },
  { symbol: 'MSFT', text: 'Filed an 8-K: the CFO is stepping down' },
  { symbol: 'NVDA', text: 'Beat the EPS estimate by 8%', change: '+3.1%', up: true },
];

export default function Welcome() {
  const { clear } = useStore();
  return (
    <Screen
      footer={
        <View style={{ gap: 4 }}>
          <Button
            label="Get started"
            onPress={() => {
              // A new account starts with an empty watchlist (the sample one is for the tabs).
              clear();
              router.push('/name');
            }}
          />
          <Button
            kind="link"
            label="I already have an account"
            style={{ alignSelf: 'center' }}
            onPress={() => router.push({ pathname: '/name', params: { mode: 'signin' } })}
          />
        </View>
      }
    >
      <View style={{ paddingHorizontal: space.side, paddingTop: 40, gap: 20 }}>
        <Txt variant="heading">{APP_NAME}</Txt>
        <Txt variant="title" accessibilityRole="header">
          Know what happened to the companies you own, in plain English.
        </Txt>
        <Txt tone="muted">
          Price moves, earnings and SEC filings for the stocks you follow, explained in a sentence
          with a link to the source.
        </Txt>
      </View>
      <View style={{ marginTop: 32 }}>
        <View style={{ paddingHorizontal: space.side, paddingBottom: 8 }}>
          <Txt variant="small" tone="muted">
            Examples of updates
          </Txt>
        </View>
        <Rule />
        {SAMPLES.map((s) => (
          <View key={s.symbol}>
            <View style={{ paddingHorizontal: space.side, paddingVertical: 12, flexDirection: 'row', gap: 12 }}>
              <Txt variant="bodyStrong" style={{ width: 56 }}>
                {s.symbol}
              </Txt>
              <Txt variant="secondary" style={{ flex: 1 }}>
                {s.text}
              </Txt>
              {s.change ? (
                <Txt variant="secondary" numeric tone={s.up ? 'up' : 'down'}>
                  {s.change}
                </Txt>
              ) : null}
            </View>
            <Rule />
          </View>
        ))}
      </View>
    </Screen>
  );
}
