// Text-message rules used by the verify-phone and twilio-inbound functions
// (supabase/functions/_shared/sms.ts). Expected values were made by hand with Python.
import {
  helpText,
  isUsPhone,
  keyword,
  SMS_CONSENT_TEXT,
  SMS_CONSENT_VERSION,
  STARTED_TEXT,
  STOPPED_TEXT,
  twiml,
  validTwilioRequest,
  WELCOME_TEXT,
} from '../../supabase/functions/_shared/sms';
import { SMS_CONSENT_TEXT as APP_TEXT, SMS_CONSENT_VERSION as APP_VERSION } from '../src/lib/consent';

describe('keywords', () => {
  it.each(['STOP', 'stop', ' Stop. ', 'STOPALL', 'UNSUBSCRIBE', 'CANCEL', 'END', 'QUIT'])('%s stops texts', (w) => {
    expect(keyword(w)).toBe('stop');
  });
  it.each(['START', 'unstop', 'Yes'])('%s starts texts', (w) => {
    expect(keyword(w)).toBe('start');
  });
  it.each(['HELP', 'help', 'INFO'])('%s asks for help', (w) => {
    expect(keyword(w)).toBe('help');
  });
  it.each(['please stop sending', 'thanks', '', 'STOP IT'])('"%s" is not a keyword', (w) => {
    expect(keyword(w)).toBe('other');
  });
});

describe('texts', () => {
  it('the server consent wording matches what the app shows', () => {
    expect(SMS_CONSENT_TEXT).toBe(APP_TEXT);
    expect(SMS_CONSENT_VERSION).toBe(APP_VERSION);
  });

  it('every reply fits one 160-character segment and names the app', () => {
    for (const t of [WELCOME_TEXT, STOPPED_TEXT, STARTED_TEXT, helpText('help@tidings-updates.com')]) {
      expect(t.length).toBeLessThanOrEqual(160);
      expect(t.startsWith('Tidings:')).toBe(true);
    }
    expect(WELCOME_TEXT).toContain('Reply STOP to cancel, HELP for help.');
  });

  it('accepts only US mobile numbers in E.164 form', () => {
    expect(isUsPhone('+14155550123')).toBe(true);
    expect(isUsPhone('4155550123')).toBe(false);
    expect(isUsPhone('+441234567890')).toBe(false);
    expect(isUsPhone('+10155550123')).toBe(false); // area codes never start with 0 or 1
  });

  it('builds TwiML with the reply escaped', () => {
    expect(twiml(null)).toBe('<?xml version="1.0" encoding="UTF-8"?><Response></Response>');
    expect(twiml('A & B')).toContain('<Message>A &amp; B</Message>');
  });
});

describe('Twilio signatures', () => {
  const url = 'https://example.supabase.co/functions/v1/twilio-inbound';
  const params = { Body: 'STOP', From: '+14155550123', To: '+18554634568', MessageSid: 'SM1' };
  // base64(HMAC-SHA1("token123", url + "BodySTOPFrom+14155550123MessageSidSM1To+18554634568")).
  const good = '5+OgF1leSFgGlj6lGqEbgOIH6Zw=';

  it('accepts a request Twilio signed', async () => {
    expect(await validTwilioRequest('token123', url, params, good)).toBe(true);
  });

  it('refuses a changed message, another URL, another token or no signature', async () => {
    expect(await validTwilioRequest('token123', url, { ...params, Body: 'START' }, good)).toBe(false);
    expect(await validTwilioRequest('token123', `${url}?x=1`, params, good)).toBe(false);
    expect(await validTwilioRequest('other', url, params, good)).toBe(false);
    expect(await validTwilioRequest('token123', url, params, null)).toBe(false);
  });
});
