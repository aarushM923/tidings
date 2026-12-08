// Push notifications on this phone (SPEC 10.5).
//
// - The permission prompt is shown only after the screen that explains what notifications
//   look like (onboarding step "notifications", or turning them on in Settings), never on
//   first launch.
// - The phone's Expo push token is saved with register_push_token (a database function), so
//   a phone that changes account moves its token to the new one.
// - Tapping a notification opens the screen in its data.url, like tidings://event/<id>, and
//   is logged as notification_open.
import Constants from 'expo-constants';
import * as Device from 'expo-device';
import * as Notifications from 'expo-notifications';
import { AndroidImportance } from 'expo-notifications';
import { Platform } from 'react-native';

import { backendConfigured, supabase } from '@/lib/supabase';

export { routeFor } from '@/lib/pushRoute';

export type PushResult = 'on' | 'denied' | 'unavailable';

// Show notifications that arrive while the app is open, quietly (no sound or badge).
if (Platform.OS !== 'web') Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowBanner: true,
    shouldShowList: true,
    shouldPlaySound: false,
    shouldSetBadge: false,
  }),
});

// Expo needs the project id from app.json (extra.eas.projectId, written by `eas init`).
export function projectId(): string | null {
  const extra = Constants.expoConfig?.extra as { eas?: { projectId?: string } } | undefined;
  return extra?.eas?.projectId ?? Constants.easConfig?.projectId ?? null;
}

// Asks for permission (if not already given), then saves this phone's token. `ask: false`
// only refreshes the token when permission was given earlier; it never shows the prompt.
export async function registerForPush(ask: boolean): Promise<PushResult> {
  if (!Device.isDevice || Platform.OS === 'web') return 'unavailable'; // simulators have no push
  const id = projectId();
  if (!id || !backendConfigured) return 'unavailable';

  if (Platform.OS === 'android') {
    // Android 8 and later need a channel before the first notification.
    await Notifications.setNotificationChannelAsync('default', {
      name: 'Updates',
      importance: AndroidImportance.DEFAULT,
    });
  }

  let { status } = await Notifications.getPermissionsAsync();
  if (status !== 'granted' && ask) {
    ({ status } = await Notifications.requestPermissionsAsync());
  }
  if (status !== 'granted') return 'denied';

  const token = (await Notifications.getExpoPushTokenAsync({ projectId: id })).data;
  const { error } = await supabase().rpc('register_push_token', {
    p_token: token,
    p_platform: Platform.OS === 'ios' ? 'ios' : 'android',
  });
  if (error) throw new Error('Could not save this phone for notifications');
  return 'on';
}

// Logs that a notification was opened (SPEC 7, app_events). Failures are ignored: a missing
// log line must never stop the screen from opening.
// `message` is the deliveries row's message_id, which the worker puts in every push, so the
// metrics job can work out which sent pushes were opened.
export async function logNotificationOpen(url: string, message?: string): Promise<void> {
  if (!backendConfigured) return;
  const props: Record<string, string> = { url };
  if (message) props.message = message;
  await supabase().from('app_events').insert({ name: 'notification_open', props });
}

// Turning notifications on from a screen that has just explained them. Returns the value the
// "notifications on" setting should take: false when the phone said no, so the setting
// matches what will really happen. Sample mode has no account, so it just says yes.
export async function turnOnPush(): Promise<{ on: boolean; denied: boolean }> {
  if (!backendConfigured) return { on: true, denied: false };
  try {
    const result = await registerForPush(true);
    return { on: result !== 'denied', denied: result === 'denied' };
  } catch {
    // Saving the token failed (offline, for example). Keep the choice; the token is saved
    // again the next time the app opens.
    return { on: true, denied: false };
  }
}

export const DENIED_MESSAGE =
  "Notifications are off for Tidings in your phone's settings. Turn them on there, then come back.";
