// The main tabs (SPEC 12.2, plus Briefing, the owner's request of 2026-12-09). Icons are Phosphor, regular weight, and appear only here.
import { Redirect, Tabs } from 'expo-router';
import { Gear, Lightbulb, ListBullets, Newspaper, SunHorizon } from 'phosphor-react-native';

import { useStore } from '@/state/store';
import { fonts, useTheme } from '@/theme';

export default function TabsLayout() {
  const colors = useTheme();
  const { auth } = useStore();
  // Signed out (or the account was deleted): back to the start.
  if (auth === 'signedOut') return <Redirect href="/welcome" />;
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: colors.ink,
        tabBarInactiveTintColor: colors.muted,
        tabBarStyle: { backgroundColor: colors.paper, borderTopColor: colors.rule, borderTopWidth: 1 },
        tabBarLabelStyle: { fontFamily: fonts.sansMedium, fontSize: 12 },
        sceneStyle: { backgroundColor: colors.paper },
      }}
    >
      <Tabs.Screen
        name="watchlist"
        options={{ title: 'Watchlist', tabBarIcon: ({ focused, size }) => <ListBullets color={focused ? colors.ink : colors.muted} size={size} /> }}
      />
      <Tabs.Screen
        name="briefing"
        options={{ title: 'Briefing', tabBarIcon: ({ focused, size }) => <SunHorizon color={focused ? colors.ink : colors.muted} size={size} /> }}
      />
      <Tabs.Screen
        name="updates"
        options={{ title: 'Updates', tabBarIcon: ({ focused, size }) => <Newspaper color={focused ? colors.ink : colors.muted} size={size} /> }}
      />
      <Tabs.Screen
        name="ideas"
        options={{ title: 'Ideas', tabBarIcon: ({ focused, size }) => <Lightbulb color={focused ? colors.ink : colors.muted} size={size} /> }}
      />
      <Tabs.Screen
        name="settings"
        options={{ title: 'Settings', tabBarIcon: ({ focused, size }) => <Gear color={focused ? colors.ink : colors.muted} size={size} /> }}
      />
    </Tabs>
  );
}
