// Checks shared by the delivery Edge Functions (SPEC 10.3). Pure functions that use only
// the Web Crypto API, so the app's test runner (Node) can test them as well as Deno.

// Which profile switch each unsubscribe link turns off.
export const UNSUBSCRIBE_KINDS = {
  instant: 'instant_email_on',
  digest: 'digest_on',
  weekly: 'weekly_on',
  all: 'email_on',
} as const;
export type UnsubscribeKind = keyof typeof UNSUBSCRIBE_KINDS;

// The words for each kind, used in the reply after unsubscribing.
export const KIND_WORDS: Record<UnsubscribeKind, string> = {
  instant: 'instant alert emails',
  digest: 'daily digest emails',
  weekly: 'weekly summary emails',
  all: 'any emails',
};

export function isKind(value: string | null): value is UnsubscribeKind {
  return value !== null && Object.hasOwn(UNSUBSCRIBE_KINDS, value);
}

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;

export function isUserId(value: string | null): value is string {
  return value !== null && UUID.test(value);
}

function hex(bytes: ArrayBuffer): string {
  return [...new Uint8Array(bytes)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

async function hmac(key: Uint8Array<ArrayBuffer>, message: string): Promise<ArrayBuffer> {
  const k = await crypto.subtle.importKey('raw', key, { name: 'HMAC', hash: 'SHA-256' }, false, [
    'sign',
  ]);
  return crypto.subtle.sign('HMAC', k, new TextEncoder().encode(message));
}

// HMAC-SHA256 of "userId:kind", first 32 hex characters. The worker makes the same value
// (worker/tidings/delivery/messages.py, sign), and both tests pin the same example.
export async function sign(secret: string, userId: string, kind: string): Promise<string> {
  const mac = await hmac(new TextEncoder().encode(secret), `${userId}:${kind}`);
  return hex(mac).slice(0, 32);
}

// Compares two strings in time that does not depend on where they differ, so the
// signature cannot be guessed one character at a time.
export function sameText(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

export async function validSignature(
  secret: string,
  userId: string,
  kind: string,
  signature: string | null,
): Promise<boolean> {
  if (!signature) return false;
  return sameText(await sign(secret, userId, kind), signature);
}

// The app screens an email link may open. Anything else is refused, so the function can
// never be used to send someone to another website.
const APP_PATHS = [
  /^event\/[0-9a-f-]{36}$/,
  /^company\/[A-Z][A-Z.-]{0,9}$/,
  /^(updates|watchlist|settings|ideas)$/,
];

export function appPath(to: string | null): string | null {
  if (!to) return null;
  return APP_PATHS.some((re) => re.test(to)) ? to : null;
}

// ---------------------------------------------------------------------------------------
// Resend webhooks are signed the Svix way: base64 HMAC-SHA256 of "id.timestamp.body" with
// the secret after its "whsec_" prefix (base64-decoded). The header can hold several
// signatures, "v1,<sig> v1,<sig>". Messages older or newer than 5 minutes are refused.
// ---------------------------------------------------------------------------------------
const TOLERANCE_SECONDS = 5 * 60;

function fromBase64(text: string): Uint8Array<ArrayBuffer> {
  const raw = atob(text);
  return Uint8Array.from(raw, (c) => c.charCodeAt(0));
}

function toBase64(bytes: ArrayBuffer): string {
  return btoa(String.fromCharCode(...new Uint8Array(bytes)));
}

export async function svixSignature(
  secret: string,
  id: string,
  timestamp: string,
  body: string,
): Promise<string> {
  const key = fromBase64(secret.replace(/^whsec_/, ''));
  return toBase64(await hmac(key, `${id}.${timestamp}.${body}`));
}

export async function verifyWebhook(
  secret: string,
  headers: { id: string | null; timestamp: string | null; signature: string | null },
  body: string,
  nowSeconds: number,
): Promise<boolean> {
  const { id, timestamp, signature } = headers;
  if (!id || !timestamp || !signature) return false;
  const sent = Number(timestamp);
  if (!Number.isFinite(sent) || Math.abs(nowSeconds - sent) > TOLERANCE_SECONDS) return false;
  const expected = await svixSignature(secret, id, timestamp, body);
  return signature
    .split(' ')
    .map((part) => part.split(',')[1] ?? '')
    .some((sig) => sameText(sig, expected));
}

// What a Resend event means for the deliveries table and the profile.
export type WebhookAction =
  | { kind: 'opened' | 'clicked' | 'delivered'; emailId: string }
  | { kind: 'bounced' | 'complained'; emailId: string; stopEmail: boolean }
  | { kind: 'ignore' };

type ResendEvent = {
  type?: string;
  data?: { email_id?: string; bounce?: { type?: string } };
};

export function webhookAction(event: ResendEvent): WebhookAction {
  const emailId = event.data?.email_id;
  if (!emailId) return { kind: 'ignore' };
  switch (event.type) {
    case 'email.delivered':
      return { kind: 'delivered', emailId };
    case 'email.opened':
      return { kind: 'opened', emailId };
    case 'email.clicked':
      return { kind: 'clicked', emailId };
    case 'email.bounced':
      // Only a hard (permanent) bounce turns email off (SPEC 10.3). A full inbox is
      // a soft bounce and the next email may arrive.
      return { kind: 'bounced', emailId, stopEmail: event.data?.bounce?.type === 'Permanent' };
    case 'email.complained':
      // Marked as spam: stop emailing them (docs/DECISIONS.md, Phase 4).
      return { kind: 'complained', emailId, stopEmail: true };
    default:
      return { kind: 'ignore' };
  }
}
