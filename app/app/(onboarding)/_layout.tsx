// Onboarding: one screen per step (SPEC 12.1). A plain back arrow, no titles in the header;
// each screen has its own serif title.
import { Stack } from 'expo-router';

import { useTheme } from '@/theme';

export default function OnboardingLayout() {
  const colors = useTheme();
  return (
    <Stack
      screenOptions={{
        title: '',
        headerStyle: { backgroundColor: colors.paper },
        headerTintColor: colors.ink,
        headerShadowVisible: false,
        headerBackButtonDisplayMode: 'minimal',
        contentStyle: { backgroundColor: colors.paper },
      }}
    >
      <Stack.Screen name="welcome" options={{ headerShown: false }} />
    </Stack>
  );
}
