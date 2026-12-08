// Color tokens from SPEC 12.3. Screens never use a hex value directly; they ask the theme.
//
// Rules from the spec that these names enforce:
// - green (`up`) and red (`down`) are only for price changes, always next to a + or - sign;
// - `accent` is only for links and the one primary button on a screen;
// - `onAccent` is the text color on top of the accent (the primary button label).
//
// Changed on 2026-12-09 at the owner's request (docs/DECISIONS.md): content sits on cards,
// and a stock's header card and chart are tinted green or red by the direction of the
// selected range. Color still always comes with a + or - sign.

export type Palette = {
  paper: string; // screen background
  ink: string; // main text, chart lines
  muted: string; // secondary text
  rule: string; // 1-point divider lines and input borders
  accent: string; // links and the primary button
  onAccent: string; // text on the primary button
  up: string; // positive price change
  down: string; // negative price change
  card: string; // background of a card
  upTint: string; // background of a card about a rise
  downTint: string; // background of a card about a fall
  onFill: string; // text on a solid up or down badge
};

export const light: Palette = {
  paper: '#FAF8F3',
  ink: '#1B1B1A',
  muted: '#5F5E5A',
  rule: '#E3DFD6',
  accent: '#1F3A5F',
  onAccent: '#FAF8F3',
  up: '#0B6E3A',
  down: '#B3261E',
  card: '#F0EDE5',
  upTint: '#E3F0E6',
  downTint: '#F8E5E1',
  onFill: '#FFFFFF',
};

export const dark: Palette = {
  paper: '#121211',
  ink: '#EDEBE6',
  muted: '#A3A19B',
  rule: '#2C2B28',
  accent: '#8FB0D9',
  onAccent: '#121211',
  up: '#5FBF87',
  down: '#F08A80',
  card: '#1E1D1B',
  upTint: '#16271C',
  downTint: '#2D1B19',
  onFill: '#121211',
};
