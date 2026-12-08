// A 1-point horizontal divider line. Rows are separated by these instead of cards.
import { View } from 'react-native';

import { space, useTheme } from '@/theme';

export function Rule({ inset = false }: { inset?: boolean }) {
  const colors = useTheme();
  return (
    <View
      style={{ height: space.rule, backgroundColor: colors.rule, marginLeft: inset ? space.side : 0 }}
    />
  );
}
