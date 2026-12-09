// Onboarding step 4: "How should we reach you?" Email, Text or Both (SPEC 10, 12.1).
// Choosing Text or Both shows the phone field and a separate, unchecked consent checkbox
// with the exact wording from SPEC 10.4. Then the number is confirmed with a code.
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { Linking, View } from 'react-native';

import { Button } from '@/components/Button';
import { Checkbox, RadioList } from '@/components/Controls';
import { Step } from '@/components/Step';
import { TextField } from '@/components/TextField';
import { Txt } from '@/components/Txt';
import { PRIVACY_URL, SMS_TERMS_URL, TEXTS_AVAILABLE } from '@/config';
import { SMS_CONSENT_TEXT } from '@/lib/consent';
import { toE164US } from '@/lib/validate';
import { useStore } from '@/state/store';
import { space } from '@/theme';
import type { Reach } from '@/types';

const SOON = TEXTS_AVAILABLE ? '' : ' Texts are coming soon; we will start once our number is approved.';

const OPTIONS: { value: Reach; label: string; note: string }[] = [
  { value: 'email', label: 'Email', note: 'Important updates right away, plus a short daily digest.' },
  { value: 'text', label: 'Text', note: `Up to 2 texts a day for the most important updates.${SOON}` },
  { value: 'both', label: 'Both', note: 'Email for everything, texts for the most important.' },
];

export default function ReachStep() {
  const { update, sendPhoneCode } = useStore();
  // ?choice=both opens with a choice already made, for links like "Turn on texts" in Settings.
  const { choice } = useLocalSearchParams<{ choice?: string }>();
  const initial = OPTIONS.find((o) => o.value === choice)?.value ?? null;
  const [reach, setReach] = useState<Reach | null>(initial);
  const [phone, setPhone] = useState('');
  const [consent, setConsent] = useState(false); // never pre-checked
  const wantsText = reach === 'text' || reach === 'both';
  const e164 = toE164US(phone);
  const ready = reach !== null && (!wantsText || (e164 !== null && consent));

  const [sending, setSending] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const next = async () => {
    if (!reach) return;
    if (!wantsText || !e164) {
      update({ reach });
      router.push('/notifications');
      return;
    }
    // Texts are turned on only after the code is confirmed (the verify-phone function).
    setSending(true);
    setProblem(null);
    const message = await sendPhoneCode(e164, reach === 'both' ? 'both' : 'text');
    setSending(false);
    if (message) {
      setProblem(message);
      return;
    }
    router.push({ pathname: '/code', params: { channel: 'sms', next: choice ? 'settings' : 'notifications' } });
  };

  return (
    <Step
      step={4}
      title="How should we reach you?"
      intro="You can change this in Settings."
      footer={<Button label={wantsText ? 'Send code by text' : 'Continue'} disabled={!ready || sending} onPress={() => void next()} />}
    >
      <RadioList options={OPTIONS} value={reach} onChange={setReach} accessibilityLabel="How should we reach you" />
      {wantsText ? (
        <View style={{ paddingHorizontal: space.side, paddingTop: 24, gap: 16 }}>
          <TextField
            label="Mobile number"
            placeholder="(555) 555-0123"
            value={phone}
            onChangeText={setPhone}
            keyboardType="phone-pad"
            textContentType="telephoneNumber"
            autoComplete="tel"
            hint="US numbers only for now."
          />
          <Checkbox label={SMS_CONSENT_TEXT} checked={consent} onChange={setConsent} />
          <Txt variant="small" tone="muted">
            We send a code to confirm the number before any alert. Texts never include links or ads.
          </Txt>
          <View style={{ flexDirection: 'row', gap: 20 }}>
            <Button kind="link" label="Text message terms" onPress={() => void Linking.openURL(SMS_TERMS_URL)} />
            <Button kind="link" label="Privacy policy" onPress={() => void Linking.openURL(PRIVACY_URL)} />
          </View>
          {problem ? (
            <Txt variant="secondary" tone="down" accessibilityRole="alert">
              {problem}
            </Txt>
          ) : null}
        </View>
      ) : null}
    </Step>
  );
}
