// Shared frame for onboarding steps: "Step 2 of 5", a serif title, an optional line of
// explanation, the step's content, and the primary button pinned at the bottom.
import type { ReactNode } from 'react';
import { View } from 'react-native';

import { space } from '@/theme';

import { Screen } from './Screen';
import { Txt } from './Txt';

export const STEP_COUNT = 5;

type Props = { step: number; title: string; intro?: string; footer: ReactNode; children?: ReactNode };

export function Step({ step, title, intro, footer, children }: Props) {
  return (
    <Screen hasHeader footer={footer}>
      <View style={{ paddingHorizontal: space.side, paddingTop: 4, gap: 8 }}>
        <Txt variant="small" tone="muted">
          Step {step} of {STEP_COUNT}
        </Txt>
        <Txt variant="title" accessibilityRole="header">
          {title}
        </Txt>
        {intro ? <Txt tone="muted">{intro}</Txt> : null}
      </View>
      <View style={{ paddingTop: 24 }}>{children}</View>
    </Screen>
  );
}
