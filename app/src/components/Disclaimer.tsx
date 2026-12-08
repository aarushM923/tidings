// The Ideas disclaimer (SPEC 11.6). Every Ideas screen shows it. The wording is fixed;
// a test checks it word for word.
import { View } from 'react-native';

import { space } from '@/theme';

import { Rule } from './Rule';
import { Txt } from './Txt';

export const DISCLAIMER =
  'These ideas come from a published, rules-based model and are the same for every reader. ' +
  'They are not personalized advice or a recommendation to buy or sell. ' +
  'Past results, including backtests, do not predict future returns.';

export function Disclaimer() {
  return (
    <View style={{ marginTop: 24 }}>
      <Rule />
      <View style={{ paddingHorizontal: space.side, paddingVertical: 14 }}>
        <Txt variant="small" tone="muted" testID="ideas-disclaimer">
          {DISCLAIMER}
        </Txt>
      </View>
    </View>
  );
}
