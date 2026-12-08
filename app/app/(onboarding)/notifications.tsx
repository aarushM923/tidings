// Onboarding step 5: explain what a push looks like before the system asks (SPEC 10.5,
// 12.1). "Turn on notifications" shows the phone's permission prompt and saves this phone
// for pushes; "Not now" skips it. Finishing lands on the Watchlist (step "Done").
import { router } from 'expo-router';
import { useState } from 'react';
import { Alert, View } from 'react-native';

import { Button } from '@/components/Button';
import { Step } from '@/components/Step';
import { Txt } from '@/components/Txt';
import { TEXTS_AVAILABLE } from '@/config';
import { DENIED_MESSAGE, turnOnPush } from '@/lib/push';
import { useStore } from '@/state/store';
import { space, useTheme } from '@/theme';

// The same shape as real pushes (worker/tidings/delivery/messages.py): the title says
// what happened, the body gives the reason from the news or the filing.
const SAMPLES = [
  {
    title: 'AAPL down 6.2%',
    body: 'Apple cut its holiday iPhone sales forecast in an SEC filing this morning.',
  },
  {
    title: 'MSFT change involving the CFO',
    body: 'The CFO is stepping down. The deputy CFO becomes interim CFO on Feb 1.',
  },
];

export default function Notifications() {
  const colors = useTheme();
  const { update } = useStore();
  const [busy, setBusy] = useState(false);
  const finish = async (wantPush: boolean) => {
    if (!wantPush) {
      update({ pushOn: false });
      router.replace('/watchlist');
      return;
    }
    setBusy(true);
    const { on, denied } = await turnOnPush();
    setBusy(false);
    update({ pushOn: on });
    if (denied) Alert.alert('Notifications are off', DENIED_MESSAGE);
    router.replace('/watchlist');
  };
  return (
    <Step
      step={TEXTS_AVAILABLE ? 5 : 4}
      title="Get a notification when something important happens"
      intro={"At most 4 a day, and none between 9\u00a0PM and 7\u00a0AM. Most days you get one or none."}
      footer={
        <View style={{ gap: 4 }}>
          <Button label="Turn on notifications" disabled={busy} onPress={() => void finish(true)} />
          <Button kind="link" label="Not now" style={{ alignSelf: 'center' }} onPress={() => void finish(false)} />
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
