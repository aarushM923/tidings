// Where a tapped notification leads. Only the app's own links open a screen; anything
// else opens Updates.
import { routeFor } from '@/lib/pushRoute';

describe('routeFor', () => {
  it('opens the screen in the link', () => {
    expect(routeFor('tidings://event/00000000-0000-0000-0000-0000000000e1')).toBe(
      '/event/00000000-0000-0000-0000-0000000000e1',
    );
    expect(routeFor('tidings://updates')).toBe('/updates');
    expect(routeFor('tidings://company/BRK.B')).toBe('/company/BRK.B');
  });

  it('opens Updates for anything else', () => {
    expect(routeFor('https://example.com')).toBe('/updates');
    expect(routeFor('tidings://event/../../x')).toBe('/updates');
    expect(routeFor(undefined)).toBe('/updates');
    expect(routeFor(42)).toBe('/updates');
  });
});
