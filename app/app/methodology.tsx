// "How these are picked" (SPEC 11.1, 11.3, 11.6): the rules in plain English, the known
// weaknesses, the owner's holdings of current ideas, and the disclaimer.
import { View } from 'react-native';

import { Disclaimer } from '@/components/Disclaimer';
import { Rule } from '@/components/Rule';
import { Screen } from '@/components/Screen';
import { Para, Row, SectionHeading } from '@/components/Section';
import { Txt } from '@/components/Txt';
import { useOwnerHoldings } from '@/lib/ideasHooks';
import { space } from '@/theme';

const STEPS: { name: string; text: string }[] = [
  {
    name: 'Quality',
    text: 'Gross profit over the last 12 months divided by total assets. Companies that earn more from what they own score higher (Novy-Marx, 2013).',
  },
  {
    name: 'Value',
    text: 'Net income over the last 12 months divided by market value. Companies priced low for their profits score higher.',
  },
  {
    name: 'Momentum',
    text: 'The price change from 12 months ago to 1 month ago. Stocks that have risen steadily score higher (Jegadeesh and Titman, 1993).',
  },
];

export default function Methodology() {
  const { data: holdings } = useOwnerHoldings();
  return (
    <Screen hasHeader>
      <View style={{ paddingHorizontal: space.side, gap: 10 }}>
        <Txt variant="title" accessibilityRole="header">
          How these are picked
        </Txt>
        <Txt>
          Fixed rules choose the ideas. The rules were written down on Dec 5, 2026, before we looked
          at any results, and they do not change after seeing how picks do.
        </Txt>
      </View>

      <SectionHeading note="S&P 500 companies, except banks, insurers and real estate.">Three scores</SectionHeading>
      <Rule />
      {STEPS.map((s) => (
        <Row key={s.name}>
          <View style={{ gap: 2 }}>
            <Txt variant="secondaryStrong">{s.name}</Txt>
            <Txt variant="secondary">{s.text}</Txt>
          </View>
        </Row>
      ))}
      <Para variant="secondary">
        Each score is compared with every other company in the list, and the three are averaged. Only
        numbers a company had already filed with the SEC on the scoring date are used.
      </Para>

      <SectionHeading>The 10 ideas</SectionHeading>
      <Para variant="secondary">
        The 10 highest averages, with at most 2 from any one sector, published on the first Monday of
        each month at 6:00 AM New York time. Everyone sees the same 10. Nothing about you or your
        watchlist affects them.
      </Para>

      <SectionHeading>What to keep in mind</SectionHeading>
      <Para variant="secondary">
        The backtest uses today&apos;s S&amp;P 500 list for past years, so it leaves out companies that
        failed or left the index. That makes past results look better than they were. The scoreboard
        tracks real prices from the first publication on.
      </Para>

      <SectionHeading>The owner&apos;s holdings</SectionHeading>
      <Para variant="secondary">
        {holdings.length === 0
          ? 'The owner of this app holds none of the current ideas.'
          : `The owner of this app holds: ${holdings.join(', ')}.`}{' '}
        The owner does not trade an idea in the 3 trading days before or after it is published.
      </Para>
      <Disclaimer />
    </Screen>
  );
}
