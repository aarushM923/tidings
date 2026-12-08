// The Company screen's price chart (owner's design change, 2026-12-09).
//
// - The line and the shading under it are green when the range ended higher than it started
//   and red when lower. The header next to it always prints the signed change too.
// - Touch and drag across it to read the price at any point: `onScrub` reports the index
//   under the finger, and `null` when the finger lifts.
// - A dot marks each point where an event happened. A tap near a dot calls `onMarker`.
// - For 1D a dashed line shows the previous close.
import { useState } from 'react';
import { type GestureResponderEvent, View } from 'react-native';
import Svg, { Circle, Line, Path } from 'react-native-svg';

import { type Box, linePath, valueRange, xFor, yFor } from '@/lib/chart';
import { type ChartPoint, indexAt, type Marker } from '@/lib/chartRanges';
import { useTheme } from '@/theme';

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
  const box: Box = { width, height, top: 10, bottom: 6, left: 6, right: 6 };
  const range = valueRange(baseline === undefined ? [values] : [values, [baseline]]);
  const stroke = tone === 'up' ? colors.up : tone === 'down' ? colors.down : colors.ink;
  const line = linePath(values, range, box);
  const bottom = height - box.bottom;
  // The shaded area: the line, then down to the bottom and back to the start.
  const area = points.length > 1 ? `${line} L${xFor(points.length - 1, points.length, box)},${bottom} L${xFor(0, points.length, box)},${bottom} Z` : '';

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
          <Path d={area} fill={stroke} fillOpacity={0.14} />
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
