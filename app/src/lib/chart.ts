// Pure math for the hand-drawn line charts, kept apart from the drawing so it can be tested.

export type Box = { width: number; height: number; top: number; bottom: number; left: number; right: number };

// The value range shown on the chart: from the lowest to the highest value across every
// series, padded by 5% above and 15% below. The extra room below keeps the line clear of
// the bottom guide label, which sits just above its rule.
export function valueRange(series: number[][]): { min: number; max: number } {
  const all = series.flat();
  if (all.length === 0) return { min: 0, max: 1 };
  let min = Math.min(...all);
  let max = Math.max(...all);
  if (min === max) {
    // A flat line: give it some room so it sits in the middle.
    min -= 1;
    max += 1;
  }
  const span = max - min;
  return { min: min - span * 0.15, max: max + span * 0.05 };
}

// Three horizontal guide lines: at the bottom, middle and top of the range.
export function guideValues(range: { min: number; max: number }): [number, number, number] {
  return [range.min, (range.min + range.max) / 2, range.max];
}

// Map a value to a y pixel. Larger values are higher on screen (smaller y).
export function yFor(value: number, range: { min: number; max: number }, box: Box): number {
  const plotHeight = box.height - box.top - box.bottom;
  return box.top + ((range.max - value) / (range.max - range.min)) * plotHeight;
}

// Map the i-th of n points to an x pixel, spread evenly from left to right.
export function xFor(i: number, n: number, box: Box): number {
  const plotWidth = box.width - box.left - box.right;
  return n <= 1 ? box.left + plotWidth : box.left + (i / (n - 1)) * plotWidth;
}

// An SVG path like "M0,10 L5,8 L10,12" through every value.
export function linePath(values: number[], range: { min: number; max: number }, box: Box): string {
  return values
    .map((v, i) => `${i === 0 ? 'M' : 'L'}${xFor(i, values.length, box).toFixed(1)},${yFor(v, range, box).toFixed(1)}`)
    .join(' ');
}

// Round prices for the chart's price scale, like $345, $350, $355: the largest step of 1,
// 2, 2.5 or 5 times a power of ten that still puts at least 3 labels inside the range.
export function niceTicks(range: { min: number; max: number }): { ticks: number[]; step: number } {
  const span = range.max - range.min;
  if (!(span > 0)) return { ticks: [range.min], step: 1 };
  const base = 10 ** Math.floor(Math.log10(span));
  let ticks: number[] = [];
  let step = base;
  for (const m of [10, 5, 2.5, 2, 1, 0.5, 0.25, 0.2, 0.1]) {
    step = m * base;
    // Round to the step's decimals so tiny floating-point errors never show up in a label.
    const decimals = Math.max(0, -Math.floor(Math.log10(step)) + 2);
    ticks = [];
    for (let t = Math.ceil(range.min / step) * step; t <= range.max + step * 1e-9; t += step) {
      ticks.push(Number(t.toFixed(decimals)));
    }
    if (ticks.length >= 3) break;
  }
  return { ticks, step };
}

// A price-scale label: "$350" when the steps are whole dollars, "$12.50" when they are not.
export function tickLabel(value: number, step: number): string {
  const decimals = Number.isInteger(step) ? 0 : 2;
  return `$${value.toLocaleString('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}`;
}
