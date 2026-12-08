// Buttons. `primary` is the single accent-colored button a screen may have. `secondary`
// is outlined in the rule color. `link` is accent text with no box.
import { Pressable, type PressableProps } from 'react-native';

import { space, useTheme } from '@/theme';

import { Txt } from './Txt';

type Props = Omit<PressableProps, 'children'> & {
  label: string;
  kind?: 'primary' | 'secondary' | 'link';
};

export function Button({ label, kind = 'primary', disabled, style, ...rest }: Props) {
  const colors = useTheme();
  if (kind === 'link') {
    return (
      <Pressable
        accessibilityRole="link"
        hitSlop={8}
        disabled={disabled}
        style={(state) => [
          { minHeight: space.touch, justifyContent: 'center', opacity: state.pressed ? 0.6 : 1 },
          typeof style === 'function' ? style(state) : style,
        ]}
        {...rest}
      >
        <Txt tone="accent" variant="body">
          {label}
        </Txt>
      </Pressable>
    );
  }
  const primary = kind === 'primary';
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: !!disabled }}
      disabled={disabled}
      style={(state) => [
        {
          minHeight: 50,
          paddingHorizontal: 20,
          paddingVertical: 12,
          borderRadius: space.radius,
          alignItems: 'center',
          justifyContent: 'center',
          backgroundColor: primary ? colors.accent : 'transparent',
          borderWidth: primary ? 0 : space.rule,
          borderColor: colors.rule,
          // A disabled primary button stays readable; only its strength drops.
          opacity: disabled ? 0.55 : state.pressed ? 0.8 : 1,
        },
        typeof style === 'function' ? style(state) : style,
      ]}
      {...rest}
    >
      <Txt variant="bodyStrong" tone={primary ? 'onAccent' : 'ink'} align="center">
        {label}
      </Txt>
    </Pressable>
  );
}
