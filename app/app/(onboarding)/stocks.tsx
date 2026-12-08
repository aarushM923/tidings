// Onboarding step 3: add stocks. The user can skip, but until 3 are added the button
// says why more help (SPEC 12.1).
import { router } from 'expo-router';

import { Button } from '@/components/Button';
import { Step } from '@/components/Step';
import { StockSearch } from '@/components/StockSearch';
import { TEXTS_AVAILABLE } from '@/config';
import { MIN_USEFUL, stocksButtonLabel } from '@/lib/onboarding';
import { useStore } from '@/state/store';

export default function Stocks() {
  const { watchlist } = useStore();
  return (
    <Step
      step={3}
      title="Add the stocks you follow"
      intro="Tap a company to add it. You can change this any time."
      footer={
        <Button
          kind={watchlist.length < MIN_USEFUL ? 'secondary' : 'primary'}
          label={stocksButtonLabel(watchlist.length)}
          // Until texts launch, email is the only choice, so the reach step is skipped.
          onPress={() => router.push(TEXTS_AVAILABLE ? '/reach' : '/notifications')}
        />
      }
    >
      <StockSearch />
    </Step>
  );
}
