// useTheme() returns the light or dark palette to match the phone's appearance setting.
import { useColorScheme } from 'react-native';

import { dark, light, type Palette } from './colors';

export { dark, light, type Palette } from './colors';
export { fonts, space, type, type TypeVariant } from './type';

export function useTheme(): Palette {
  return useColorScheme() === 'dark' ? dark : light;
}
