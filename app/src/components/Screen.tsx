// Page wrapper: paper background, safe-area padding at the top when there is no header,
// and an optional serif title. `scroll` wraps the content in a ScrollView.
import type { ReactNode } from 'react';
import { ScrollView, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { space, useTheme } from '@/theme';

import { Txt } from './Txt';

type Props = {
  title?: string;
  right?: ReactNode; // something at the top right of the title row, like "Add"
  scroll?: boolean;
  // Screens inside a stack with a native header already have the top inset handled.
  hasHeader?: boolean;
  footer?: ReactNode; // pinned to the bottom, for the primary button
  children: ReactNode;
};

export function Screen({ title, right, scroll = true, hasHeader = false, footer, children }: Props) {
  const colors = useTheme();
  const head = title ? (
    <View
      style={{
        flexDirection: 'row',
        alignItems: 'flex-end',
        justifyContent: 'space-between',
        paddingHorizontal: space.side,
        paddingTop: hasHeader ? 8 : 16,
        paddingBottom: 12,
        gap: 12,
      }}
    >
      <Txt variant="title" accessibilityRole="header" style={{ flexShrink: 1 }}>
        {title}
      </Txt>
      {right}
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
