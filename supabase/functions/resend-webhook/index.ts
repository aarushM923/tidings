// resend-webhook: Resend reports what happened to each email (SPEC 10.3). Delivered,
// opened and clicked are recorded on the matching deliveries row. A hard bounce or a spam
// complaint marks the row failed and turns the user's email off.
//
// Every request must carry Resend's signature (RESEND_WEBHOOK_SECRET); others are refused.
// Public in the sense that Resend is not signed in; the signature is the check.
import { createClient } from 'npm:@supabase/supabase-js@2';
import { verifyWebhook, webhookAction } from '../_shared/delivery.ts';

function reply(status: number, body: string): Response {
  return new Response(body, { status, headers: { 'Content-Type': 'text/plain' } });
}

Deno.serve(async (req) => {
  if (req.method !== 'POST') return reply(405, 'Use POST');
  const secret = Deno.env.get('RESEND_WEBHOOK_SECRET') ?? '';
  const body = await req.text();
  const ok =
    secret !== '' &&
    (await verifyWebhook(
      secret,
      {
        id: req.headers.get('svix-id'),
        timestamp: req.headers.get('svix-timestamp'),
        signature: req.headers.get('svix-signature'),
      },
      body,
      Math.floor(Date.now() / 1000),
    ));
  if (!ok) return reply(401, 'Bad signature');

  const action = webhookAction(JSON.parse(body));
  if (action.kind === 'ignore' || action.kind === 'delivered') return reply(200, 'ok');

  const admin = createClient(
    Deno.env.get('SUPABASE_URL') ?? '',
    Deno.env.get('SUPABASE_SERVICE_ROLE_KEY') ?? '',
    { auth: { persistSession: false, autoRefreshToken: false } },
  );
  const now = new Date().toISOString();
  const rows = admin.from('deliveries');
  if (action.kind === 'opened') {
    await rows.update({ opened_at: now }).eq('provider_id', action.emailId).is('opened_at', null);
  } else if (action.kind === 'clicked') {
    await rows.update({ clicked_at: now }).eq('provider_id', action.emailId).is('clicked_at', null);
  } else {
    const { data } = await rows
      .update({ status: 'failed', error: action.kind })
      .eq('provider_id', action.emailId)
      .select('user_id');
    if (action.stopEmail) {
      for (const userId of new Set((data ?? []).map((r) => r.user_id as string))) {
        await admin.from('profiles').update({ email_on: false }).eq('id', userId);
        console.log(`resend-webhook: email turned off for user ${userId} (${action.kind})`);
      }
    }
  }
  return reply(200, 'ok');
});
