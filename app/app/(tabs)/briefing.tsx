// Briefing (owner's request, 2026-12-09): the morning briefing written at 9:00 New York
// time on trading days. What happened to your stocks since the last close, earnings today,
// yesterday's closes, the market, and earnings in the next 7 days. Reloads each time the
// tab comes into view.
import { router, useFocusEffect } from "expo-router";
import { useCallback, useState } from "react";
import { Pressable, View } from "react-native";

import { ChangeBadge } from "@/components/ChangeBadge";
import { Rule } from "@/components/Rule";
import { Screen } from "@/components/Screen";
import { Para, SectionHeading } from "@/components/Section";
import { Txt } from "@/components/Txt";
import {
  type Briefing,
  type BriefingClose,
  type BriefingEarnings,
  briefingLoadError,
  loadBriefing,
  nextBriefingNote,
  shortDay,
} from "@/lib/briefing";
import { formatDateline, formatPrice, formatTime } from "@/lib/format";
import { useNow } from "@/state/market";
import { useStore } from "@/state/store";
import { space, useTheme } from "@/theme";

type State = {
  loading: boolean;
  failed: string | null;
  briefing: Briefing | null;
};

export default function BriefingTab() {
  const { watchlist } = useStore();
  const now = useNow();
  const [state, setState] = useState<State>({
    loading: true,
    failed: null,
    briefing: null,
  });

  useFocusEffect(
    useCallback(() => {
      let active = true;
      loadBriefing()
        .then(
          (briefing) =>
            active && setState({ loading: false, failed: null, briefing }),
        )
        .catch(
          (err: unknown) =>
            active &&
            setState((s) => ({
              ...s,
              loading: false,
              failed: briefingLoadError(err),
            })),
        );
      return () => {
        active = false;
      };
    }, []),
  );

  const { loading, failed, briefing } = state;
  const dateline = briefing
    ? `${formatDateline(briefing.asOf)}, ${formatTime(briefing.asOf)}`
    : formatDateline(now);
  let empty: string | null = null;
  if (watchlist.length === 0)
    empty = "Add stocks to your watchlist to get a morning briefing.";
  else if (loading) empty = "Loading the briefing.";
  else if (failed) empty = failed;
  else if (!briefing)
    empty =
      "Your first briefing arrives at 9:00 AM New York time on the next trading day.";

  return (
    <Screen title="Morning briefing" dateline={dateline}>
      {empty || !briefing ? (
        <Para tone="muted">{empty}</Para>
      ) : (
        <Body briefing={briefing} note={nextBriefingNote(briefing, now)} />
      )}
    </Screen>
  );
}

function Body({ briefing, note }: { briefing: Briefing; note: string | null }) {
  return (
    <View>
      <View style={{ paddingHorizontal: space.side, paddingTop: 8, gap: 6 }}>
        <Txt variant="heading">{briefing.headline}</Txt>
        {note ? (
          <Txt variant="small" tone="muted">
            {note}
          </Txt>
        ) : null}
      </View>

      <SectionHeading
        note={`From ${formatTime(briefing.since)} ${formatDateline(briefing.since)} to ${formatTime(briefing.asOf)}.`}
      >
        Since the close
      </SectionHeading>
      <Rule />
      {briefing.overnight.length === 0 ? (
        <Para tone="muted">Nothing new for your stocks since the close.</Para>
      ) : (
        briefing.overnight.map((e) => (
          <EventRow
            key={e.eventId}
            symbol={e.symbol}
            line={e.line}
            eventId={e.eventId}
          />
        ))
      )}

      {briefing.earningsToday.length > 0 ? (
        <>
          <SectionHeading>Earnings today</SectionHeading>
          <Rule />
          {briefing.earningsToday.map((e) => (
            <EarningsRow key={e.symbol} e={e} showDay={false} />
          ))}
        </>
      ) : null}

      <SectionHeading note="Last close and the day's change, biggest move first.">
        Your stocks
      </SectionHeading>
      <Rule />
      {briefing.stocks.map((c) => (
        <CloseRow key={c.symbol} c={c} />
      ))}

      <SectionHeading>Market</SectionHeading>
      <Rule />
      {briefing.market.map((c) => (
        <CloseRow key={c.symbol} c={c} />
      ))}

      {briefing.earningsAhead.length > 0 ? (
        <>
          <SectionHeading>Earnings in the next 7 days</SectionHeading>
          <Rule />
          {briefing.earningsAhead.map((e) => (
            <EarningsRow key={`${e.symbol}${e.date}`} e={e} showDay />
          ))}
        </>
      ) : null}
    </View>
  );
}

function EventRow({
  symbol,
  line,
  eventId,
}: {
  symbol: string;
  line: string;
  eventId: string;
}) {
  const colors = useTheme();
  return (
    <View>
      <Pressable
        accessibilityRole="link"
        accessibilityLabel={`${symbol}: ${line}`}
        onPress={() =>
          router.push({ pathname: "/event/[id]", params: { id: eventId } })
        }
        style={({ pressed }) => ({
          paddingHorizontal: space.side,
          paddingVertical: 12,
          gap: 2,
          backgroundColor: pressed ? colors.rule : "transparent",
        })}
      >
        <Txt variant="secondaryStrong">{symbol}</Txt>
        <Txt>{line}</Txt>
      </Pressable>
      <Rule />
    </View>
  );
}

function EarningsRow({
  e,
  showDay,
}: {
  e: BriefingEarnings;
  showDay: boolean;
}) {
  const when = [showDay ? shortDay(e.date) : "", e.when]
    .filter(Boolean)
    .join(", ");
  return (
    <View>
      <View
        style={{
          paddingHorizontal: space.side,
          paddingVertical: 12,
          flexDirection: "row",
          gap: 12,
        }}
      >
        <Txt variant="secondaryStrong" style={{ width: 64 }}>
          {e.symbol}
        </Txt>
        <View style={{ flex: 1 }}>
          <Txt variant="secondary">{e.name || e.symbol}</Txt>
          {when ? (
            <Txt variant="small" tone="muted">
              {when.charAt(0).toUpperCase() + when.slice(1)}
            </Txt>
          ) : null}
        </View>
      </View>
      <Rule />
    </View>
  );
}

function CloseRow({ c }: { c: BriefingClose }) {
  return (
    <View>
      <Pressable
        accessibilityRole="link"
        accessibilityLabel={`${c.symbol}, ${c.name}`}
        onPress={() =>
          router.push({
            pathname: "/company/[symbol]",
            params: { symbol: c.symbol },
          })
        }
        style={{
          paddingHorizontal: space.side,
          paddingVertical: 10,
          flexDirection: "row",
          alignItems: "center",
          gap: 12,
        }}
      >
        <View style={{ flex: 1 }}>
          <Txt variant="secondaryStrong">{c.symbol}</Txt>
          <Txt variant="small" tone="muted" numberOfLines={1}>
            {c.name}
          </Txt>
        </View>
        <Txt variant="secondary" numeric>
          {c.close === null ? "No close yet" : formatPrice(c.close)}
        </Txt>
        {c.change === null ? null : <ChangeBadge fraction={c.change} />}
      </Pressable>
      <Rule />
    </View>
  );
}
