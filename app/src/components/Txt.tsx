// The only text component screens use. It applies a type size from the design system,
// a color from the theme, and tabular figures for numbers so prices line up in columns.
import { Text, type TextProps } from 'react-native';

import { type Palette, type TypeVariant, type, useTheme } from '@/theme';

type Tone = 'ink' | 'muted' | 'accent' | 'up' | 'down' | 'onAccent' | 'onFill';

type Props = TextProps & {
  variant?: TypeVariant;
  tone?: Tone;
  numeric?: boolean; // use tabular figures (every price, percent and count)
  align?: 'left' | 'right' | 'center';
};

export function Txt({ variant = 'body', tone = 'ink', numeric, align, style, ...rest }: Props) {
  const colors: Palette = useTheme();
  return (
    <Text
      {...rest}
      style={[
        type[variant],
        { color: colors[tone] },
        numeric ? { fontVariant: ['tabular-nums'] } : null,
        align ? { textAlign: align } : null,
        style,
      ]}
    />
  );
}
