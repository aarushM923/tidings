// Onboarding step 2 (and the phone check in step 4): enter the 6-digit code.
// iOS and Android can fill the code in from the email or text automatically.
// "Send a new code" unlocks after 30 seconds (SPEC 12.1).
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { View } from 'react-native';

import { Button } from '@/components/Button';
import { Step } from '@/components/Step';
import { TextField } from '@/components/TextField';
import { Txt } from '@/components/Txt';
import { space } from '@/theme';

const RESEND_AFTER_SECONDS = 30;

export default function Code() {
  const { to = 'your email', mode = 'signup', channel = 'email' } = useLocalSearchParams<{
    to?: string;
    mode?: string;
    channel?: string;
  }>();
  const [code, setCode] = useState('');
  const [wait, setWait] = useState(RESEND_AFTER_SECONDS);

  // Count down once a second until the resend link unlocks.
  useEffect(() => {
    if (wait <= 0) return;
    const t = setTimeout(() => setWait((w) => w - 1), 1000);
    return () => clearTimeout(t);
  }, [wait]);

  const ready = /^\d{6}$/.test(code);
  const next = () => {
    if (mode === 'signin') router.replace('/watchlist');
    else if (channel === 'sms') router.push('/notifications');
    else router.push('/stocks');
  };

  return (
    <Step
      step={channel === 'sms' ? 4 : 2}
      title="Enter the code"
      intro={`We sent a 6-digit code to ${to}.`}
      footer={<Button label="Continue" disabled={!ready} onPress={next} />}
    >
      <View style={{ paddingHorizontal: space.side, gap: 16 }}>
        <TextField
          label="Code"
          value={code}
          onChangeText={(t) => setCode(t.replace(/\D/g, '').slice(0, 6))}
          keyboardType="number-pad"
          textContentType="oneTimeCode"
          autoComplete={channel === 'sms' ? 'sms-otp' : 'one-time-code'}
          maxLength={6}
          style={{ fontVariant: ['tabular-nums'], letterSpacing: 6, fontSize: 24 }}
        />
        {wait > 0 ? (
          <Txt variant="secondary" tone="muted" numeric>
            You can ask for a new code in {wait} seconds.
          </Txt>
        ) : (
          <Button kind="link" label="Send a new code" onPress={() => setWait(RESEND_AFTER_SECONDS)} />
        )}
      </View>
    </Step>
  );
}
