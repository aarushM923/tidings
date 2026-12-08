// App-wide flags that must hold until their gates are passed.
import { APP_NAME, IDEAS_ENABLED, TEXTS_AVAILABLE } from '../src/config';

test('the app name lives in one constant', () => {
  expect(APP_NAME).toBe('Tidings');
});

test('Ideas are off by default until legal review (gate H10)', () => {
  expect(IDEAS_ENABLED).toBe(false);
});

test('texts are off until the toll-free number is approved (gate H3)', () => {
  expect(TEXTS_AVAILABLE).toBe(false);
});
