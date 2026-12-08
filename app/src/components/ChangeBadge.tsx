// A percent change on a solid green or red block, like "+3.09%". The sign is always printed
// so color is never the only signal. A change that rounds to zero is plain, not colored.
import { View } from 'react-native';

import { formatChangePct } from '@/lib/format';
import { space, type TypeVariant, useTheme } from '@/theme';

import { Txt } from './Txt';

type Props = { fraction: number; variant?: TypeVariant; digits?: number };

export function ChangeBadge({ fraction, variant = 'secondaryStrong', digits = 2 }: Props) {
  const colors = useTheme();
  const rounded = Number((fraction * 100).toFixed(digits));
  const fill = rounded > 0 ? colors.up : rounded < 0 ? colors.down : colors.rule;
  return (
    <View style={{ backgroundColor: fill, borderRadius: space.radius, paddingHorizontal: 8, paddingVertical: 3 }}>
      <Txt variant={variant} tone={rounded === 0 ? 'ink' : 'onFill'} numeric>
        {formatChangePct(fraction, digits)}
      </Txt>
    </View>
  );
}


