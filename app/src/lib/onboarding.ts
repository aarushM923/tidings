// Small rules for the onboarding steps, kept out of the screens so they can be tested.

// Below this many stocks the updates are too sparse to be useful (SPEC 12.1).
export const MIN_USEFUL = 3;

// The add-stocks button: it can always be tapped (the step can be skipped), but until 3
// stocks are added it says why more help.
export function stocksButtonLabel(count: number): string {
  return count < MIN_USEFUL ? 'Add at least 3 to get useful updates' : `Continue with ${count} stocks`;
}
