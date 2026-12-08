// The exact consent wording for texts (SPEC 10.4). It is stored with its version and the
// time in the `consents` table when the user checks the box. Changing a single word means
// a new version, because the stored record must match what the user saw.
export const SMS_CONSENT_VERSION = 'sms-v1';
export const SMS_CONSENT_TEXT =
  'Text me alerts about stocks on my watchlist. Up to 2 texts a day. Msg and data rates may apply. ' +
  'Reply STOP to cancel, HELP for help.';
