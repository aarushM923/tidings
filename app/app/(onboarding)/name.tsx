// Onboarding step 1: name and email. With ?mode=signin it asks only for the email.
// "Send code" asks Supabase to email a 6-digit code; a new account is only created from
// "Get started", so a typo on the sign-in path cannot make a second account.
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { Button } from '@/components/Button';
import { Step } from '@/components/Step';
import { TextField } from '@/components/TextField';
import { Txt } from '@/components/Txt';
import { looksLikeEmail } from '@/lib/validate';
import { useStore } from '@/state/store';
import { space } from '@/theme';

export default function NameAndEmail() {
  const { mode } = useLocalSearchParams<{ mode?: string }>();
  const signin = mode === 'signin';
  const { sendCode } = useStore();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [sending, setSending] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const ready = looksLikeEmail(email) && (signin || name.trim().length > 0) && !sending;

  const next = async () => {
    const to = email.trim().toLowerCase();
    setSending(true);
    setProblem(null);
    const message = await sendCode(to, { createUser: !signin, name: signin ? undefined : name.trim() });
    setSending(false);
    if (message) {
      setProblem(message);
      return;
    }
    router.push('/code');
  };

  return (
    <Step
      step={1}
      title={signin ? 'Sign in' : 'Your name and email'}
      intro="We will email you a 6-digit code. No password to remember."
      footer={<Button label={sending ? 'Sending code' : 'Send code'} disabled={!ready} onPress={() => void next()} />}
    >
      <View style={{ paddingHorizontal: space.side, gap: 20 }}>
        {signin ? null : (
          <TextField
            label="Name"
            value={name}
            onChangeText={setName}
            autoComplete="name"
            textContentType="name"
            autoCapitalize="words"
            returnKeyType="next"
          />
        )}
        <TextField
          label="Email"
          value={email}
          onChangeText={setEmail}
          autoComplete="email"
          textContentType="emailAddress"
          keyboardType="email-address"
          autoCapitalize="none"
          autoCorrect={false}
          returnKeyType="done"
          onSubmitEditing={() => ready && void next()}
        />
        {problem ? (
          <Txt variant="secondary" accessibilityRole="alert">
            {problem}
          </Txt>
        ) : null}
      </View>
    </Step>
  );
}
