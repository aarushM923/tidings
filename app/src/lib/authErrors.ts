// Turns Supabase sign-in errors into plain sentences for the code and email screens.
// The codes come from Supabase Auth (error_code in its answers).

type ErrorLike = { code?: string; status?: number; message?: string; name?: string } | null;

export const NETWORK_MESSAGE = 'Could not reach the server. Check your connection and try again.';

export function authErrorMessage(error: ErrorLike): string | null {
  if (!error) return null;
  switch (error.code) {
    case 'otp_disabled':
    case 'signup_disabled':
    case 'user_not_found':
      // "I already have an account" with an email that has none.
      return 'No account uses that email. Go back and tap Get started.';
    case 'otp_expired':
      return 'That code is wrong or has expired. Check it, or ask for a new one.';
    case 'over_email_send_rate_limit':
    case 'over_request_rate_limit':
      return 'Too many codes were asked for. Wait a minute and try again.';
    case 'email_address_invalid':
    case 'validation_failed':
      return 'That email address does not look right.';
  }
  if (error.status === 429) return 'Too many tries. Wait a minute and try again.';
  if (error.name === 'AuthRetryableFetchError' || error.message === 'Network request failed') {
    return NETWORK_MESSAGE;
  }
  return 'Something went wrong. Try again in a minute.';
}
