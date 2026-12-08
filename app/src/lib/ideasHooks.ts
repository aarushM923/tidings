// Loading hooks for the Ideas screens. They live apart from src/state on purpose: the app
// state holds the user's watchlist and profile, and Ideas code must never be able to reach
// them (SPEC 11.6; a test checks no Ideas file imports src/state).
//
// Sample mode (no backend) shows the sample ideas. With an account, the screens get
// whatever row-level security allows: nothing until Ideas is turned on, or a dry run for
// the owner.
import { useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';

import * as fakeIdeas from '@/fake/ideas';
import { FAKE_NOW } from '@/fake/market';

import {
  type IdeasMonth,
  loadIdeas,
  loadOwnerHoldings,
  loadScoreboard,
  type ScoreboardData,
} from './ideasData';
import { backendConfigured } from './supabase';

export type Loaded<T> = { data: T; loading: boolean; failed: boolean };

// Reloads each time the screen comes into view.
function useIdeasLoad<T>(sample: T, load: () => Promise<T>, empty: T): Loaded<T> {
  const [state, setState] = useState<Loaded<T>>({ data: empty, loading: backendConfigured, failed: false });
  useFocusEffect(
    useCallback(() => {
      if (!backendConfigured) return;
      let active = true;
      load()
        .then((data) => {
          if (active) setState({ data, loading: false, failed: false });
        })
        .catch(() => {
          if (active) setState((s) => ({ ...s, loading: false, failed: true }));
        });
      return () => {
        active = false;
      };
      // Each hook passes the same loader every time.
      // eslint-disable-next-line react-hooks/exhaustive-deps
    }, []),
  );
  return backendConfigured ? state : { data: sample, loading: false, failed: false };
}

export function useIdeasNow(): Date {
  return backendConfigured ? new Date() : FAKE_NOW;
}

const SAMPLE_MONTH: IdeasMonth = {
  month: fakeIdeas.IDEAS_MONTH,
  publishedOn: fakeIdeas.PUBLISHED_ON,
  ideas: fakeIdeas.ideas,
  dryRun: false,
};

export function useIdeas(): Loaded<IdeasMonth | null> {
  return useIdeasLoad<IdeasMonth | null>(SAMPLE_MONTH, loadIdeas, null);
}

const SAMPLE_SCOREBOARD: ScoreboardData = {
  firstPublication: fakeIdeas.FIRST_PUBLICATION_DATE,
  portfolio: fakeIdeas.scoreboardSeries.portfolio,
  spy: fakeIdeas.scoreboardSeries.spy,
  picks: fakeIdeas.scoreboardPicks,
};

export function useScoreboard(): Loaded<ScoreboardData> {
  return useIdeasLoad(SAMPLE_SCOREBOARD, loadScoreboard, { firstPublication: null, portfolio: [], spy: [], picks: [] });
}

export function useOwnerHoldings(): Loaded<string[]> {
  return useIdeasLoad(fakeIdeas.OWNER_HOLDINGS, loadOwnerHoldings, []);
}
