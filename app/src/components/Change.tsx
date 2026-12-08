// A price change, the only place green and red appear. The sign is always printed so
// color is never the only signal (SPEC 12.3).
import { formatChangePct } from '@/lib/format';
import type { TypeVariant } from '@/theme';

import { Txt } from './Txt';

type Props = { fraction: number; variant?: TypeVariant; digits?: number };

export function Change({ fraction, variant = 'secondary', digits = 2 }: Props) {
  const text = formatChangePct(fraction, digits);
  // Use the rounded value so "+0.00%" is not colored.
  const rounded = Number((fraction * 100).toFixed(digits));
  const tone = rounded > 0 ? 'up' : rounded < 0 ? 'down' : 'muted';
  return (
    <Txt variant={variant} tone={tone} numeric>
      {text}
    </Txt>
  );
}
