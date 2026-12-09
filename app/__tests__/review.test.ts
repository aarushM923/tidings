// The store reviewers' demo account (SPEC 17): only this exact email skips the emailed code.
import { isReviewEmail } from '../src/lib/queries';

test.each([
  ['app-review@example.com', true],
  [' App-Review@Example.com ', true],
  ['app-review@example.co', false],
  ['someone@gmail.com', false],
])('%s is the review account: %p', (email, expected) => expect(isReviewEmail(email)).toBe(expected));
