// WCAG 2.1 contrast ratio between two colors, used by the test that keeps every
// text and background pair at 4.5:1 or better (SPEC 12.3).
// Formula: https://www.w3.org/TR/WCAG21/#dfn-contrast-ratio

// Turn "#RRGGBB" into its relative luminance (0 for black, 1 for white).
export function luminance(hex: string): number {
  const m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(hex);
  if (!m) throw new Error(`Not a #RRGGBB color: ${hex}`);
  const [r, g, b] = [m[1], m[2], m[3]].map((part) => {
    const c = parseInt(part ?? '0', 16) / 255;
    // Undo the sRGB gamma curve to get linear light.
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  }) as [number, number, number];
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

// Ratio from 1 (same color) to 21 (black on white). Order of the two colors does not matter.
export function contrastRatio(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [number, number];
  return (hi + 0.05) / (lo + 0.05);
}
