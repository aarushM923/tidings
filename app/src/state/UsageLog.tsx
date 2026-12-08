// Logs app_open when a signed-in user opens the app or brings it back to the front, at most
// once per half hour (see lib/analytics.ts). Renders nothing.
import { useEffect, useRef } from 'react';
import { AppState } from 'react-native';

import { logEvent, shouldLogOpen } from '@/lib/analytics';
import { useStore } from '@/state/store';

export function UsageLog() {
  const { auth } = useStore();
  const last = useRef<number | null>(null);

  useEffect(() => {
    if (auth !== 'signedIn') return;
    const open = () => {
      const now = Date.now();
      if (!shouldLogOpen(last.current, now)) return;
      last.current = now;
      logEvent('app_open');
    };
    open();
    const sub = AppState.addEventListener('change', (state) => {
      if (state === 'active') open();
    });
    return () => sub.remove();
  }, [auth]);

  return null;
}
