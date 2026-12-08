// A rounded block of content on a slightly darker background (owner's design change,
// 2026-12-09). `tone` tints it green or red when the whole card is about a rise or a fall.
// With `onPress` the whole card is one button and darkens while pressed.
import type { ReactNode } from 'react';
import { Pressable, View, type StyleProp, type ViewStyle } from 'react-native';

import { space, useTheme } from '@/theme';

import { Txt } from './Txt';

export type CardTone = 'plain' | 'up' | 'down';

type Props = {
  children: ReactNode;
  tone?: CardTone;
  onPress?: () => void;
  accessibilityLabel?: string;
  style?: StyleProp<ViewStyle>;
};

export function Card({ children, tone = 'plain', onPress, accessibilityLabel, style }: Props) {
  const colors = useTheme();
  const background = tone === 'up' ? colors.upTint : tone === 'down' ? colors.downTint : colors.card;
  const base: ViewStyle = { backgroundColor: background, borderRadius: space.cardRadius, padding: space.cardPad };
  if (!onPress) return <View style={[base, style]}>{children}</View>;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel}
      onPress={onPress}
      style={({ pressed }) => [base, { minHeight: space.touch, opacity: pressed ? 0.7 : 1 }, style]}
    >
      {children}
    </Pressable>
  );
}

// Cards in a column with the standard gap, inset from the screen edges.
export function CardStack({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) {
  return <View style={[{ paddingHorizontal: space.side, gap: space.gap }, style]}>{children}</View>;
}

// A serif heading above a group of cards, with an optional note under it.
export function CardHeading({ children, note }: { children: string; note?: string }) {
  return (
    <View style={{ paddingHorizontal: space.side, paddingTop: 28, paddingBottom: 10, gap: 2 }}>
      <Txt variant="heading" accessibilityRole="header">
        {children}
      </Txt>
      {note ? (
        <Txt variant="secondary" tone="muted">
          {note}
        </Txt>
      ) : null}
    </View>
  );
}

// "Label        value" on one line inside a card.
export function CardLine({ label, value }: { label: string; value: string }) {
  return (
    <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: 12, paddingVertical: 4 }}>
      <Txt variant="secondary" tone="muted" style={{ flexShrink: 1 }}>
        {label}
      </Txt>
      <Txt variant="secondary" numeric align="right" style={{ flexShrink: 1 }}>
        {value}
      </Txt>
    </View>
  );
}
