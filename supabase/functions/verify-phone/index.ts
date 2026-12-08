// verify-phone: confirms a phone number with a 6-digit text code before any alert text is
// sent (SPEC 10.4), using Twilio Verify. Called by the signed-in app.
//
//   {"action": "send", "phone": "+14155550123"}
//   {"action": "check", "phone": "+14155550123", "code": "123456", "reach": "text" | "both",
//    "consent": {"version": "sms-v1", "text": "<the exact words the user checked>"}}
//
// A right code saves the number, marks it confirmed, turns texts on, and stores the consent
// with the exact wording and the time. Then the first text confirms the opt-in and repeats
// the STOP and HELP line. That text is only really sent when SMS_LIVE is "true" (after gate
// H3); before that it is logged.
//
// Logs carry the user id only, never the phone number.
import { createClient } from 'npm:@supabase/supabase-js@2';
import {
  isUsPhone,
  SMS_CONSENT_TEXT,
  SMS_CONSENT_VERSION,
  WELCOME_TEXT,
} from '../_shared/sms.ts';

const CORS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
  'Access-Control-Allow-Methods': 'POST, OPTIONS',
};

function reply(body: Record<string, unknown>, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...CORS, 'Content-Type': 'application/json' },
  });
}

const env = (name: string) => Deno.env.get(name) ?? '';

// One form POST to Twilio with the account's basic auth.
async function twilio(url: string, form: Record<string, string>): Promise<Response> {
  return fetch(url, {
    method: 'POST',
    headers: {
      Authorization: `Basic ${btoa(`${env('TWILIO_ACCOUNT_SID')}:${env('TWILIO_AUTH_TOKEN')}`)}`,
      'Content-Type': 'application/x-www-form-urlencoded',
    },
    body: new URLSearchParams(form),
  });
}

Deno.serve(async (req) => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: CORS });
  if (req.method !== 'POST') return reply({ error: 'Use POST' }, 405);
  const service = env('TWILIO_VERIFY_SERVICE_SID');
  if (!service || !env('TWILIO_ACCOUNT_SID') || !env('TWILIO_AUTH_TOKEN')) {
    return reply({ error: 'Texts are not available yet.' }, 503);
  }

  const admin = createClient(env('SUPABASE_URL'), env('SUPABASE_SERVICE_ROLE_KEY'), {
    auth: { persistSession: false, autoRefreshToken: false },
  });
  const token = (req.headers.get('Authorization') ?? '').replace(/^Bearer\s+/i, '');
  const { data: who } = await admin.auth.getUser(token);
  if (!who.user) return reply({ error: 'Not signed in' }, 401);
  const userId = who.user.id;

  const body = await req.json().catch(() => ({}));
  if (!isUsPhone(body.phone)) return reply({ error: 'Enter a US mobile number.' }, 400);
  const verify = `https://verify.twilio.com/v2/Services/${service}`;

  if (body.action === 'send') {
    const res = await twilio(`${verify}/Verifications`, { To: body.phone, Channel: 'sms' });
    if (!res.ok) {
      console.error(`verify-phone send failed for user ${userId}: HTTP ${res.status}`);
      return reply({ error: 'We could not send a code to that number. Check it and try again.' }, 502);
    }
    return reply({ sent: true });
  }

  if (body.action !== 'check') return reply({ error: 'Unknown action' }, 400);
  if (body.consent?.version !== SMS_CONSENT_VERSION || body.consent?.text !== SMS_CONSENT_TEXT) {
    return reply({ error: 'Check the box to agree to texts first.' }, 400);
  }
  if (!/^\d{6}$/.test(String(body.code ?? ''))) return reply({ error: 'Enter the 6-digit code.' }, 400);
  const res = await twilio(`${verify}/VerificationCheck`, { To: body.phone, Code: String(body.code) });
  const check = res.ok ? await res.json() : null;
  if (check?.status !== 'approved') {
    return reply({ error: 'That code is not right, or it has expired. Ask for a new one.' }, 400);
  }

  const now = new Date().toISOString();
  const { error: profileError } = await admin
    .from('profiles')
    .update({ phone: body.phone, phone_verified_at: now, sms_on: true, email_on: body.reach !== 'text' })
    .eq('id', userId);
  const { error: consentError } = await admin.from('consents').insert({
    user_id: userId,
    kind: 'sms',
    granted: true,
    text_version: SMS_CONSENT_VERSION,
    text_shown: SMS_CONSENT_TEXT,
    at: now,
    source: 'app',
  });
  if (profileError || consentError) {
    console.error(`verify-phone save failed for user ${userId}`);
    return reply({ error: 'Something went wrong. Try again.' }, 500);
  }

  if (env('SMS_LIVE') === 'true' && env('TWILIO_FROM_NUMBER')) {
    const url = `https://api.twilio.com/2010-04-01/Accounts/${env('TWILIO_ACCOUNT_SID')}/Messages.json`;
    const sent = await twilio(url, { To: body.phone, From: env('TWILIO_FROM_NUMBER'), Body: WELCOME_TEXT });
    if (!sent.ok) console.error(`verify-phone welcome text failed for user ${userId}: HTTP ${sent.status}`);
  } else {
    console.log(`verify-phone: welcome text for user ${userId} not sent (SMS_LIVE is off)`);
  }
  console.log(`verify-phone: user ${userId} confirmed a number and turned texts on`);
  return reply({ verified: true });
});
