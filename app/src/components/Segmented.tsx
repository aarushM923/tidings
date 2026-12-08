// A row of text choices, like "All | Important only" or "1M | 1Y". The selected choice is
// ink with a 2-point underline; the others are muted. No pills, no fills (SPEC 12.5).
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
      style={{ flexDirection: 'row', gap: 20, paddingHorizontal: space.side, flexWrap: 'wrap' }}
    >
      {options.map((o) => {
        const selected = o.value === value;
        return (
          <Pressable
            key={o.value}
            accessibilityRole="radio"
            accessibilityState={{ selected }}
            onPress={() => onChange(o.value)}
            style={{
              minHeight: space.touch,
              justifyContent: 'center',
              borderBottomWidth: 2,
              borderBottomColor: selected ? colors.ink : 'transparent',
            }}
          >
            <Txt variant={selected ? 'secondaryStrong' : 'secondary'} tone={selected ? 'ink' : 'muted'}>
              {o.label}
            </Txt>
          </Pressable>
        );
      })}
    </View>
  );
}
