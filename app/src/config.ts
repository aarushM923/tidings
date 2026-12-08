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
