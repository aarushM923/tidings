// A text input with a large label above it (SPEC 12.1: "two fields, large labels above them").
import { TextInput, type TextInputProps, View } from 'react-native';

import { space, type, useTheme } from '@/theme';

import { Txt } from './Txt';

type Props = TextInputProps & { label: string; hint?: string };

export function TextField({ label, hint, style, ...rest }: Props) {
  const colors = useTheme();
  return (
    <View style={{ gap: 6 }}>
      <Txt variant="bodyStrong">{label}</Txt>
      <TextInput
        accessibilityLabel={label}
        placeholderTextColor={colors.muted}
        style={[
          type.body,
          {
            color: colors.ink,
            minHeight: 50,
            paddingHorizontal: 12,
            paddingVertical: 12,
            borderWidth: space.rule,
            borderColor: colors.muted,
            borderRadius: space.radius,
          },
          style,
        ]}
        {...rest}
      />
      {hint ? (
        <Txt variant="small" tone="muted">
          {hint}
        </Txt>
      ) : null}
    </View>
  );
}
