// A tiny line of the last month's closes for a watchlist row: one 1.5-point ink line, no
// labels or fill. It is always ink, never green or red; the row's signed percent says
// which way the day went.
import Svg, { Path } from 'react-native-svg';

import { linePath, valueRange } from '@/lib/chart';
import { useTheme } from '@/theme';

type Props = { values: number[]; width?: number; height?: number; label: string };

export function Sparkline({ values, width = 64, height = 28, label }: Props) {
  const colors = useTheme();
  if (values.length < 2) return null;
  // Use the plain min-to-max range here: no guide labels need room below the line.
  const r = valueRange([values]);
  const span = r.max - r.min;
  const range = { min: r.min + span * 0.1, max: r.max };
  const box = { width, height, top: 2, bottom: 2, left: 1, right: 1 };
  return (
    <Svg width={width} height={height} accessibilityLabel={label} accessibilityRole="image">
      <Path d={linePath(values, range, box)} stroke={colors.ink} strokeWidth={1.5} fill="none" strokeLinejoin="round" />
    </Svg>
  );
}
