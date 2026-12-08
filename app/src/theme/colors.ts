// Color tokens from SPEC 12.3. Screens never use a hex value directly; they ask the theme.
//
// Rules from the spec that these names enforce:
// - green (`up`) and red (`down`) are only for price changes, always next to a + or - sign;
// - `accent` is only for links and the one primary button on a screen;
// - `onAccent` is the text color on top of the accent (the primary button label).

export type Palette = {
  paper: string; // screen background
  ink: string; // main text, chart lines
  muted: string; // secondary text
  rule: string; // 1-point divider lines and input borders
  accent: string; // links and the primary button
  onAccent: string; // text on the primary button
  up: string; // positive price change
  down: string; // negative price change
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
};
