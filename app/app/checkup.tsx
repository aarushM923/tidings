// Check-up (SPEC 19.1): facts about the user's own holdings that stay true whatever the
// market does next. Total value with its "as of" time, up to 5 findings (biggest first),
// a table of every owned fund with its yearly cost, and the disclaimer. Opened from the
// "Check-up" link at the top of Watchlist. The numbers come from the checkup job.
import { router, useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { View } from 'react-native';

import { Button } from '@/components/Button';
import { Rule } from '@/components/Rule';
import { Screen } from '@/components/Screen';
import { Para, SectionHeading } from '@/components/Section';
import { Txt } from '@/components/Txt';
import {
  CHECKUP_DISCLAIMER,
  type CheckupResult,
  dollarsText,
  loadCheckup,
  loadShares,
  NOTHING_STANDS_OUT,
  otherNote,
  ratioText,
  TOO_FEW,
} from '@/lib/checkup';
import { formatDate, formatTime } from '@/lib/format';
import { space } from '@/theme';

type State = { loading: boolean; failed: boolean; owned: number; result: CheckupResult | null };

export default function Checkup() {
  const [state, setState] = useState<State>({ loading: true, failed: false, owned: 0, result: null });

  useFocusEffect(
    useCallback(() => {
      let active = true;
      Promise.all([loadShares(), loadCheckup()])
        .then(([shares, result]) => {
          if (active) setState({ loading: false, failed: false, owned: Object.keys(shares).length, result });
        })
        .catch(() => {
          if (active) setState((s) => ({ ...s, loading: false, failed: true }));
        });
      return () => {
        active = false;
      };
    }, []),
  );

  const { loading, failed, owned, result } = state;
  const now = new Date();
  let body: React.ReactNode;
  if (loading) body = <Para tone="muted">Loading.</Para>;
  else if (failed) body = <Para tone="muted">The check-up could not load. Check your connection and try again.</Para>;
  else if (owned < 2) body = <Para>{TOO_FEW}</Para>;
  else if (!result) {
    body = (
      <Para>Your check-up is worked out after each trading day&apos;s close. Look again after 5:30 PM New York time.</Para>
    );
  } else body = <Result result={result} now={now} />;

  return (
    <Screen hasHeader>
      <View style={{ paddingHorizontal: space.side, gap: 6, paddingBottom: 8 }}>
        <Txt variant="title" accessibilityRole="header">
          Check-up
        </Txt>
        <Txt variant="secondary" tone="muted">
          Facts about the shares you own: how much is in one company or sector, how much your funds overlap,
          and what your funds cost each year.
        </Txt>
      </View>
      {body}
      <Para variant="small" tone="muted">
        {CHECKUP_DISCLAIMER}
      </Para>
    </Screen>
  );
}

function Result({ result, now }: { result: CheckupResult; now: Date }) {
  const note = otherNote(result.otherPct);
  return (
    <View>
      <View style={{ paddingHorizontal: space.side, paddingTop: 12, gap: 2 }}>
        <Txt variant="small" tone="muted">
          Total value
        </Txt>
        <Txt variant="heading" numeric>
          {dollarsText(result.totalValue)}
        </Txt>
        <Txt variant="small" tone="muted">
          As of the close, {formatDate(result.computedAt, now)}, {formatTime(result.computedAt)} ET
        </Txt>
      </View>

      <SectionHeading>What stands out</SectionHeading>
      <Rule />
      {result.findings.length === 0 ? (
        <Para>{NOTHING_STANDS_OUT}</Para>
      ) : (
        result.findings.map((f, i) => (
          <View key={i}>
            <View style={{ paddingHorizontal: space.side, paddingVertical: 12, gap: 2 }}>
              <Txt variant="body">{f.sentence}</Txt>
              <View style={{ alignSelf: 'flex-start' }}>
                <Button kind="link" label="How this is worked out" onPress={() => router.push('/checkup-method')} />
              </View>
            </View>
            <Rule />
          </View>
        ))
      )}
      {note ? <Para variant="small" tone="muted">{note}</Para> : null}

      {result.funds.length > 0 ? (
        <>
          <SectionHeading note="Value times the fund's yearly expense ratio.">Your funds&apos; yearly cost</SectionHeading>
          <View style={{ paddingHorizontal: space.side, paddingBottom: 6, flexDirection: 'row' }}>
            <Txt variant="small" tone="muted" style={{ flex: 1 }}>
              Fund
            </Txt>
            <Txt variant="small" tone="muted" align="right" style={{ width: 84 }}>
              Value
            </Txt>
            <Txt variant="small" tone="muted" align="right" style={{ width: 110 }}>
              Cost a year
            </Txt>
          </View>
          <Rule />
          {result.funds.map((f) => (
            <View key={f.symbol}>
              <View style={{ paddingHorizontal: space.side, paddingVertical: 10, flexDirection: 'row', alignItems: 'center' }}>
                <Txt variant="secondaryStrong" style={{ flex: 1 }}>
                  {f.symbol}
                </Txt>
                <Txt variant="secondary" numeric align="right" style={{ width: 84 }}>
                  {dollarsText(f.value)}
                </Txt>
                <Txt variant="secondary" numeric align="right" tone={f.yearlyCost === null ? 'muted' : 'ink'} style={{ width: 110 }}>
                  {f.yearlyCost === null || f.expenseRatio === null
                    ? 'Cost not found'
                    : `${dollarsText(f.yearlyCost)} (${ratioText(f.expenseRatio)})`}
                </Txt>
              </View>
              <Rule />
            </View>
          ))}
          {result.fundHoldingsAsOf ? (
            <Para variant="small" tone="muted">
              Fund holdings as of {formatDate(result.fundHoldingsAsOf, now)}. Funds report them to the SEC 2 to 3 months
              late.
            </Para>
          ) : null}
        </>
      ) : null}
    </View>
  );
}
