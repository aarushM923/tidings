// The app_open throttle (src/lib/analytics.ts).
import { OPEN_GAP_MS, shouldLogOpen } from '../src/lib/analytics';

describe('app_open throttle', () => {
  it('logs the first open, then at most once per half hour', () => {
    expect(OPEN_GAP_MS).toBe(30 * 60 * 1000);
    expect(shouldLogOpen(null, 0)).toBe(true);
    expect(shouldLogOpen(0, 1_799_999)).toBe(false);
    expect(shouldLogOpen(0, 1_800_000)).toBe(true);
  });
});
