// The 1D, 1W, 1M, 1Y buttons above a chart. The chosen one sits on a filled block.
import { Pressable, View } from 'react-native';

import type { Range } from '@/lib/chartRanges';
import { space, useTheme } from '@/theme';

import { Txt } from './Txt';

type Props = { ranges: readonly Range[]; value: Range; onChange: (r: Range) => void };

export function RangePicker({ ranges, value, onChange }: Props) {
  const colors = useTheme();
  return (
    <View accessibilityRole="radiogroup" accessibilityLabel="Chart range" style={{ flexDirection: 'row', gap: 6 }}>
      {ranges.map((r) => {
        const selected = r === value;
        return (
          <Pressable
            key={r}
            accessibilityRole="radio"
            accessibilityState={{ selected }}
            accessibilityLabel={LABELS[r]}
            onPress={() => onChange(r)}
            hitSlop={6}
            style={{
              minHeight: 34,
              minWidth: 48,
              borderRadius: space.radius,
              alignItems: 'center',
              justifyContent: 'center',
              backgroundColor: selected ? colors.ink : 'transparent',
            }}
          >
            <Txt variant="secondaryStrong" tone={selected ? 'ink' : 'muted'} style={selected ? { color: colors.paper } : null}>
              {r}
            </Txt>
          </Pressable>
        );
      })}
    </View>
  );
}

const LABELS: Record<Range, string> = { '1D': 'One day', '1W': 'One week', '1M': 'One month', '1Y': 'One year' };
