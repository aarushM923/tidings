// Search by ticker or company name, with suggestions under the box when it is empty.
// Used in onboarding step 3 and on the "Add stocks" screen.
import { useState } from 'react';
import { Pressable, View } from 'react-native';

import { searchSecurities, securityFor, SUGGESTED } from '@/fake/market';
import { useStore } from '@/state/store';
import { space, useTheme } from '@/theme';

import { Rule } from './Rule';
import { TextField } from './TextField';
import { Txt } from './Txt';

export function StockSearch() {
  const colors = useTheme();
  const { watchlist, add, remove } = useStore();
  const [query, setQuery] = useState('');
  const results = query.trim()
    ? searchSecurities(query)
    : SUGGESTED.map((s) => securityFor(s)).filter((s) => s !== undefined);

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
        <Txt variant="small" tone="muted">
          {query.trim() ? `${results.length} ${results.length === 1 ? 'match' : 'matches'}` : 'Suggestions'}
        </Txt>
      </View>
      <Rule />
      {results.length === 0 ? (
        <View style={{ padding: space.side }}>
          <Txt tone="muted">No US-listed stock or fund matches that.</Txt>
        </View>
      ) : null}
      {results.map((s) => {
        const added = watchlist.includes(s.symbol);
        return (
          <View key={s.symbol}>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={`${added ? 'Remove' : 'Add'} ${s.symbol}, ${s.name}`}
              accessibilityState={{ selected: added }}
              onPress={() => (added ? remove(s.symbol) : add(s.symbol))}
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
              <Txt variant="secondaryStrong" tone={added ? 'muted' : 'accent'}>
                {added ? 'Added' : 'Add'}
              </Txt>
            </Pressable>
            <Rule />
          </View>
        );
      })}
    </View>
  );
}
