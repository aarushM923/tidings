// A row of text choices, like "All | Important only". The selected choice sits on a filled
// ink block (owner's design change, 2026-12-09, to match the chart's range buttons).
import { Pressable, View } from 'react-native';

import { space, useTheme } from '@/theme';

import { Txt } from './Txt';

type Props<T extends string> = {
  options: readonly { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
  accessibilityLabel: string;
};

export function Segmented<T extends string>({ options, value, onChange, accessibilityLabel }: Props<T>) {
  const colors = useTheme();
  return (
    <View
      accessibilityRole="radiogroup"
      accessibilityLabel={accessibilityLabel}
      style={{ flexDirection: 'row', gap: 6, paddingHorizontal: space.side, paddingVertical: 6, flexWrap: 'wrap' }}
    >
      {options.map((o) => {
        const selected = o.value === value;
        return (
          <Pressable
            key={o.value}
            accessibilityRole="radio"
            accessibilityState={{ selected }}
            onPress={() => onChange(o.value)}
            hitSlop={5}
            style={{
              minHeight: 34,
              paddingHorizontal: 12,
              borderRadius: space.radius,
              justifyContent: 'center',
              backgroundColor: selected ? colors.ink : colors.card,
            }}
          >
            <Txt variant="secondaryStrong" tone={selected ? 'ink' : 'muted'} style={selected ? { color: colors.paper } : null}>
              {o.label}
            </Txt>
          </Pressable>
        );
      })}
    </View>
  );
}
