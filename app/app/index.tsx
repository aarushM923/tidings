// The app's first route. Until accounts exist (Phase 2) it always starts at onboarding.
// Phase 2 sends signed-in users straight to the watchlist instead.
import { Redirect } from 'expo-router';

export default function Index() {
  return <Redirect href="/welcome" />;
}
