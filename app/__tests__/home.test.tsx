import { render, screen } from '@testing-library/react-native';

import Home from '../app/index';
import { APP_NAME, IDEAS_ENABLED } from '../src/config';

test('home screen shows the app name', async () => {
  await render(<Home />);
  expect(screen.getByText(APP_NAME)).toBeTruthy();
});

test('Ideas are off by default until legal review (gate H10)', () => {
  expect(IDEAS_ENABLED).toBe(false);
});
