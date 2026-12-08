// delete-account: deletes the signed-in user and everything tied to them (SPEC 12.2,
// Settings > Delete account).
//
// Only the server can delete a user, so the app calls this function with its session
// token. The function checks the token, then deletes the user with the service-role key.
// Every table that holds the user's data references auth.users with "on delete cascade",
// so profile, consents, watchlist, push tokens, deliveries, alert state and app events go
// with it (supabase/tests/010_rls_test.sql checks that nothing is left).
//
// The service-role key is provided by Supabase inside the function and never reaches the
// app. Logs carry the user id only, never an email or phone number.
import { createClient } from 'npm:@supabase/supabase-js@2';

// The web preview calls from another origin, so the browser asks first (CORS).
const CORS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
  'Access-Control-Allow-Methods': 'POST, OPTIONS',
};

function reply(body: Record<string, unknown>, status: number): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...CORS, 'Content-Type': 'application/json' },
  });
}

Deno.serve(async (req) => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: CORS });
  if (req.method !== 'POST') return reply({ error: 'Use POST' }, 405);

  const token = (req.headers.get('Authorization') ?? '').replace(/^Bearer\s+/i, '');
  if (!token) return reply({ error: 'Not signed in' }, 401);

  const admin = createClient(
    Deno.env.get('SUPABASE_URL') ?? '',
    Deno.env.get('SUPABASE_SERVICE_ROLE_KEY') ?? '',
    { auth: { persistSession: false, autoRefreshToken: false } },
  );

  // Who is asking? getUser checks the token with Supabase Auth.
  const { data, error } = await admin.auth.getUser(token);
  if (error || !data.user) return reply({ error: 'Not signed in' }, 401);

  const { error: deleteError } = await admin.auth.admin.deleteUser(data.user.id);
  if (deleteError) {
    console.error(`delete-account failed for user ${data.user.id}: ${deleteError.message}`);
    return reply({ error: 'Could not delete the account' }, 500);
  }
  console.log(`delete-account: deleted user ${data.user.id}`);
  return reply({ deleted: true }, 200);
});
