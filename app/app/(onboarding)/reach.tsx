// Onboarding step 4: "How should we reach you?" Email, Text or Both (SPEC 10, 12.1).
// Choosing Text or Both shows the phone field and a separate, unchecked consent checkbox
// with the exact wording from SPEC 10.4. Then the number is confirmed with a code.
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { Button } from '@/components/Button';
import { Checkbox, RadioList } from '@/components/Controls';
import { Step } from '@/components/Step';
import { TextField } from '@/components/TextField';
import { Txt } from '@/components/Txt';
import { TEXTS_AVAILABLE } from '@/config';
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
  const { update } = useStore();
  // ?choice=both opens with a choice already made, for links like "Turn on texts" in Settings.
  const { choice } = useLocalSearchParams<{ choice?: string }>();
  const initial = OPTIONS.find((o) => o.value === choice)?.value ?? null;
  const [reach, setReach] = useState<Reach | null>(initial);
  const [phone, setPhone] = useState('');
  const [consent, setConsent] = useState(false); // never pre-checked
  const wantsText = reach === 'text' || reach === 'both';
  const e164 = toE164US(phone);
  const ready = reach !== null && (!wantsText || (e164 !== null && consent));

  const next = () => {
    if (!reach) return;
    update({ reach, phone: wantsText ? e164 : null });
    if (wantsText && e164) router.push({ pathname: '/code', params: { to: phone, channel: 'sms' } });
    else router.push('/notifications');
  };

  return (
    <Step
      step={4}
      title="How should we reach you?"
      intro="You can change this in Settings."
      footer={<Button label={wantsText ? 'Send code by text' : 'Continue'} disabled={!ready} onPress={next} />}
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
        </View>
      ) : null}
    </Step>
  );
}
