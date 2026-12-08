// Text-message rules shared by the verify-phone and twilio-inbound functions (SPEC 10.4).
// Pure functions using only the Web Crypto API, so the app's test runner can test them.

// The exact consent wording (version sms-v1). Must match app/src/lib/consent.ts word for
// word: the stored record has to be what the user saw.
export const SMS_CONSENT_VERSION = 'sms-v1';
export const SMS_CONSENT_TEXT =
  'Text me alerts about stocks on my watchlist. Up to 2 texts a day. Msg and data rates may apply. ' +
  'Reply STOP to cancel, HELP for help.';

// The first text after a number is confirmed: confirms the opt-in and repeats STOP and HELP.
export const WELCOME_TEXT =
  'Tidings: You will get alerts about stocks on your watchlist, up to 2 texts a day. ' +
  'Msg and data rates may apply. Reply STOP to cancel, HELP for help.';

export function helpText(supportEmail: string): string {
  return `Tidings: alerts about stocks on your watchlist, up to 2 a day. Help: ${supportEmail}. Reply STOP to cancel.`;
}

export const STOPPED_TEXT = 'Tidings: You will get no more texts. Reply START to turn them back on.';
export const STARTED_TEXT = 'Tidings: Texts are back on, up to 2 a day. Reply STOP to cancel, HELP for help.';

// Carrier-standard keywords. Matching is on the whole message, ignoring case, spaces and a
// trailing full stop, so "Stop." works but "please stop sending" is not taken as STOP.
const STOP_WORDS = ['STOP', 'STOPALL', 'UNSUBSCRIBE', 'CANCEL', 'END', 'QUIT'];
const START_WORDS = ['START', 'UNSTOP', 'YES'];
const HELP_WORDS = ['HELP', 'INFO'];

export type Keyword = 'stop' | 'start' | 'help' | 'other';

export function keyword(body: string): Keyword {
  const word = body.trim().replace(/[.!]+$/, '').toUpperCase();
  if (STOP_WORDS.includes(word)) return 'stop';
  if (START_WORDS.includes(word)) return 'start';
  if (HELP_WORDS.includes(word)) return 'help';
  return 'other';
}

// A US mobile number in E.164 form, like +14155550123. Texts are US-only for now.
export function isUsPhone(value: unknown): value is string {
  return typeof value === 'string' && /^\+1[2-9]\d{2}[2-9]\d{6}$/.test(value);
}

// Twilio signs each webhook: base64 HMAC-SHA1, keyed with the auth token, of the full URL
// followed by every POST field name and value, sorted by name.
// https://www.twilio.com/docs/usage/webhooks/webhooks-security
export async function twilioSignature(
  authToken: string,
  url: string,
  params: Record<string, string>,
): Promise<string> {
  const data = url + Object.keys(params).sort().map((k) => k + params[k]).join('');
  const key = await crypto.subtle.importKey(
    'raw',
    new TextEncoder().encode(authToken),
    { name: 'HMAC', hash: 'SHA-1' },
    false,
    ['sign'],
  );
  const mac = await crypto.subtle.sign('HMAC', key, new TextEncoder().encode(data));
  return btoa(String.fromCharCode(...new Uint8Array(mac)));
}

export async function validTwilioRequest(
  authToken: string,
  url: string,
  params: Record<string, string>,
  signature: string | null,
): Promise<boolean> {
  if (!signature || !authToken) return false;
  const expected = await twilioSignature(authToken, url, params);
  if (expected.length !== signature.length) return false;
  let diff = 0;
  for (let i = 0; i < expected.length; i++) diff |= expected.charCodeAt(i) ^ signature.charCodeAt(i);
  return diff === 0;
}

// The TwiML answer: one reply text, or none.
export function twiml(reply: string | null): string {
  const escaped = (reply ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  return reply
    ? `<?xml version="1.0" encoding="UTF-8"?><Response><Message>${escaped}</Message></Response>`
    : '<?xml version="1.0" encoding="UTF-8"?><Response></Response>';
}
