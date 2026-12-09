// App state: who is signed in, their profile and their watchlist.
//
// Two modes, chosen by whether app/.env has the Supabase URL and key:
// - Account mode: sign-in, profile and watchlist live in Supabase. Changes show on screen
//   at once and are saved in the background; if a save fails, the change is undone and an
//   alert says so.
// - Sample mode: everything stays in memory, starting signed in as a sample user. Tests
//   and the design screenshots run this way.
// Screens call useStore() the same way in both modes.
import { forgetCheckupVisible } from '@/lib/checkup';
import type { Session } from '@supabase/supabase-js';
import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import { Alert } from 'react-native';

import { DEFAULT_WATCHLIST, searchSecurities, securityFor } from '@/fake/market';
import { SMS_CONSENT_TEXT, SMS_CONSENT_VERSION } from '@/lib/consent';
import * as q from '@/lib/queries';
import type { Listing } from '@/lib/queries';
import { backendConfigured, supabase } from '@/lib/supabase';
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
  briefingOn: true,
  sensitivity: 'normal',
  quietStart: '21:00',
  quietEnd: '07:00',
};

const EMPTY_PROFILE: Profile = { ...SAMPLE_PROFILE, name: '', email: '' };

export type AuthState = 'loading' | 'signedOut' | 'signedIn';

// The email a code was just sent to. Kept here rather than in the screen's address, so an
// email address never shows up in a web address bar or browser history.
export type PendingSignIn = { email: string; createUser: boolean; name?: string };

// A phone number a code was just texted to, waiting for the code (kept out of the address
// for the same reason as the email).
export type PendingPhone = { phone: string; reach: 'text' | 'both' };

type Store = {
  auth: AuthState;
  // True in account mode (data from Supabase), false in sample mode (src/fake/ data).
  remote: boolean;
  watchlist: string[];
  // Goes up by one each time the server finishes filling a newly added stock; the market
  // data hooks load again when it changes (src/state/market.ts).
  dataVersion: number;
  // The company name for a symbol, if the app has seen it (watchlist, search, sample data).
  nameFor: (symbol: string) => string | undefined;
  add: (listing: Listing | string) => void;
  // Asks the server to fill stocks that have no prices yet (account mode only).
  fillMissing: (symbols: string[]) => void;
  remove: (symbol: string) => void;
  clear: () => void;
  profile: Profile;
  update: (patch: Partial<Profile>) => void;
  search: (query: string) => Promise<Listing[]>;
  listings: (symbols: string[]) => Promise<Listing[]>;
  // Sign-in steps return a sentence to show, or null when they worked.
  pending: PendingSignIn | null;
  sendCode: (email: string, opts: { createUser: boolean; name?: string }) => Promise<string | null>;
  verifyCode: (email: string, code: string) => Promise<string | null>;
  signOut: () => Promise<void>;
  deleteAccount: () => Promise<void>;
  // Texts: send a code to a number, then confirm it. Both return a sentence to show, or null.
  pendingPhone: PendingPhone | null;
  sendPhoneCode: (phone: string, reach: 'text' | 'both') => Promise<string | null>;
  confirmPhone: (code: string) => Promise<string | null>;
};

const Ctx = createContext<Store | null>(null);

function sampleListing(symbol: string): Listing | undefined {
  const s = securityFor(symbol);
  return s ? { symbol: s.symbol, name: s.name, kind: s.kind } : undefined;
}

function saveFailed() {
  Alert.alert('Could not save', 'Your change was not saved. Check your connection and try again.');
}

