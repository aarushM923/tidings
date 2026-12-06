// App-wide constants and feature flags.
// APP_NAME is the working name; change it here and in worker/tidings/config.py.
export const APP_NAME = 'Tidings';

// The Ideas tab stays in "Ideas start after review" mode until a securities lawyer has
// reviewed it (gate H10). The server also hides picks while this is false, so flipping it
// here alone is not enough to show ideas.
export const IDEAS_ENABLED = false;
