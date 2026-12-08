// In-memory app state for Phase 1: the watchlist and the settings. Phase 2 swaps the
// insides for Supabase reads and writes; screens keep calling the same hook.
import { createContext, type ReactNode, useContext, useMemo, useState } from 'react';

import { DEFAULT_WATCHLIST } from '@/fake/market';
import type { Profile } from '@/types';

export const MAX_WATCHLIST = 50; // SPEC 7: at most 50 per user

const SAMPLE_PROFILE: Profile = {
  name: 'Sam Rivera',
  email: 'sam@example.com',
  phone: null,
  reach: 'email',
  pushOn: true,
  instantEmailOn: true,
  digestOn: true,
  weeklyOn: true,
  sensitivity: 'normal',
  quietStart: '21:00',
  quietEnd: '07:00',
};

type Store = {
  watchlist: string[];
  add: (symbol: string) => void;
  remove: (symbol: string) => void;
  clear: () => void;
  profile: Profile;
  update: (patch: Partial<Profile>) => void;
};

const Ctx = createContext<Store | null>(null);

export function StoreProvider({ children, initialWatchlist = DEFAULT_WATCHLIST }: {
  children: ReactNode;
  initialWatchlist?: string[];
}) {
  const [watchlist, setWatchlist] = useState<string[]>(initialWatchlist);
  const [profile, setProfile] = useState<Profile>(SAMPLE_PROFILE);
  const value = useMemo<Store>(
    () => ({
      watchlist,
      add: (s) => setWatchlist((w) => (w.includes(s) || w.length >= MAX_WATCHLIST ? w : [...w, s])),
      remove: (s) => setWatchlist((w) => w.filter((x) => x !== s)),
      clear: () => setWatchlist([]),
      profile,
      update: (patch) => setProfile((p) => ({ ...p, ...patch })),
    }),
    [watchlist, profile],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useStore(): Store {
  const s = useContext(Ctx);
  if (!s) throw new Error('useStore must be used inside StoreProvider');
  return s;
}
