// Onboarding step 2 (and the phone check in step 4): enter the 6-digit code.
// iOS and Android can fill the code in from the email or text automatically.
// "Send a new code" unlocks after 30 seconds (SPEC 12.1).
// The email code is checked by Supabase; a right code signs the user in. The text-message
// code (channel=sms) is checked by the verify-phone function, which then turns texts on.
import { Redirect, router, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { View } from 'react-native';

import { Button } from '@/components/Button';
import { Step } from '@/components/Step';
import { TextField } from '@/components/TextField';
import { Txt } from '@/components/Txt';
import { useStore } from '@/state/store';
import { space } from '@/theme';

const RESEND_AFTER_SECONDS = 30;

export default function Code() {
  // The email (or, for texts, the phone number) comes from app state, never the address.
  const { channel = 'email', next: after = 'notifications' } = useLocalSearchParams<{
    channel?: string;
    next?: string;
  }>();
  const { verifyCode, sendCode, pending, pendingPhone, sendPhoneCode, confirmPhone } = useStore();
  const [code, setCode] = useState('');
  const [wait, setWait] = useState(RESEND_AFTER_SECONDS);
  const [checking, setChecking] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);

  // Count down once a second until the resend link unlocks.
  useEffect(() => {
    if (wait <= 0) return;
    const t = setTimeout(() => setWait((w) => w - 1), 1000);
    return () => clearTimeout(t);
  }, [wait]);

  const ready = /^\d{6}$/.test(code) && !checking;

  const to = channel === 'sms' ? (pendingPhone?.phone ?? '') : (pending?.email ?? '');

  const next = async () => {
    if (channel === 'sms') {
      setChecking(true);
      setProblem(null);
      const message = await confirmPhone(code);
      setChecking(false);
      if (message) {
        setProblem(message);
        return;
      }
      if (after === 'settings') router.replace('/settings');
      else router.push('/notifications');
      return;
    }
    setChecking(true);
    setProblem(null);
    const message = await verifyCode(to, code);
    setChecking(false);
    if (message) {
      setProblem(message);
      return;
    }
    // Signed in. Returning users go straight to their watchlist.
    if (pending?.createUser) router.replace('/stocks');
    else router.replace('/watchlist');
  };

  const resend = async () => {
    setWait(RESEND_AFTER_SECONDS);
    setProblem(null);
    if (channel === 'sms') {
      if (!pendingPhone) return;
      const message = await sendPhoneCode(pendingPhone.phone, pendingPhone.reach);
      if (message) setProblem(message);
      else setNote('A new code is on its way. The old one no longer works.');
      return;
    }
    if (!pending) return;
    const message = await sendCode(pending.email, { createUser: pending.createUser, name: pending.name });
    if (message) setProblem(message);
    else setNote('A new code is on its way. The old one no longer works.');
  };

  // Opened without a code having been sent (a reload of the web preview): start again.
  if (channel !== 'sms' && !pending) return <Redirect href="/name" />;
  if (channel === 'sms' && !pendingPhone) return <Redirect href="/reach" />;

  return (
    <Step
      step={channel === 'sms' ? 4 : 2}
      title="Enter the code"
      intro={`We sent a 6-digit code to ${to || 'your email'}.`}
      footer={<Button label={checking ? 'Checking' : 'Continue'} disabled={!ready} onPress={() => void next()} />}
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
          onSubmitEditing={() => ready && void next()}
          style={{ fontVariant: ['tabular-nums'], letterSpacing: 6, fontSize: 24 }}
        />
        {problem ? (
          <Txt variant="secondary" accessibilityRole="alert">
            {problem}
          </Txt>
        ) : null}
        {note && !problem ? (
          <Txt variant="secondary" tone="muted">
            {note}
          </Txt>
        ) : null}
        {wait > 0 ? (
          <Txt variant="secondary" tone="muted" numeric>
            You can ask for a new code in {wait} seconds.
          </Txt>
        ) : (
          <Button kind="link" label="Send a new code" onPress={() => void resend()} />
        )}
      </View>
    </Step>
  );
}
