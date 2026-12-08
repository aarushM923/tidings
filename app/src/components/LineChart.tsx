// A line chart drawn with react-native-svg (SPEC 12.3): a 1.5-point line, no fill, three
// faint horizontal rules with muted labels, and the latest value labeled at the line's end.
// More than one series (the scoreboard) gives each line its own end label.
import { useState } from 'react';
import { View } from 'react-native';
import Svg, { Line, Path, Text as SvgText } from 'react-native-svg';

import { type Box, guideValues, linePath, valueRange, yFor } from '@/lib/chart';
import { fonts, useTheme } from '@/theme';

export type Series = { values: number[]; label?: string; tone?: 'ink' | 'muted' };

type Props = {
  series: Series[];
  height?: number;
  formatValue: (n: number) => string;
  accessibilityLabel: string; // a sentence describing the chart for screen readers
};

export function LineChart({ series, height = 200, formatValue, accessibilityLabel }: Props) {
  const colors = useTheme();
  const [width, setWidth] = useState(0);
  // Room on the right for the end labels, and on top and bottom for the guide labels.
  const box: Box = { width, height, top: 18, bottom: 8, left: 0, right: 92 };
  const range = valueRange(series.map((s) => s.values));
  const guides = guideValues(range);

  // Keep end labels from overlapping when two lines end close together.
  const ends = series
    .map((s, i) => ({ i, y: yFor(s.values[s.values.length - 1] ?? 0, range, box) }))
    .sort((a, b) => a.y - b.y);
  for (let k = 1; k < ends.length; k++) {
    const prev = ends[k - 1];
    const cur = ends[k];
    if (prev && cur && cur.y - prev.y < 16) cur.y = prev.y + 16;
  }

  return (
    <View
      accessible
      accessibilityRole="image"
      accessibilityLabel={accessibilityLabel}
      onLayout={(e) => setWidth(e.nativeEvent.layout.width)}
      style={{ height }}
    >
      {width > 0 ? (
        <Svg width={width} height={height}>
          {guides.map((g, i) => {
            const y = yFor(g, range, box);
            return (
              <Line key={`g${i}`} x1={0} x2={width - box.right + 8} y1={y} y2={y} stroke={colors.rule} strokeWidth={1} />
            );
          })}
          {guides.map((g, i) => (
            <SvgText
              key={`gl${i}`}
              x={0}
              y={yFor(g, range, box) - 4}
              fontSize={12}
              fontFamily={fonts.sans}
              fill={colors.muted}
            >
              {formatValue(g)}
            </SvgText>
          ))}
          {series.map((s, i) => (
            <Path
              key={`s${i}`}
              d={linePath(s.values, range, box)}
              stroke={s.tone === 'muted' ? colors.muted : colors.ink}
              strokeWidth={1.5}
              fill="none"
              strokeLinejoin="round"
            />
          ))}
          {ends.map(({ i, y }) => {
            const s = series[i];
            if (!s) return null;
            const last = s.values[s.values.length - 1] ?? 0;
            return (
              <SvgText
                key={`e${i}`}
                x={width - box.right + 14}
                y={y + 4}
                fontSize={13}
                fontFamily={fonts.sansBold}
                fill={s.tone === 'muted' ? colors.muted : colors.ink}
              >
                {s.label ? `${s.label} ${formatValue(last)}` : formatValue(last)}
              </SvgText>
            );
          })}
        </Svg>
      ) : null}
    </View>
  );
}
