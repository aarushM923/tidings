// twilio-inbound: replies people send to the Tidings number (SPEC 10.4).
//
// - STOP, STOPALL, UNSUBSCRIBE, CANCEL, END, QUIT: texts off.
// - START, UNSTOP, YES: texts back on (only for a number that was confirmed with a code).
// - HELP, INFO: a short help line with the support email.
// Each change is stored in `consents` (source sms_keyword) with the words the person sent.
//
// Twilio itself always answers STOP with its own reply and blocks further texts to that
// number, so this function sends no reply to STOP. Its own replies to START and HELP are
// turned off in the Twilio console (docs/GATES.md, H3) so people do not get two.
//
// Every request must carry Twilio's signature (X-Twilio-Signature); others are refused.
// Logs carry user ids only, never phone numbers.
import { createClient } from 'npm:@supabase/supabase-js@2';
import {
  helpText,
  keyword,
  SMS_CONSENT_VERSION,
  STARTED_TEXT,
  twiml,
  validTwilioRequest,
} from '../_shared/sms.ts';

const env = (name: string) => Deno.env.get(name) ?? '';

function xml(body: string, status = 200): Response {
  return new Response(body, { status, headers: { 'Content-Type': 'text/xml' } });
}

Deno.serve(async (req) => {
  if (req.method !== 'POST') return new Response('Use POST', { status: 405 });
  const form = await req.formData();
  const params: Record<string, string> = {};
  for (const [k, v] of form.entries()) params[k] = String(v);

  // Twilio signs the public address it was given, not the address inside Supabase.
  const publicUrl = `${env('SUPABASE_URL')}/functions/v1/twilio-inbound`;
  const ok = await validTwilioRequest(env('TWILIO_AUTH_TOKEN'), publicUrl, params, req.headers.get('X-Twilio-Signature'));
  if (!ok) return new Response('Bad signature', { status: 403 });

  const kind = keyword(params.Body ?? '');
  if (kind === 'other') return xml(twiml(null));
  if (kind === 'help') return xml(twiml(helpText(env('SUPPORT_EMAIL') || 'the email in the app')));

  const admin = createClient(env('SUPABASE_URL'), env('SUPABASE_SERVICE_ROLE_KEY'), {
    auth: { persistSession: false, autoRefreshToken: false },
  });
  // Every account with this number (normally one).
  const { data: people } = await admin
    .from('profiles')
    .select('id, phone_verified_at')
    .eq('phone', params.From ?? '');
  const on = kind === 'start';
  for (const p of people ?? []) {
    if (on && !p.phone_verified_at) continue; // texts need a confirmed number
    await admin.from('profiles').update({ sms_on: on }).eq('id', p.id);
    await admin.from('consents').insert({
      user_id: p.id,
      kind: 'sms',
      granted: on,
      text_version: SMS_CONSENT_VERSION,
      text_shown: (params.Body ?? '').slice(0, 160),
      source: 'sms_keyword',
    });
    console.log(`twilio-inbound: texts ${on ? 'on' : 'off'} for user ${p.id}`);
  }
  return xml(twiml(on ? STARTED_TEXT : null));
});
