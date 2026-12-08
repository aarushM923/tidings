// "Add stocks" from the Watchlist's Add button: the same search as onboarding.
import { router } from 'expo-router';
import { View } from 'react-native';

import { Button } from '@/components/Button';
import { Screen } from '@/components/Screen';
import { StockSearch } from '@/components/StockSearch';
import { Txt } from '@/components/Txt';
import { MAX_WATCHLIST, useStore } from '@/state/store';
import { space } from '@/theme';

export default function Add() {
  const { watchlist } = useStore();
  return (
    <Screen hasHeader footer={<Button label="Done" onPress={() => router.back()} />}>
      <View style={{ paddingHorizontal: space.side, paddingTop: 12, paddingBottom: 12 }}>
        <Txt variant="secondary" tone="muted" numeric>
          {watchlist.length} of {MAX_WATCHLIST} on your watchlist
        </Txt>
      </View>
      <StockSearch />
    </Screen>
  );
}
