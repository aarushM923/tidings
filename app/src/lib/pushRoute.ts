// Kept apart from push.ts so it can be tested without the native notifications module.

// The screen a notification's link opens, as a router path: tidings://event/abc -> /event/abc.
// Anything that is not one of the app's own links opens the Updates tab instead.
export function routeFor(url: unknown): string {
  if (typeof url !== 'string') return '/updates';
  const match = /^tidings:\/\/(event\/[0-9a-f-]{36}|company\/[A-Z][A-Z.-]{0,9}|updates|watchlist|settings|briefing)$/.exec(
    url,
  );
  return match ? `/${match[1]}` : '/updates';
}
