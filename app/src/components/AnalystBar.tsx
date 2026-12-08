// Analyst ratings as one bar split into buy (green), hold (gray) and sell (red), the same
// width per analyst. The counts are always printed next to it, so color is not the only
// signal. These are other firms' published ratings, the same for every reader; the app
// itself never tells anyone to buy or sell.
import { View } from 'react-native';

import { useTheme } from '@/theme';
import type { AnalystCounts } from '@/types';

export function buyShare(c: AnalystCounts): number {
  const total = c.buy + c.hold + c.sell;
  return total > 0 ? Math.round((c.buy / total) * 100) : 0;
}

export function AnalystBar({ counts: c, width }: { counts: AnalystCounts; width?: number }) {
  const colors = useTheme();
  const parts: [number, string][] = [
    [c.buy, colors.up],
    [c.hold, colors.muted],
    [c.sell, colors.down],
  ];
  return (
    <View
      accessible
      accessibilityLabel={`Analyst ratings, ${c.buy} buy, ${c.hold} hold, ${c.sell} sell`}
      style={{ flexDirection: 'row', height: 6, width, borderRadius: 3, overflow: 'hidden', gap: 2 }}
    >
      {parts.map(([n, color], i) => (n > 0 ? <View key={i} style={{ flex: n, backgroundColor: color }} /> : null))}
    </View>
  );
}
