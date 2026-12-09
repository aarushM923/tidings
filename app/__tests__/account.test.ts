// Session storage, sign-in error messages and profile conversion.
import { authErrorMessage, NETWORK_MESSAGE } from '@/lib/authErrors';
import { chunkedStorage, type KeyValueStore } from '@/lib/chunkedStorage';
import { profilePatchToRow, type ProfileRow, reachOf, rowToProfile } from '@/lib/profileRow';

// A stand-in for secure storage that refuses values over 2,048 characters, like the real
// one warns about.
function fakeSecureStore() {
  const data = new Map<string, string>();
  const store: KeyValueStore = {
    getItem: async (k) => data.get(k) ?? null,
    setItem: async (k, v) => {
      if (v.length > 2048) throw new Error('value too large');
      data.set(k, v);
    },
    removeItem: async (k) => {
      data.delete(k);
    },
  };
  return { data, store };
}

describe('chunked session storage', () => {
  it('stores a 5,000-character session in 3 pieces and reads it back', async () => {
    const { data, store } = fakeSecureStore();
    const storage = chunkedStorage(store);
    const session = 'x'.repeat(4000) + 'y'.repeat(1000);
    await storage.setItem('sb-auth', session);
    // 5000 / 1800 = 2.8, so 3 pieces plus the count.
    expect(data.get('sb-auth')).toBe('3');
    expect(data.get('sb-auth.0')).toHaveLength(1800);
    expect(data.get('sb-auth.2')).toHaveLength(1400);
    expect(await storage.getItem('sb-auth')).toBe(session);
  });

  it('removes leftover pieces when the value gets shorter', async () => {
    const { data, store } = fakeSecureStore();
    const storage = chunkedStorage(store);
    await storage.setItem('k', 'a'.repeat(5000));
    await storage.setItem('k', 'short');
    expect(data.get('k')).toBe('1');
    expect(data.has('k.1')).toBe(false);
    expect(data.has('k.2')).toBe(false);
    expect(await storage.getItem('k')).toBe('short');
  });

  it('sign-out removes every piece', async () => {
    const { data, store } = fakeSecureStore();
    const storage = chunkedStorage(store);
    await storage.setItem('k', 'a'.repeat(4000));
    await storage.removeItem('k');
    expect(data.size).toBe(0);
    expect(await storage.getItem('k')).toBeNull();
  });

  it('a missing piece reads as no session', async () => {
    const { data, store } = fakeSecureStore();
    const storage = chunkedStorage(store);
    await storage.setItem('k', 'a'.repeat(4000));
    data.delete('k.1');
    expect(await storage.getItem('k')).toBeNull();
  });

  it('an empty value still takes one piece', async () => {
    const { store } = fakeSecureStore();
    const storage = chunkedStorage(store);
    await storage.setItem('k', '');
    expect(await storage.getItem('k')).toBe('');
  });
});

describe('sign-in error messages', () => {
  it('maps Supabase codes to plain sentences', () => {
    expect(authErrorMessage(null)).toBeNull();
    expect(authErrorMessage({ code: 'otp_disabled', status: 422 })).toBe(
      'No account uses that email. Go back and tap Get started.',
    );
    expect(authErrorMessage({ code: 'otp_expired', status: 403 })).toBe(
      'That code is wrong or has expired. Check it, or ask for a new one.',
    );
    expect(authErrorMessage({ code: 'over_email_send_rate_limit', status: 429 })).toBe(
      'Too many codes were asked for. Wait a minute and try again.',
    );
    expect(authErrorMessage({ status: 429 })).toBe('Too many tries. Wait a minute and try again.');
    expect(authErrorMessage({ name: 'AuthRetryableFetchError' })).toBe(NETWORK_MESSAGE);
    expect(authErrorMessage({ code: 'something_new', status: 500 })).toBe(
      'Something went wrong. Try again in a minute.',
    );
  });
});

describe('profile rows', () => {
  const row: ProfileRow = {
    name: 'Ana Lee',
    email: 'ana@example.com',
    phone: null,
    email_on: true,
    sms_on: false,
    push_on: true,
    instant_email_on: false,
    digest_on: true,
    weekly_on: false,
    briefing_on: false,
    sensitivity: 'fewer',
    quiet_start: '22:30:00',
    quiet_end: '06:00:00',
  };

  it('reads a database row', () => {
    expect(rowToProfile(row)).toEqual({
      name: 'Ana Lee',
      email: 'ana@example.com',
      phone: null,
      reach: 'email',
      pushOn: true,
      instantEmailOn: false,
      digestOn: true,
      weeklyOn: false,
      briefingOn: false,
      sensitivity: 'fewer',
      quietStart: '22:30',
      quietEnd: '06:00',
    });
  });

  it('turns the two switches into one choice', () => {
    expect(reachOf(true, false)).toBe('email');
    expect(reachOf(false, true)).toBe('text');
    expect(reachOf(true, true)).toBe('both');
    expect(reachOf(false, false)).toBe('email');
  });

  it('writes only the changed columns, and never email or phone', () => {
    expect(profilePatchToRow({ sensitivity: 'more' })).toEqual({ sensitivity: 'more' });
    expect(profilePatchToRow({ reach: 'both' })).toEqual({ email_on: true, sms_on: true });
    expect(profilePatchToRow({ reach: 'text' })).toEqual({ email_on: false, sms_on: true });
    expect(profilePatchToRow({ email: 'new@example.com', phone: '+14155550123' })).toEqual({});
    expect(profilePatchToRow({ quietStart: '23:00', pushOn: false })).toEqual({
      quiet_start: '23:00',
      push_on: false,
    });
  });
});
