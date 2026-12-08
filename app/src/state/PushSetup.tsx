// Runs once inside the app's state provider. Renders nothing.
//
// - When a notification is tapped (also when it launched the app), opens the screen it
//   points to and logs notification_open. It waits until sign-in has finished, so the
//   screen opens on top of the Watchlist rather than before the app knows who you are.
// - Each time a signed-in user with notifications on opens the app, saves this phone's
//   token again (tokens can change). This never shows the permission prompt.
import * as Notifications from 'expo-notifications';
import { type Href, router } from 'expo-router';
import { useEffect, useRef } from 'react';
import { Platform } from 'react-native';

import { logNotificationOpen, registerForPush, routeFor } from '@/lib/push';
import { useStore } from '@/state/store';

function NativePushSetup() {
  const { auth, remote, profile } = useStore();
  const response = Notifications.useLastNotificationResponse();
  const handled = useRef<string | null>(null);

  useEffect(() => {
    if (!response || auth !== 'signedIn') return;
    const id = response.notification.request.identifier;
    if (handled.current === id) return; // the same tap is reported again on re-render
    handled.current = id;
    const data = response.notification.request.content.data ?? {};
    const url = data.url;
    const message = data.message;
    router.push(routeFor(url) as Href);
    logNotificationOpen(typeof url === 'string' ? url : '', typeof message === 'string' ? message : undefined).catch(
      () => undefined,
    );
  }, [response, auth]);

  useEffect(() => {
    if (auth === 'signedIn' && remote && profile.pushOn) {
      registerForPush(false).catch(() => undefined);
    }
  }, [auth, remote, profile.pushOn]);

  return null;
}

// Browsers have no push here (the web build is only for previews), so it does nothing there.
export const PushSetup = Platform.OS === 'web' ? () => null : NativePushSetup;
