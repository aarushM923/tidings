// Phase 0 placeholder: a blank screen that proves the app builds and opens.
// The real screens arrive in Phase 1 (design system) and Phase 2 (accounts).
import { StyleSheet, Text, View } from 'react-native';

import { APP_NAME } from '@/config';

export default function Home() {
  return (
    <View style={styles.screen}>
      <Text style={styles.title}>{APP_NAME}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: '#FAF8F3' },
  title: { fontSize: 28, color: '#1B1B1A' },
});
