// Onboarding step 5: explain what a push looks like before the system asks (SPEC 10.5,
// 12.1). The permission prompt itself is wired in Phase 4; for now both choices continue.
// Finishing lands on the Watchlist (step "Done").
import { router } from 'expo-router';
import { View } from 'react-native';

import { Button } from '@/components/Button';
import { Step } from '@/components/Step';
import { Txt } from '@/components/Txt';
import { TEXTS_AVAILABLE } from '@/config';
import { useStore } from '@/state/store';
import { space, useTheme } from '@/theme';

// Title: ticker, direction, size and where the price ended up.
// Body: the reason with its source, so the user can judge it without opening the app.
const SAMPLES = [
  {
    title: 'AAPL down 6.2% to $345.87',
    body: 'Likely cause: Apple cut its holiday iPhone sales forecast in an SEC filing this morning.',
  },
  {
    title: 'MSFT: CFO is stepping down',
    body: 'From an 8-K filed today. The deputy CFO becomes interim CFO on Feb 1.',
  },
];

export default function Notifications() {
  const colors = useTheme();
  const { update } = useStore();
  const finish = (pushOn: boolean) => {
    update({ pushOn });
    router.replace('/watchlist');
  };
  return (
    <Step
      step={TEXTS_AVAILABLE ? 5 : 4}
      title="Get a notification when something important happens"
      intro={"At most 4 a day, and none between 9\u00a0PM and 7\u00a0AM. Most days you get one or none."}
      footer={
        <View style={{ gap: 4 }}>
          <Button label="Turn on notifications" onPress={() => finish(true)} />
          <Button kind="link" label="Not now" style={{ alignSelf: 'center' }} onPress={() => finish(false)} />
        </View>
      }
    >
      <View style={{ paddingHorizontal: space.side, gap: 12 }}>
        <Txt variant="small" tone="muted">
          Notifications look like these
        </Txt>
        {/* Samples, marked by a rule on the left rather than a card with a shadow. Each one
            says what happened, the numbers, and where the reason came from. */}
        {SAMPLES.map((s) => (
          <View
            key={s.title}
            style={{ borderLeftWidth: 3, borderLeftColor: colors.ink, paddingLeft: 14, paddingVertical: 4, gap: 2 }}
          >
            <Txt variant="bodyStrong">{s.title}</Txt>
            <Txt variant="secondary">{s.body}</Txt>
          </View>
        ))}
      </View>
    </Step>
  );
}
