// Section building blocks: a serif heading, a full-width tappable row with a rule under
// it, a label and value pair, and plain padded text.
import type { ReactNode } from 'react';
import { Pressable, View } from 'react-native';

import { space, useTheme } from '@/theme';

import { Rule } from './Rule';
import { Txt } from './Txt';

// A section opens with a short heavy rule above its serif heading, the way a newspaper
// marks a new section.
export function SectionHeading({ children, note }: { children: string; note?: string }) {
  const colors = useTheme();
  return (
    <View style={{ paddingHorizontal: space.side, paddingTop: 32, paddingBottom: 8, gap: 2 }}>
      <View style={{ height: 2, width: 32, backgroundColor: colors.ink, marginBottom: 10 }} />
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

type RowProps = {
  onPress?: () => void;
  children: ReactNode;
  rule?: boolean;
  accessibilityLabel?: string;
};

// Full-width row with 16-point side margins and a 1-point rule below.
export function Row({ onPress, children, rule = true, accessibilityLabel }: RowProps) {
  const colors = useTheme();
  const body = (
    <View
      style={{
        minHeight: space.touch,
        paddingHorizontal: space.side,
        paddingVertical: 12,
        justifyContent: 'center',
      }}
    >
      {children}
    </View>
  );
  return (
    <View>
      {onPress ? (
        <Pressable
          onPress={onPress}
          accessibilityRole="button"
          accessibilityLabel={accessibilityLabel}
          style={({ pressed }) => ({ backgroundColor: pressed ? colors.rule : 'transparent' })}
        >
          {body}
        </Pressable>
      ) : (
        body
      )}
      {rule ? <Rule /> : null}
    </View>
  );
}

// "Label ......... value" on one line, used for numbers behind an event or estimates.
export function KeyValue({ label, value, numeric = true }: { label: string; value: ReactNode; numeric?: boolean }) {
  return (
    <Row>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: 16 }}>
        <Txt variant="secondary" tone="muted" style={{ flexShrink: 1 }}>
          {label}
        </Txt>
        {typeof value === 'string' ? (
          <Txt variant="secondary" numeric={numeric} align="right" style={{ flexShrink: 1 }}>
            {value}
          </Txt>
        ) : (
          value
        )}
      </View>
    </Row>
  );
}

// Body text with side margins.
export function Para({ children, tone = 'ink', variant = 'body' }: {
  children: ReactNode;
  tone?: 'ink' | 'muted';
  variant?: 'body' | 'secondary' | 'small';
}) {
  return (
    <View style={{ paddingHorizontal: space.side, paddingVertical: 6 }}>
      <Txt variant={variant} tone={tone}>
        {children}
      </Txt>
    </View>
  );
}
