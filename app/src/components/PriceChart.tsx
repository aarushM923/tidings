// The Company screen's price chart (owner's design change, 2026-12-09).
//
// - One line, green when the range ended higher than it started and red when lower. The
//   header above it always prints the signed change too.
// - A price scale on the right: round prices ($340, $350 ...) with faint lines across, so
//   the size of a move in dollars can be read off the chart (owner's request, 2026-12-09).
// - Touch and drag across it to read the price at any point: `onScrub` reports the index
//   under the finger, and `null` when the finger lifts.
// - A dot marks each point where an event happened. A tap near a dot calls `onMarker`.
// - For 1D a dashed line shows the previous close.
import { useState } from 'react';
import { type GestureResponderEvent, View } from 'react-native';
import Svg, { Circle, Line, Path, Text as SvgText } from 'react-native-svg';

import { type Box, linePath, niceTicks, tickLabel, valueRange, xFor, yFor } from '@/lib/chart';
import { type ChartPoint, indexAt, type Marker } from '@/lib/chartRanges';
import { fonts, useTheme } from '@/theme';

type Props = {
  points: ChartPoint[];
  tone: 'up' | 'down' | 'flat';
  markers: Marker[];
  baseline?: number; // the previous close, drawn as a dashed line
  scrubIndex: number | null;
  onScrub: (index: number | null) => void;
  onMarker: (marker: Marker) => void;
  height?: number;
  accessibilityLabel: string;
};

const MOVE_SLOP = 6; // points the finger can move and still count as a tap
const LABEL_SIZE = 12;
const CHAR_WIDTH = 7; // about how wide one character of a 12-point label is

export function PriceChart({
  points,
  tone,
  markers,
  baseline,
  scrubIndex,
  onScrub,
  onMarker,
  height = 180,
  accessibilityLabel,
}: Props) {
  const colors = useTheme();
  const [width, setWidth] = useState(0);
  const [startX, setStartX] = useState(0);
  const values = points.map((p) => p.value);
  const range = valueRange(baseline === undefined ? [values] : [values, [baseline]]);
  const { ticks, step } = niceTicks(range);
  const labels = ticks.map((t) => tickLabel(t, step));
  // The price labels sit in a column on the right, as wide as the longest one.
  const gutter = Math.max(...labels.map((l) => l.length)) * CHAR_WIDTH + 10;
  const box: Box = { width, height, top: 10, bottom: 6, left: 6, right: gutter };
  const stroke = tone === 'up' ? colors.up : tone === 'down' ? colors.down : colors.ink;
  const line = linePath(values, range, box);
  const bottom = height - box.bottom;

  const plotX = (e: GestureResponderEvent) => e.nativeEvent.locationX - box.left;
  const plotWidth = width - box.left - box.right;
  const scrubAt = (e: GestureResponderEvent) => onScrub(indexAt(plotX(e), plotWidth, points.length));

  const release = (e: GestureResponderEvent) => {
    // A tap (not a drag) near a dot opens that event.
    if (Math.abs(e.nativeEvent.locationX - startX) < MOVE_SLOP) {
      const i = indexAt(plotX(e), plotWidth, points.length);
      const tolerance = Math.max(1, Math.round(points.length / 30));
      const hit = markers
        .filter((m) => Math.abs(m.index - i) <= tolerance)
        .sort((a, b) => Math.abs(a.index - i) - Math.abs(b.index - i))[0];
      if (hit) onMarker(hit);
    }
    onScrub(null);
  };

  const scrub = scrubIndex !== null ? points[scrubIndex] : undefined;

  return (
    <View
      accessible
      accessibilityRole="image"
      accessibilityLabel={accessibilityLabel}
      onLayout={(e) => setWidth(e.nativeEvent.layout.width)}
      style={{ height }}
      // Take the touch at once and keep it, so dragging sideways is not taken as a scroll.
      onStartShouldSetResponder={() => points.length > 1}
      onMoveShouldSetResponder={() => points.length > 1}
      onResponderTerminationRequest={() => false}
      onResponderGrant={(e) => {
        setStartX(e.nativeEvent.locationX);
        scrubAt(e);
      }}
      onResponderMove={scrubAt}
      onResponderRelease={release}
      onResponderTerminate={() => onScrub(null)}
    >
      {width > 0 && points.length > 1 ? (
        <Svg width={width} height={height} pointerEvents="none">
          {ticks.map((t, i) => {
            const y = yFor(t, range, box);
            return (
              <SvgText
                key={`label-${t}`}
                x={width - 2}
                y={y + LABEL_SIZE / 3}
                textAnchor="end"
                fontSize={LABEL_SIZE}
                fontFamily={fonts.sans}
                fill={colors.muted}
              >
                {labels[i]}
              </SvgText>
            );
          })}
          {ticks.map((t) => (
            <Line
              key={`rule-${t}`}
              x1={box.left}
              x2={width - box.right + 4}
              y1={yFor(t, range, box)}
              y2={yFor(t, range, box)}
              stroke={colors.rule}
              strokeWidth={1}
            />
          ))}
          {baseline !== undefined ? (
            <Line
              x1={box.left}
              x2={width - box.right}
              y1={yFor(baseline, range, box)}
              y2={yFor(baseline, range, box)}
              stroke={colors.muted}
              strokeWidth={1}
              strokeDasharray="3 4"
            />
          ) : null}
          <Path d={line} stroke={stroke} strokeWidth={2} fill="none" strokeLinejoin="round" strokeLinecap="round" />
          {markers.map((m) => {
            const p = points[m.index];
            if (!p) return null;
            return (
              <Circle
                key={m.event.id}
                cx={xFor(m.index, points.length, box)}
                cy={yFor(p.value, range, box)}
                r={5}
                fill={colors.paper}
                stroke={colors.ink}
                strokeWidth={2}
              />
            );
          })}
          {scrub && scrubIndex !== null ? (
            <>
              <Line
                x1={xFor(scrubIndex, points.length, box)}
                x2={xFor(scrubIndex, points.length, box)}
                y1={box.top}
                y2={bottom}
                stroke={colors.muted}
                strokeWidth={1}
              />
              <Circle cx={xFor(scrubIndex, points.length, box)} cy={yFor(scrub.value, range, box)} r={4.5} fill={stroke} />
            </>
          ) : null}
        </Svg>
      ) : null}
    </View>
  );
}
