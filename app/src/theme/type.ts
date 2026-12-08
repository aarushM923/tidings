// Type tokens from SPEC 12.3.
//
// Each weight is its own font family name. On Android, `fontWeight` does not pick a weight
// from a custom font, so we never set fontWeight; we switch family instead.
import type { TextStyle } from 'react-native';

export const fonts = {
  serif: 'SourceSerif4_600SemiBold', // screen titles, section headings, company names
  sans: 'IBMPlexSans_400Regular', // everything else
  sansMedium: 'IBMPlexSans_500Medium',
  sansBold: 'IBMPlexSans_600SemiBold', // tickers, button labels
} as const;

// Sizes in points. Line heights are about 1.3 times the size so text stays readable at
// 130% system text size (React Native scales both together).
export const type = {
  title: { fontFamily: fonts.serif, fontSize: 28, lineHeight: 34 },
  heading: { fontFamily: fonts.serif, fontSize: 20, lineHeight: 26 },
  body: { fontFamily: fonts.sans, fontSize: 17, lineHeight: 24 },
  bodyStrong: { fontFamily: fonts.sansBold, fontSize: 17, lineHeight: 24 },
  secondary: { fontFamily: fonts.sans, fontSize: 15, lineHeight: 21 },
  secondaryStrong: { fontFamily: fonts.sansMedium, fontSize: 15, lineHeight: 21 },
  small: { fontFamily: fonts.sans, fontSize: 13, lineHeight: 18 },
} satisfies Record<string, TextStyle>;

export type TypeVariant = keyof typeof type;

// Spacing and shape tokens.
export const space = {
  side: 16, // left and right screen margin
  touch: 44, // minimum height of anything tappable
  radius: 6, // corner radius of buttons and inputs
  cardRadius: 14, // corner radius of cards
  cardPad: 14, // padding inside a card
  gap: 10, // space between cards
  rule: 1, // divider thickness in points
} as const;
