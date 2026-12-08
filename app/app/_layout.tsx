// Root layout for Expo Router. Loads the two bundled fonts, provides app state, and sets
// up the stack that every screen lives in. Native headers use the paper background with
// no shadow, so they read as part of the page.
import { IBMPlexSans_400Regular, IBMPlexSans_500Medium, IBMPlexSans_600SemiBold } from '@expo-google-fonts/ibm-plex-sans';
import { SourceSerif4_600SemiBold } from '@expo-google-fonts/source-serif-4';
import { useFonts } from 'expo-font';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { useColorScheme } from 'react-native';

import { PushSetup } from '@/state/PushSetup';
import { UsageLog } from '@/state/UsageLog';
import { StoreProvider } from '@/state/store';
import { fonts, useTheme } from '@/theme';

export default function RootLayout() {
  const colors = useTheme();
  const scheme = useColorScheme();
  const [loaded] = useFonts({
    SourceSerif4_600SemiBold,
    IBMPlexSans_400Regular,
    IBMPlexSans_500Medium,
    IBMPlexSans_600SemiBold,
  });
  // The native splash screen stays up until the fonts are ready, so text never flashes
  // in the system font first.
  if (!loaded) return null;

  return (
    <StoreProvider>
      <PushSetup />
      <UsageLog />
      <Stack
        screenOptions={{
          headerStyle: { backgroundColor: colors.paper },
          headerTintColor: colors.ink,
          headerTitleStyle: { fontFamily: fonts.sansBold, fontSize: 17 },
          headerShadowVisible: false,
          headerBackButtonDisplayMode: 'minimal',
          contentStyle: { backgroundColor: colors.paper },
        }}
      >
        <Stack.Screen name="index" options={{ headerShown: false }} />
        <Stack.Screen name="(onboarding)" options={{ headerShown: false }} />
        <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
        <Stack.Screen name="company/[symbol]" options={{ title: '' }} />
        <Stack.Screen name="event/[id]" options={{ title: 'Update' }} />
        <Stack.Screen name="ask/[symbol]" options={{ title: 'Ask' }} />
        <Stack.Screen name="checkup" options={{ title: 'Check-up' }} />
        <Stack.Screen name="checkup-method" options={{ title: 'How the check-up works' }} />
        <Stack.Screen name="idea/[symbol]" options={{ title: 'Idea' }} />
        <Stack.Screen name="scoreboard" options={{ title: 'Scoreboard' }} />
        <Stack.Screen name="methodology" options={{ title: 'How these are picked' }} />
        <Stack.Screen name="ideas-preview" options={{ title: 'Ideas preview' }} />
        <Stack.Screen name="add" options={{ title: 'Add stocks', presentation: 'modal' }} />
      </Stack>
      <StatusBar style={scheme === 'dark' ? 'light' : 'dark'} />
    </StoreProvider>
  );
}
