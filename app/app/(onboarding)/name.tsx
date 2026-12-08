// Onboarding step 1: name and email. With ?mode=signin it asks only for the email.
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { Button } from '@/components/Button';
import { Step } from '@/components/Step';
import { TextField } from '@/components/TextField';
import { looksLikeEmail } from '@/lib/validate';
import { useStore } from '@/state/store';
import { space } from '@/theme';

export default function NameAndEmail() {
  const { mode } = useLocalSearchParams<{ mode?: string }>();
  const signin = mode === 'signin';
  const { update } = useStore();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const ready = looksLikeEmail(email) && (signin || name.trim().length > 0);

  const next = () => {
    if (!signin) update({ name: name.trim(), email: email.trim() });
    router.push({ pathname: '/code', params: { to: email.trim(), mode: signin ? 'signin' : 'signup' } });
  };

  return (
    <Step
      step={1}
      title={signin ? 'Sign in' : 'Your name and email'}
      intro="We will email you a 6-digit code. No password to remember."
      footer={<Button label="Send code" disabled={!ready} onPress={next} />}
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
          onSubmitEditing={() => ready && next()}
        />
      </View>
    </Step>
  );
}
