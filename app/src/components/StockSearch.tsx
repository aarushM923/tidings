// Search by ticker or company name, with suggestions under the box when it is empty.
// Used in onboarding step 3 and on the "Add stocks" screen.
// The search runs 250 ms after the last key press, so typing "apple" makes one request,
// not five. Answers that arrive after a newer search started are ignored.
import { useEffect, useRef, useState } from 'react';
import { Pressable, View } from 'react-native';

import { SUGGESTED } from '@/fake/market';
import type { Listing } from '@/lib/queries';
import { MAX_WATCHLIST, useStore } from '@/state/store';
import { space, useTheme } from '@/theme';

import { Rule } from './Rule';
import { SharesField } from './SharesField';
import { TextField } from './TextField';
import { Txt } from './Txt';

const DEBOUNCE_MS = 250;

// With `shares`, each added row gets an optional "shares you own" field (SPEC 19.1).
export function StockSearch({ shares }: { shares?: Record<string, number> } = {}) {
  const colors = useTheme();
  const { watchlist, add, remove, search, listings } = useStore();
  const [query, setQuery] = useState('');
  const [suggestions, setSuggestions] = useState<Listing[]>([]);
  const [results, setResults] = useState<Listing[]>([]);
  const [status, setStatus] = useState<'idle' | 'searching' | 'done' | 'failed'>('idle');
  const latest = useRef(0); // number of the newest search, to drop stale answers

  // Suggestions (SPEC 12.1), with names from the database.
  useEffect(() => {
    listings(SUGGESTED)
      .then(setSuggestions)
      .catch(() => setSuggestions([]));
  }, [listings]);

  useEffect(() => {
    const text = query.trim();
    if (!text) return;
    const id = ++latest.current;
    const timer = setTimeout(() => {
      setStatus('searching');
      search(text)
        .then((found) => {
          if (id !== latest.current) return;
          setResults(found);
          setStatus('done');
        })
        .catch(() => {
          if (id === latest.current) setStatus('failed');
        });
    }, DEBOUNCE_MS);
    return () => clearTimeout(timer);
  }, [query, search]);

  const searching = query.trim().length > 0;
  const shown = searching ? results : suggestions;
  const full = watchlist.length >= MAX_WATCHLIST;

  let heading = 'Suggestions';
  if (searching && status === 'done') {
    heading = `${results.length} ${results.length === 1 ? 'match' : 'matches'}`;
  } else if (searching) {
    heading = 'Searching';
  }

  return (
    <View>
      <View style={{ paddingHorizontal: space.side, paddingBottom: 16 }}>
        <TextField
          label="Search"
          placeholder="Ticker or company name"
          value={query}
          onChangeText={setQuery}
          autoCapitalize="characters"
          autoCorrect={false}
          returnKeyType="search"
        />
      </View>
      <View style={{ paddingHorizontal: space.side, paddingBottom: 6 }}>
        <Txt variant="small" tone="muted" numeric>
          {full ? `Your watchlist is full at ${MAX_WATCHLIST}. Remove one to add another.` : heading}
        </Txt>
      </View>
      <Rule />
      {searching && status === 'failed' ? (
        <View style={{ padding: space.side }}>
          <Txt tone="muted">Search is not working right now. Check your connection and try again.</Txt>
        </View>
      ) : null}
      {searching && status === 'done' && results.length === 0 ? (
        <View style={{ padding: space.side }}>
          <Txt tone="muted">No US-listed stock or fund matches that.</Txt>
        </View>
      ) : null}
      {(searching && status !== 'done' ? [] : shown).map((s) => {
        const added = watchlist.includes(s.symbol);
        return (
          <View key={s.symbol}>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={`${added ? 'Remove' : 'Add'} ${s.symbol}, ${s.name}`}
              accessibilityState={{ selected: added, disabled: !added && full }}
              disabled={!added && full}
              onPress={() => (added ? remove(s.symbol) : add(s))}
              style={({ pressed }) => ({
                minHeight: 56,
                paddingHorizontal: space.side,
                paddingVertical: 10,
                flexDirection: 'row',
                alignItems: 'center',
                gap: 12,
                backgroundColor: pressed ? colors.rule : 'transparent',
              })}
            >
              <View style={{ flex: 1 }}>
                <Txt variant="bodyStrong">{s.symbol}</Txt>
                <Txt variant="secondary" tone="muted" numberOfLines={1}>
                  {s.name}
                  {s.kind === 'adr' ? ' · ADR' : s.kind === 'etf' ? ' · Fund' : ''}
                </Txt>
              </View>
              <Txt variant="secondaryStrong" tone={added || full ? 'muted' : 'accent'}>
                {added ? 'Added' : 'Add'}
              </Txt>
            </Pressable>
            {added && shares ? (
              <View style={{ paddingHorizontal: space.side, paddingBottom: 12 }}>
                <SharesField
                  key={`${s.symbol}:${shares[s.symbol]}`}
                  symbol={s.symbol}
                  initial={shares[s.symbol]}
                  compact
                />
              </View>
            ) : null}
            <Rule />
          </View>
        );
      })}
    </View>
  );
}
