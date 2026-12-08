// Whether this user sees the check-up and the share fields, and the shares they entered.
// Reloaded each time a screen comes into view, so a change on one screen shows on the next.
import { useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';

import { checkupVisible, loadShares } from './checkup';

export function useCheckupAccess(): { visible: boolean; shares: Record<string, number> } {
  const [visible, setVisible] = useState(false);
  const [shares, setShares] = useState<Record<string, number>>({});

  useFocusEffect(
    useCallback(() => {
      let active = true;
      checkupVisible()
        .then(async (ok) => {
          if (!active) return;
          setVisible(ok);
          if (ok) {
            const owned = await loadShares();
            if (active) setShares(owned);
          }
        })
        .catch(() => {
          if (active) setVisible(false);
        });
      return () => {
        active = false;
      };
    }, []),
  );

  return { visible, shares };
}
