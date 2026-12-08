// The checks the delivery Edge Functions rely on (supabase/functions/_shared/delivery.ts).
// Expected values were made by hand with openssl and Python, not by this code.
import {
  appPath,
  isKind,
  isUserId,
  sign,
  validSignature,
  verifyWebhook,
  webhookAction,
} from '../../supabase/functions/_shared/delivery';

describe('unsubscribe signatures', () => {
  it('match the worker', async () => {
    // printf 'u1:digest' | openssl dgst -sha256 -hmac secret, first 32 characters.
    // worker/tests/unit/test_senders.py pins the same value.
    expect(await sign('secret', 'u1', 'digest')).toBe('c9ccc82dd36bbe144336d9267a7f74e7');
  });

  it('refuse a link made for someone else or another kind', async () => {
    const s = await sign('secret', 'u1', 'digest');
    expect(await validSignature('secret', 'u1', 'digest', s)).toBe(true);
    expect(await validSignature('secret', 'u2', 'digest', s)).toBe(false);
    expect(await validSignature('secret', 'u1', 'all', s)).toBe(false);
    expect(await validSignature('secret', 'u1', 'digest', null)).toBe(false);
  });

  it('accept only known kinds and real user ids', () => {
    expect(isKind('weekly')).toBe(true);
    expect(isKind('toString')).toBe(false);
    expect(isUserId('00000000-0000-0000-0000-0000000000a1')).toBe(true);
    expect(isUserId("1' or 1=1")).toBe(false);
  });
});

describe('email links', () => {
  it('open only app screens, never a website', () => {
    expect(appPath('event/00000000-0000-0000-0000-0000000000e1')).toBe(
      'event/00000000-0000-0000-0000-0000000000e1',
    );
    expect(appPath('updates')).toBe('updates');
    expect(appPath('company/BRK.B')).toBe('company/BRK.B');
    expect(appPath('//evil.example.com')).toBeNull();
    expect(appPath('https://evil.example.com')).toBeNull();
    expect(appPath('updates/../x')).toBeNull();
    expect(appPath(null)).toBeNull();
  });
});

describe('Resend webhooks', () => {
  const secret = 'whsec_dGVzdHNlY3JldA=='; // base64 of "testsecret"
  const body = '{"type":"email.opened"}';
  // base64(HMAC-SHA256("testsecret", "msg_1.1765300000.<body>")), made with Python.
  const good = 'hJM9K+gki67vEto6d9tb56eYTdCY06MoiW2xSQJ3wIU=';
  const headers = { id: 'msg_1', timestamp: '1765300000', signature: `v1,${good}` };

  it('accept a signed message', async () => {
    expect(await verifyWebhook(secret, headers, body, 1765300000)).toBe(true);
    const two = { ...headers, signature: `v1,wrong= v1,${good}` };
    expect(await verifyWebhook(secret, two, body, 1765300100)).toBe(true);
  });

  it('refuse a changed body, a wrong signature or an old message', async () => {
    expect(await verifyWebhook(secret, headers, '{"type":"email.bounced"}', 1765300000)).toBe(false);
    expect(await verifyWebhook(secret, { ...headers, signature: 'v1,abc' }, body, 1765300000)).toBe(
      false,
    );
    expect(await verifyWebhook(secret, headers, body, 1765300000 + 301)).toBe(false);
    expect(await verifyWebhook(secret, { ...headers, id: null }, body, 1765300000)).toBe(false);
  });

  it('turn email off only for a hard bounce or a complaint', () => {
    const bounce = (type: string) =>
      webhookAction({ type: 'email.bounced', data: { email_id: 'e1', bounce: { type } } });
    expect(bounce('Permanent')).toEqual({ kind: 'bounced', emailId: 'e1', stopEmail: true });
    expect(bounce('Transient')).toEqual({ kind: 'bounced', emailId: 'e1', stopEmail: false });
    expect(webhookAction({ type: 'email.complained', data: { email_id: 'e1' } })).toEqual({
      kind: 'complained',
      emailId: 'e1',
      stopEmail: true,
    });
    expect(webhookAction({ type: 'email.opened', data: { email_id: 'e1' } })).toEqual({
      kind: 'opened',
      emailId: 'e1',
    });
    expect(webhookAction({ type: 'email.sent', data: { email_id: 'e1' } })).toEqual({
      kind: 'ignore',
    });
    expect(webhookAction({ type: 'email.opened' })).toEqual({ kind: 'ignore' });
  });
});
