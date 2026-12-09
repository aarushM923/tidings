// Converts between a row of the profiles table (SPEC 7) and the Profile the screens use.
// Kept apart from the database calls so the conversion can be tested on its own.
import type { Profile, Reach } from '@/types';

export type ProfileRow = {
  name: string;
  email: string;
  phone: string | null;
  email_on: boolean;
  sms_on: boolean;
  push_on: boolean;
  instant_email_on: boolean;
  digest_on: boolean;
  weekly_on: boolean;
  briefing_on: boolean;
  sensitivity: Profile['sensitivity'];
  quiet_start: string; // Postgres time, "21:00:00"
  quiet_end: string;
};

export const PROFILE_COLUMNS =
  'name, email, phone, email_on, sms_on, push_on, instant_email_on, digest_on, weekly_on, briefing_on, sensitivity, quiet_start, quiet_end';

// Email only, text only, or both, from the two switches stored in the database.
export function reachOf(emailOn: boolean, smsOn: boolean): Reach {
  if (smsOn && emailOn) return 'both';
  if (smsOn) return 'text';
  return 'email';
}

export function rowToProfile(row: ProfileRow): Profile {
  return {
    name: row.name,
    email: row.email,
    phone: row.phone,
    reach: reachOf(row.email_on, row.sms_on),
    pushOn: row.push_on,
    instantEmailOn: row.instant_email_on,
    digestOn: row.digest_on,
    weeklyOn: row.weekly_on,
    briefingOn: row.briefing_on,
    sensitivity: row.sensitivity,
    quietStart: row.quiet_start.slice(0, 5), // "21:00:00" -> "21:00"
    quietEnd: row.quiet_end.slice(0, 5),
  };
}

// Only the columns the app may change (the database refuses the rest). Email and phone
// are changed through sign-in and the phone check, never here.
export function profilePatchToRow(patch: Partial<Profile>): Partial<ProfileRow> {
  const row: Partial<ProfileRow> = {};
  if (patch.name !== undefined) row.name = patch.name;
  if (patch.reach !== undefined) {
    row.email_on = patch.reach !== 'text';
    row.sms_on = patch.reach !== 'email';
  }
  if (patch.pushOn !== undefined) row.push_on = patch.pushOn;
  if (patch.instantEmailOn !== undefined) row.instant_email_on = patch.instantEmailOn;
  if (patch.digestOn !== undefined) row.digest_on = patch.digestOn;
  if (patch.weeklyOn !== undefined) row.weekly_on = patch.weeklyOn;
  if (patch.briefingOn !== undefined) row.briefing_on = patch.briefingOn;
  if (patch.sensitivity !== undefined) row.sensitivity = patch.sensitivity;
  if (patch.quietStart !== undefined) row.quiet_start = patch.quietStart;
  if (patch.quietEnd !== undefined) row.quiet_end = patch.quietEnd;
  return row;
}
