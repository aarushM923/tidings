// unsubscribe: the "Unsubscribe" link in every email, and the one-click unsubscribe that
// mail apps send as a POST (RFC 8058, the List-Unsubscribe-Post header) (SPEC 10.3).
//
// The link carries the user id, which kind of email (instant, digest, weekly or all) and a
// signature made with UNSUBSCRIBE_SIGNING_SECRET, so nobody can unsubscribe someone else.
// It turns off one switch in the user's profile and says so in plain text. (Supabase serves
// pages on its own domain as plain text, so there is no HTML page.)
//
// Public: the person clicking is not signed in. Logs carry the user id only.
import { createClient } from 'npm:@supabase/supabase-js@2';
import {
  isKind,
  isUserId,
  KIND_WORDS,
  UNSUBSCRIBE_KINDS,
  validSignature,
} from '../_shared/delivery.ts';

function text(body: string, status = 200): Response {
  return new Response(body, { status, headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
}

Deno.serve(async (req) => {
  if (req.method !== 'GET' && req.method !== 'POST') return text('Use the link in the email.', 405);
  const params = new URL(req.url).searchParams;
  const userId = params.get('u');
  const kind = params.get('k');
  const secret = Deno.env.get('UNSUBSCRIBE_SIGNING_SECRET') ?? '';
  if (!secret) {
    console.error('unsubscribe: UNSUBSCRIBE_SIGNING_SECRET is not set');
    return text('Something went wrong. Turn emails off in the app under Settings.', 500);
  }
  if (!isUserId(userId) || !isKind(kind) || !(await validSignature(secret, userId, kind, params.get('s')))) {
    return text('This unsubscribe link is not valid. Turn emails off in the app under Settings.', 400);
  }

  const admin = createClient(
    Deno.env.get('SUPABASE_URL') ?? '',
    Deno.env.get('SUPABASE_SERVICE_ROLE_KEY') ?? '',
    { auth: { persistSession: false, autoRefreshToken: false } },
  );
  const { error } = await admin
    .from('profiles')
    .update({ [UNSUBSCRIBE_KINDS[kind]]: false })
    .eq('id', userId);
  if (error) {
    console.error(`unsubscribe failed for user ${userId}: ${error.message}`);
    return text('Something went wrong. Turn emails off in the app under Settings.', 500);
  }
  // Kept for the unsubscribe rate in reports/metrics.md. A failure here is only logged: the
  // person is unsubscribed either way.
  const { error: recordError } = await admin.from('consents').insert({
    user_id: userId,
    kind: 'email',
    granted: false,
    text_version: `unsubscribe-${kind}`,
    text_shown: `Unsubscribe from ${KIND_WORDS[kind]}`,
    source: 'unsubscribe_link',
  });
  if (recordError) console.error(`unsubscribe: could not record it for user ${userId}`);
  console.log(`unsubscribe: user ${userId} turned off ${kind}`);
  return text(
    `You will no longer get ${KIND_WORDS[kind]} from Tidings. ` +
      'To change this, open the app and go to Settings.',
  );
});
