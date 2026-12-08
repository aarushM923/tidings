// The one Supabase client the app uses. It holds only the public anon key; row-level
// security in the database decides what each signed-in user can read and write.
//
// The URL and key come from app/.env (EXPO_PUBLIC_ values are built into the app; nothing
// else from .env is). Without them, or with EXPO_PUBLIC_SAMPLE_DATA=1, the app runs on the
// sample data in src/fake/, which is how the tests and the design screenshots run.
import 'react-native-url-polyfill/auto';

import { createClient, type SupabaseClient } from '@supabase/supabase-js';
import * as SecureStore from 'expo-secure-store';
import { AppState, Platform } from 'react-native';

import { chunkedStorage } from './chunkedStorage';

// Expo replaces these two lines with the values at build time, so they must be written out
// in full (process.env[name] would not work).
const url = process.env.EXPO_PUBLIC_SUPABASE_URL ?? '';
const anonKey = process.env.EXPO_PUBLIC_SUPABASE_ANON_KEY ?? '';

const sampleData = process.env.EXPO_PUBLIC_SAMPLE_DATA === '1';

export const backendConfigured = url.length > 0 && anonKey.length > 0 && !sampleData;

let client: SupabaseClient | null = null;

export function supabase(): SupabaseClient {
  if (!backendConfigured) {
    throw new Error('EXPO_PUBLIC_SUPABASE_URL and EXPO_PUBLIC_SUPABASE_ANON_KEY are not set');
  }
  if (client) return client;

  client = createClient(url, anonKey, {
    auth: {
      // On a phone: secure storage. On the web preview: the browser's localStorage.
      storage:
        Platform.OS === 'web'
          ? undefined
          : chunkedStorage({
              getItem: (k) => SecureStore.getItemAsync(k),
              setItem: (k, v) => SecureStore.setItemAsync(k, v),
              removeItem: (k) => SecureStore.deleteItemAsync(k),
            }),
      persistSession: true,
      autoRefreshToken: true,
      detectSessionInUrl: false, // sign-in is by code, never by a link
    },
  });

  // Refresh the session only while the app is on screen, as Supabase recommends for
  // mobile apps.
  if (Platform.OS !== 'web') {
    AppState.addEventListener('change', (state) => {
      if (state === 'active') client?.auth.startAutoRefresh();
      else client?.auth.stopAutoRefresh();
    });
  }
  return client;
}
