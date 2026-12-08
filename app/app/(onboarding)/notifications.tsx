// Onboarding step 5: explain what a push looks like before the system asks (SPEC 10.5,
// 12.1). The permission prompt itself is wired in Phase 4; for now both choices continue.
// Finishing lands on the Watchlist (step "Done").
import { router } from 'expo-router';
import { View } from 'react-native';

import { Button } from '@/components/Button';
import { Step } from '@/components/Step';
import { Txt } from '@/components/Txt';
import { useStore } from '@/state/store';
import { space, useTheme } from '@/theme';

export default function Notifications() {
  const colors = useTheme();
  const { update } = useStore();
  const finish = (pushOn: boolean) => {
    update({ pushOn });
    router.replace('/watchlist');
  };
  return (
    <Step
      step={5}
      title="Get a notification when something important happens"
      intro="At most 4 a day, and none between 9 PM and 7 AM. Most days you get one or none."
      footer={
        <View style={{ gap: 4 }}>
          <Button label="Turn on notifications" onPress={() => finish(true)} />
          <Button kind="link" label="Not now" style={{ alignSelf: 'center' }} onPress={() => finish(false)} />
        </View>
      }
    >
      <View style={{ paddingHorizontal: space.side, gap: 8 }}>
        <Txt variant="small" tone="muted">
          A notification looks like this
        </Txt>
        {/* A sample, marked by a rule on its left rather than a card with a shadow. */}
        <View style={{ borderLeftWidth: 3, borderLeftColor: colors.ink, paddingLeft: 14, paddingVertical: 4, gap: 2 }}>
          <Txt variant="bodyStrong">AAPL down 6.2%</Txt>
          <Txt variant="secondary">Likely cause: iPhone forecast cut.</Txt>
        </View>
      </View>
    </Step>
  );
}
