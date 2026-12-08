// Usage logging into `app_events` (SPEC 7 and 13, Phase 6). The weekly metrics job counts
// these rows for signups, weekly active users, retention and the push open rate.
//
// Only the event name, the screen's subject (a ticker or an event id) and the time are kept.
// Never a name, email or phone. A failed log is ignored: it must never stop a screen.
import { backendConfigured, supabase } from './supabase';

export type AppEventName =
  | 'app_open'
  | 'view_company'
  | 'view_event'
  | 'view_idea'
  | 'notification_open'
  | 'email_click';

export function logEvent(name: AppEventName, props: Record<string, string> = {}): void {
  if (!backendConfigured) return;
  void Promise.resolve(supabase().from('app_events').insert({ name, props })).catch(() => undefined);
}

// One app_open per half hour is plenty to count weekly active users, and keeps the table
// small when someone flicks between apps.
export const OPEN_GAP_MS = 30 * 60 * 1000;

export function shouldLogOpen(lastLoggedAt: number | null, now: number): boolean {
  return lastLoggedAt === null || now - lastLoggedAt >= OPEN_GAP_MS;
}
