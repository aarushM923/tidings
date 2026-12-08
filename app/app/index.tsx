// The app's first route. While the saved session is being read it shows nothing (the
// splash screen is still up); then signed-in users go to their watchlist and everyone else
// to the welcome screen.
import { Redirect } from 'expo-router';

import { useStore } from '@/state/store';

export default function Index() {
  const { auth } = useStore();
  if (auth === 'loading') return null;
  return <Redirect href={auth === 'signedIn' ? '/watchlist' : '/welcome'} />;
}
