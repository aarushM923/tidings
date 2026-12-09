// App-wide constants and feature flags.
// APP_NAME is the working name; change it here and in worker/tidings/config.py.
export const APP_NAME = 'Tidings';

// The Ideas tab stays in "Ideas start after review" mode until a securities lawyer has
// reviewed it (gate H10). The server also hides picks while this is false, so flipping it
// here alone is not enough to show ideas.
export const IDEAS_ENABLED = false;

// Texts stay off until Twilio approves the toll-free number (gate H3). While false, the
// Text choice is shown but marked "coming soon" (SPEC 10.4).
export const TEXTS_AVAILABLE = false;

// The portfolio check-up (SPEC 19) stays hidden until a securities lawyer has read it (gate
// H12). While false, only the user ids in settings.checkup_preview_users see it, and the
// server refuses shares from anyone else.
export const CHECKUP_ENABLED = false;

// The legal pages (SPEC 17), drafted in docs/legal/. GitHub shows them as web pages from the
// public repo. If they move to GitHub Pages or the project's own domain, change LEGAL_BASE.
const LEGAL_BASE = 'https://github.com/aarushM923/tidings/blob/main/docs/legal';
export const PRIVACY_URL = `${LEGAL_BASE}/privacy.md`;
export const TERMS_URL = `${LEGAL_BASE}/terms.md`;
export const SMS_TERMS_URL = `${LEGAL_BASE}/sms-terms.md`;

// The demo account for Apple's and Google's reviewers (SPEC 17), who cannot read an emailed
// code. For this one email the app sends no code and checks the 6 digits as the account's
// password. The owner sets them with worker/scripts/create_review_account.py and puts them
// in the store review notes only. The account holds sample choices, nothing private.
export const REVIEW_EMAIL = 'app-review@example.com';
