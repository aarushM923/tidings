// Page wrapper: paper background, safe-area padding at the top when there is no header,
// and an optional serif title. With a `dateline`, the title becomes a newspaper-style
// masthead: the date above, the title, and a heavy ink rule below.
// `scroll` wraps the content in a ScrollView.
import type { ReactNode } from 'react';
import { ScrollView, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { space, useTheme } from '@/theme';

import { Txt } from './Txt';

type Props = {
  title?: string;
  dateline?: string; // "Tuesday, December 8", shown small above the title on the tabs
  right?: ReactNode; // something at the top right of the title row, like "Add"
  scroll?: boolean;
  // Screens inside a stack with a native header already have the top inset handled.
  hasHeader?: boolean;
  footer?: ReactNode; // pinned to the bottom, for the primary button
  children: ReactNode;
};

export function Screen({ title, dateline, right, scroll = true, hasHeader = false, footer, children }: Props) {
  const colors = useTheme();
  const head = title ? (
    <View style={{ paddingHorizontal: space.side, paddingTop: hasHeader ? 8 : 12 }}>
      {dateline ? (
        <Txt variant="small" tone="muted" style={{ marginBottom: 2 }}>
          {dateline}
        </Txt>
      ) : null}
      <View style={{ flexDirection: 'row', alignItems: 'flex-end', justifyContent: 'space-between', gap: 12 }}>
        <Txt variant="title" accessibilityRole="header" style={{ flexShrink: 1 }}>
          {title}
        </Txt>
        {right}
      </View>
      {/* The masthead rule: 2 points of ink, like the line under a newspaper's name. */}
      <View style={{ height: dateline ? 2 : 0, backgroundColor: colors.ink, marginTop: 10 }} />
      <View style={{ height: dateline ? 0 : 2 }} />
    </View>
  ) : null;

  return (
    <SafeAreaView
      edges={hasHeader ? ['left', 'right'] : ['top', 'left', 'right']}
      style={{ flex: 1, backgroundColor: colors.paper }}
    >
      {scroll ? (
        <ScrollView contentContainerStyle={{ paddingBottom: 32 }} keyboardShouldPersistTaps="handled">
          {head}
          {children}
        </ScrollView>
      ) : (
        <View style={{ flex: 1 }}>
          {head}
          {children}
        </View>
      )}
      {footer ? (
        <SafeAreaView edges={['bottom']} style={{ paddingHorizontal: space.side, paddingVertical: 12 }}>
          {footer}
        </SafeAreaView>
      ) : null}
    </SafeAreaView>
  );
}