export function StoreProvider({
  children,
  initialWatchlist = DEFAULT_WATCHLIST,
  remote = backendConfigured,
}: {
  children: ReactNode;
  initialWatchlist?: string[];
  remote?: boolean;
}) {
  const [auth, setAuth] = useState<AuthState>(remote ? 'loading' : 'signedIn');
  const [session, setSession] = useState<Session | null>(null);
  const [watchlist, setWatchlist] = useState<string[]>(remote ? [] : initialWatchlist);
  const [dataVersion, setDataVersion] = useState(0);
  const [profile, setProfile] = useState<Profile>(remote ? EMPTY_PROFILE : SAMPLE_PROFILE);
  const [pending, setPending] = useState<PendingSignIn | null>(null);
  const [pendingPhone, setPendingPhone] = useState<PendingPhone | null>(null);
  // Names of every stock the app has seen, so rows can show "Apple Inc." for AAPL.
  const known = useRef(new Map<string, Listing>());
  // Stocks already sent to the server to fill this session (see fillMissing).
  const fillAsked = useRef(new Set<string>());

  const remember = useCallback((items: Listing[]) => {
    for (const item of items) known.current.set(item.symbol, item);
  }, []);

  // Load the signed-in user's profile and watchlist.
  const loadAccount = useCallback(async () => {
    try {
      const [p, items] = await Promise.all([q.loadProfile(), q.loadWatchlist()]);
      remember(items);
      setProfile(p);
      setWatchlist(items.map((i) => i.symbol));
      setAuth('signedIn');
    } catch (error) {
      // PGRST116 means "no row": the session belongs to an account that no longer exists
      // (deleted on another phone). Forget the session and start over.
      if ((error as { code?: string }).code === 'PGRST116') {
        await supabase().auth.signOut({ scope: 'local' });
        setAuth('signedOut');
        return;
      }
      // Otherwise the data would not load (offline, most likely). Show the app anyway;
      // the next launch tries again.
      setAuth('signedIn');
    }
  }, [remember]);

  // Account mode: pick up a saved session at launch, and follow sign-in and sign-out.
  useEffect(() => {
    if (!remote) return;
    const client = supabase();
    let active = true;
    client.auth.getSession().then(({ data }) => {
      if (!active) return;
      setSession(data.session);
      if (data.session) void loadAccount();
      else setAuth('signedOut');
    });
    const { data: sub } = client.auth.onAuthStateChange((event, next) => {
      setSession(next);
      if (event === 'SIGNED_OUT') {
        setAuth('signedOut');
        setWatchlist([]);
        setProfile(EMPTY_PROFILE);
      }
    });
    return () => {
      active = false;
      sub.subscription.unsubscribe();
    };
  }, [remote, loadAccount]);

  const userId = session?.user.id ?? null;

  // Stable between renders, so the search box does not search again when a stock is added.
  const search = useCallback(
    async (query: string): Promise<Listing[]> => {
      if (!remote) {
        return searchSecurities(query).map((s) => ({ symbol: s.symbol, name: s.name, kind: s.kind }));
      }
      const found = await q.searchListings(query);
      remember(found);
      return found;
    },
    [remote, remember],
  );

  const listings = useCallback(
    async (symbols: string[]): Promise<Listing[]> => {
      if (!remote) return symbols.flatMap((s) => sampleListing(s) ?? []);
      const found = await q.listingsFor(symbols);
      remember(found);
      return found;
    },
    [remote, remember],
  );

  const value = useMemo<Store>(() => {
    // Waits for the server to fill new stocks (a few seconds each), then lets every screen
    // load again so the new prices and ratings show without leaving the tab. Each stock is
    // asked about once per session; the server ignores stocks it already filled.
    const fillMissing = (symbols: string[]) => {
      if (!remote || !userId) return;
      const todo = symbols.filter((s) => !fillAsked.current.has(s));
      todo.forEach((s) => fillAsked.current.add(s));
      if (!todo.length) return;
      void Promise.all(todo.map((s) => q.requestCatchup(s))).then((filled) => {
        if (filled.some(Boolean)) setDataVersion((v) => v + 1);
      });
    };

    const add = (item: Listing | string) => {
      const listing = typeof item === 'string' ? (known.current.get(item) ?? sampleListing(item)) : item;
      const symbol = typeof item === 'string' ? item : item.symbol;
      if (listing) remember([listing]);
      if (watchlist.includes(symbol) || watchlist.length >= MAX_WATCHLIST) return;
      setWatchlist((w) => [...w, symbol]);
      if (remote && userId) {
        q.addToWatchlist(userId, symbol)
          .then(() => fillMissing([symbol]))
          .catch(() => {
            setWatchlist((w) => w.filter((s) => s !== symbol));
            saveFailed();
          });
      }
    };

    const remove = (symbol: string) => {
      const before = watchlist;
      setWatchlist((w) => w.filter((s) => s !== symbol));
      if (remote) {
        q.removeFromWatchlist(symbol).catch(() => {
          setWatchlist(before);
          saveFailed();
        });
      }
    };

    const update = (patch: Partial<Profile>) => {
      const before = profile;
      setProfile((p) => ({ ...p, ...patch }));
      if (remote && userId) {
        q.saveProfile(userId, patch).catch(() => {
          setProfile(before);
          saveFailed();
        });
      }
    };

    const sendPhoneCode = async (phone: string, reach: 'text' | 'both') => {
      if (remote) {
        try {
          await q.sendPhoneCode(phone);
        } catch (e) {
          return (e as Error).message;
        }
      }
      setPendingPhone({ phone, reach });
      return null;
    };

    const confirmPhone = async (code: string) => {
      if (!pendingPhone) return 'Enter your number again.';
      const { phone, reach } = pendingPhone;
      if (remote) {
        try {
          await q.checkPhoneCode(phone, code, reach, { version: SMS_CONSENT_VERSION, text: SMS_CONSENT_TEXT });
        } catch (e) {
          return (e as Error).message;
        }
      }
      // The server already saved these; this updates the screen to match.
      setProfile((p) => ({ ...p, phone, reach }));
      setPendingPhone(null);
      return null;
    };

    return {
      auth,
      remote,
      watchlist,
      dataVersion,
      fillMissing,
      nameFor: (symbol) => known.current.get(symbol)?.name ?? securityFor(symbol)?.name,
      add,
      remove,
      // Only clears the screen's copy (used when starting a new account in sample mode).
      clear: () => setWatchlist([]),
      profile,
      update,

      search,
      listings,

      pending,
      pendingPhone,
      sendPhoneCode,
      confirmPhone,
      sendCode: async (email, opts) => {
        const message = remote ? await q.sendCode(email, opts) : null;
        if (message === null) setPending({ email, ...opts });
        return message;
      },

      verifyCode: async (email, code) => {
        if (!remote) {
          setAuth('signedIn'); // sample mode: any 6 digits work
          return null;
        }
        const message = await q.verifyCode(email, code);
        if (message === null) {
          setPending(null);
          await loadAccount();
        }
        return message;
      },

      signOut: async () => {
        forgetCheckupVisible();
        if (remote) await supabase().auth.signOut();
        else setAuth('signedOut');
      },

      deleteAccount: async () => {
        forgetCheckupVisible();
        if (remote) {
          await q.deleteAccount();
          await supabase().auth.signOut({ scope: 'local' });
        } else {
          setAuth('signedOut');
          setWatchlist([]);
        }
      },
    };
  }, [auth, watchlist, dataVersion, profile, pending, pendingPhone, remote, userId, remember, loadAccount, search, listings]);

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useStore(): Store {
  const s = useContext(Ctx);
  if (!s) throw new Error('useStore must be used inside StoreProvider');
  return s;
}
