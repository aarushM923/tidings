// Settings (SPEC 12.2). Every choice shows what it actually does, with real numbers.
import Constants from 'expo-constants';
import { router } from 'expo-router';
import { Alert, Linking, View } from 'react-native';

import { Button } from '@/components/Button';
import { RadioList, SwitchRow } from '@/components/Controls';
import { Rule } from '@/components/Rule';
import { Screen } from '@/components/Screen';
import { KeyValue, SectionHeading } from '@/components/Section';
import { Txt } from '@/components/Txt';
import { PRIVACY_URL, SMS_TERMS_URL, TERMS_URL, TEXTS_AVAILABLE } from '@/config';
import { FAKE_NOW } from '@/fake/market';
import { formatDateline } from '@/lib/format';
import { DENIED_MESSAGE, turnOnPush } from '@/lib/push';
import { useStore } from '@/state/store';
import { space } from '@/theme';
import type { Reach, Sensitivity } from '@/types';

const REACH: { value: Reach; label: string; note?: string; disabled?: boolean }[] = [
  { value: 'email', label: 'Email' },
  { value: 'text', label: 'Text', note: TEXTS_AVAILABLE ? undefined : 'Coming soon', disabled: !TEXTS_AVAILABLE },
  { value: 'both', label: 'Both', note: TEXTS_AVAILABLE ? undefined : 'Texts coming soon', disabled: !TEXTS_AVAILABLE },
];

// Thresholds from SPEC 9.2: one alert at the threshold, then one at each next multiple.
const SENSITIVITY: { value: Sensitivity; label: string; note: string }[] = [
  { value: 'fewer', label: 'Fewer', note: 'Stocks that move 5% or more in a day. Funds 2.5%.' },
  { value: 'normal', label: 'Normal', note: 'Stocks that move 3% or more in a day. Funds 1.5%.' },
  { value: 'more', label: 'More', note: 'Stocks that move 2% or more in a day. Funds 1%.' },
];

// "21:00" -> "9:00 PM"
function clock(hhmm: string): string {
  const [h = 0, m = 0] = hhmm.split(':').map(Number);
  const period = h >= 12 ? 'PM' : 'AM';
  return `${h % 12 === 0 ? 12 : h % 12}:${String(m).padStart(2, '0')} ${period}`;
}

export default function Settings() {
  const { profile, update, signOut, deleteAccount } = useStore();

  const reallyDelete = async () => {
    try {
      await deleteAccount();
      router.replace('/welcome');
    } catch {
      Alert.alert('Could not delete your account', 'Check your connection and try again.');
    }
  };

  const confirmDelete = () =>
    Alert.alert(
      'Delete your account?',
      'This deletes your watchlist, settings and history right away. It cannot be undone.',
      [
        { text: 'Cancel', style: 'cancel' },
        { text: 'Delete account', style: 'destructive', onPress: () => void reallyDelete() },
      ],
    );

  return (
    <Screen title="Settings" dateline={formatDateline(FAKE_NOW)}>
      <SectionHeading>Account</SectionHeading>
      <Rule />
      <KeyValue label="Name" value={profile.name} numeric={false} />
      <KeyValue label="Email" value={profile.email} numeric={false} />
      <KeyValue label="Phone" value={profile.phone ?? 'Not added'} />

      <SectionHeading note="Important updates go here right away. Everything else waits for the digest.">
        How we reach you
      </SectionHeading>
      <RadioList
        options={REACH}
        value={profile.reach}
        onChange={(reach) => update({ reach })}
        accessibilityLabel="How we reach you"
      />
      <SwitchRow
        label="Notifications on this phone"
        note="At most 4 a day."
        value={profile.pushOn}
        onChange={(pushOn) => {
          if (!pushOn) {
            update({ pushOn });
            return;
          }
          // Turning on asks the phone for permission (the note above says what to expect).
          void turnOnPush().then(({ on, denied }) => {
            update({ pushOn: on });
            if (denied) Alert.alert('Notifications are off', DENIED_MESSAGE);
          });
        }}
      />
      <SwitchRow
        label="Instant emails"
        note="An email for each important update, at most 4 a day."
        value={profile.instantEmailOn}
        onChange={(instantEmailOn) => update({ instantEmailOn })}
      />

      <SectionHeading note="How big a one-day price move has to be before we tell you.">Alert sensitivity</SectionHeading>
      <RadioList
        options={SENSITIVITY}
        value={profile.sensitivity}
        onChange={(sensitivity) => update({ sensitivity })}
        accessibilityLabel="Alert sensitivity"
      />

      <SectionHeading note="Notifications and texts wait until the morning. Email is not held.">Quiet hours</SectionHeading>
      <Rule />
      <KeyValue label="From" value={clock(profile.quietStart)} />
      <KeyValue label="Until" value={clock(profile.quietEnd)} />

      <SectionHeading>Summaries</SectionHeading>
      <Rule />
      <SwitchRow
        label="Daily digest"
        note="Weekdays at 7:00 AM, only when there is news."
        value={profile.digestOn}
        onChange={(digestOn) => update({ digestOn })}
      />
      <SwitchRow
        label="Weekly summary"
        note="Saturdays at 9:00 AM."
        value={profile.weeklyOn}
        onChange={(weeklyOn) => update({ weeklyOn })}
      />
      <SwitchRow
        label="Morning briefing notification"
        note="Trading days at 9:00 AM. The briefing is always in the Briefing tab."
        value={profile.briefingOn}
        onChange={(briefingOn) => update({ briefingOn })}
      />

      <SectionHeading>About</SectionHeading>
      <View style={{ paddingHorizontal: space.side }}>
        <Button kind="link" label="Privacy policy" onPress={() => void Linking.openURL(PRIVACY_URL)} />
        <Button kind="link" label="Terms" onPress={() => void Linking.openURL(TERMS_URL)} />
        <Button kind="link" label="Text message terms" onPress={() => void Linking.openURL(SMS_TERMS_URL)} />
      </View>

      <View style={{ paddingHorizontal: space.side, paddingTop: 28, gap: 12 }}>
        <Button
          kind="secondary"
          label="Sign out"
          onPress={() => void signOut().then(() => router.replace('/welcome'))}
        />
        <Button kind="secondary" label="Delete account" onPress={confirmDelete} />
        <Txt variant="small" tone="muted" numeric align="center">
          Version {Constants.expoConfig?.version ?? '1.0.0'}
        </Txt>
      </View>
    </Screen>
  );
}
