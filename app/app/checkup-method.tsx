// How the check-up is worked out (SPEC 19.2), in plain words. Linked from every finding.
import { Screen } from '@/components/Screen';
import { Para, SectionHeading } from '@/components/Section';
import { CHECKUP_DISCLAIMER } from '@/lib/checkup';

export default function CheckupMethod() {
  return (
    <Screen hasHeader>
      <SectionHeading>Value and share of your money</SectionHeading>
      <Para variant="secondary">
        Each holding&apos;s value is the shares you entered times the latest closing price Tidings has stored. Its share
        of your money is that value divided by the value of everything you entered.
      </Para>

      <SectionHeading>Looking inside your funds</SectionHeading>
      <Para variant="secondary">
        Funds report what they hold to the SEC every quarter, about 2 to 3 months late. Tidings uses the latest report
        of each fund you own. If a fund is 30% of your money and 10% of that fund is NVIDIA, that is 3% of your money in
        NVIDIA, added to any NVIDIA shares you own directly. Cash, bonds and positions Tidings cannot match to a company
        count as Other.
      </Para>

      <SectionHeading>The four checks</SectionHeading>
      <Para variant="secondary">
        One company: shown when a company is 20% or more of your money, counting shares you own and what your funds
        hold.
      </Para>
      <Para variant="secondary">
        One sector: shown when a sector is 40% or more of your money, next to that sector&apos;s share of the S&amp;P 500,
        worked out from the holdings of SPY, a fund that tracks the index.
      </Para>
      <Para variant="secondary">
        Fund overlap: for two funds you own, add up, for every company both hold, the smaller of its two weights. Shown
        at 50% or more. Two funds that hold exactly the same companies at the same weights overlap 100%.
      </Para>
      <Para variant="secondary">
        Fund costs: a fund&apos;s yearly cost is its value times its expense ratio, from the fund&apos;s prospectus.
        Shown when the ratio is 0.50% or more. Every fund&apos;s cost is in the table either way.
      </Para>

      <SectionHeading>Order</SectionHeading>
      <Para variant="secondary">
        Findings are listed by how far past their line they are. At most 5 are shown. The check-up is worked out after
        each trading day&apos;s close. It does not look at prices ahead, what you paid, or taxes.
      </Para>
      <Para variant="small" tone="muted">
        {CHECKUP_DISCLAIMER}
      </Para>
    </Screen>
  );
}
