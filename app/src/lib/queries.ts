// Every read and write the app makes to Supabase, in one place. Each function throws on a
// database error; sign-in functions instead return a sentence to show, or null when fine.
import { REVIEW_EMAIL } from '@/config';
import { authErrorMessage, NETWORK_MESSAGE } from './authErrors';
import { PROFILE_COLUMNS, profilePatchToRow, type ProfileRow, rowToProfile } from './profileRow';
import { supabase } from './supabase';

import type { Profile, Security } from '@/types';

// What search and the watchlist need to know about a stock.
export type Listing = Pick<Security, 'symbol' | 'name' | 'kind'>;

// --- sign in ------------------------------------------------------------------------------

// Emails a 6-digit code. New accounts are created only from "Get started" (createUser),
// and the name goes along so the database can fill in the profile (handle_new_user).
export const isReviewEmail = (email: string) => email.trim().toLowerCase() === REVIEW_EMAIL;

export async function sendCode(
  email: string,
  opts: { createUser: boolean; name?: string },
): Promise<string | null> {
  // The review account signs in with a password instead (see REVIEW_EMAIL).
  if (isReviewEmail(email)) return null;
  try {
    const { error } = await supabase().auth.signInWithOtp({
      email,
      options: {
        shouldCreateUser: opts.createUser,
        data: opts.name ? { name: opts.name } : undefined,
      },
    });
    return authErrorMessage(error);
  } catch {
    return NETWORK_MESSAGE;
  }
}

export async function verifyCode(email: string, code: string): Promise<string | null> {
  try {
    const { error } = isReviewEmail(email)
      ? await supabase().auth.signInWithPassword({ email: REVIEW_EMAIL, password: code })
      : await supabase().auth.verifyOtp({ email, token: code, type: 'email' });
    return authErrorMessage(error);
  } catch {
    return NETWORK_MESSAGE;
  }
}

// --- profile ------------------------------------------------------------------------------

export async function loadProfile(): Promise<Profile> {
  const { data, error } = await supabase()
    .from('profiles')
    .select(PROFILE_COLUMNS)
    .single<ProfileRow>();
  if (error) throw error;
  return rowToProfile(data);
}

export async function saveProfile(userId: string, patch: Partial<Profile>): Promise<void> {
  const row = profilePatchToRow(patch);
  if (Object.keys(row).length === 0) return;
  const { error } = await supabase().from('profiles').update(row).eq('id', userId);
  if (error) throw error;
}

// --- watchlist ----------------------------------------------------------------------------

type WatchRow = { symbol: string; securities: { name: string; kind: Listing['kind'] } | null };

// The user's stocks in the order they were added, with names from the securities table.
export async function loadWatchlist(): Promise<Listing[]> {
  const { data, error } = await supabase()
    .from('watchlist_items')
    .select('symbol, securities(name, kind)')
    .order('added_at')
    .returns<WatchRow[]>();
  if (error) throw error;
  return data.map((r) => ({
    symbol: r.symbol,
    name: r.securities?.name ?? r.symbol,
    kind: r.securities?.kind ?? 'stock',
  }));
}

/**
 * Asks the server to fill a stock nobody watched before: its year of prices, latest price,
 * analyst ratings and next earnings date right away, its SEC numbers and filings soon after.
 * Returns true when something was filled, so the screens know to load again. Best effort: if
 * it fails, the worker's next run fills the stock anyway, so errors are ignored.
 */
export async function requestCatchup(symbol: string): Promise<boolean> {
  try {
    const { data } = await supabase().functions.invoke<{ filled?: boolean }>('stock-added', { body: { symbol } });
    return data?.filled === true;
  } catch {
    return false; // ignored on purpose, see above
  }
}

export async function addToWatchlist(userId: string, symbol: string): Promise<void> {
  // Adding a stock that is already there is not an error (the tap may have been doubled).
  const { error } = await supabase()
    .from('watchlist_items')
    .upsert({ user_id: userId, symbol }, { onConflict: 'user_id,symbol', ignoreDuplicates: true });
  if (error) throw error;
}

export async function removeFromWatchlist(symbol: string): Promise<void> {
  const { error } = await supabase().from('watchlist_items').delete().eq('symbol', symbol);
  if (error) throw error;
}

// --- search -------------------------------------------------------------------------------

// Ticker or company name. The ranking (exact ticker first, then S&P 500 names) lives in the
// search_securities database function.
export async function searchListings(query: string): Promise<Listing[]> {
  const { data, error } = await supabase().rpc('search_securities', { q: query });
  if (error) throw error;
  // The function returns whole securities rows; keep the three fields the app uses.
  const rows = (data ?? []) as Listing[];
  return rows.map(({ symbol, name, kind }) => ({ symbol, name, kind }));
}

export async function listingsFor(symbols: string[]): Promise<Listing[]> {
  const { data, error } = await supabase()
    .from('securities')
    .select('symbol, name, kind')
    .in('symbol', symbols)
    .returns<Listing[]>();
  if (error) throw error;
  // Keep the order asked for.
  return symbols.flatMap((s) => data.filter((d) => d.symbol === s));
}

// --- account ------------------------------------------------------------------------------

// Deletes the account and every row tied to it, through the delete-account function
// (only the server may delete a user).
export async function deleteAccount(): Promise<void> {
  const { error } = await supabase().functions.invoke('delete-account', { method: 'POST' });
  if (error) throw error;
}

// --- phone number for texts (SPEC 10.4) -------------------------------------------------

// The function answers errors as {"error": "<a sentence for the user>"}; show that sentence.
async function functionError(error: unknown): Promise<Error> {
  const context = (error as { context?: Response }).context;
  if (context && typeof context.json === 'function') {
    const body = await context.json().catch(() => null);
    if (body && typeof body.error === 'string') return new Error(body.error);
  }
  return new Error(NETWORK_MESSAGE);
}

// Texts a 6-digit code to the number (Twilio Verify, through the verify-phone function).
export async function sendPhoneCode(phone: string): Promise<void> {
  const { error } = await supabase().functions.invoke('verify-phone', { body: { action: 'send', phone } });
  if (error) throw await functionError(error);
}

// Checks the code. A right code saves the number, turns texts on and stores the consent
// with the exact words the user agreed to.
export async function checkPhoneCode(
  phone: string,
  code: string,
  reach: 'text' | 'both',
  consent: { version: string; text: string },
): Promise<void> {
  const { error } = await supabase().functions.invoke('verify-phone', {
    body: { action: 'check', phone, code, reach, consent },
  });
  if (error) throw await functionError(error);
}

// --- Ask about a company (Phase 10) ------------------------------------------------------

export type AskReply = {
  outcome: 'answered' | 'declined' | 'no_answer' | 'limit' | 'budget';
  text: string;
  sources: { name: string; url: string | null }[];
  remaining: number;
};

// Sends one question to the ask function. The question is not stored anywhere.
export async function askQuestion(symbol: string, question: string): Promise<AskReply> {
  const { data, error } = await supabase().functions.invoke<AskReply>('ask', { body: { symbol, question } });
  if (error) throw await functionError(error);
  if (!data) throw new Error(NETWORK_MESSAGE);
  return data;
}
