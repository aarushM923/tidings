// Ask about a company (Phase 10). The answer comes from the ask function and uses only what
// Tidings has stored about the company, with links to the sources it used. Questions about
// buying, selling or where the price is going get the recent facts instead.
import { useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { Linking, View } from 'react-native';

import { Button } from '@/components/Button';
import { Rule } from '@/components/Rule';
import { Screen } from '@/components/Screen';
import { Para, SectionHeading } from '@/components/Section';
import { TextField } from '@/components/TextField';
import { Txt } from '@/components/Txt';
import { askQuestion, type AskReply } from '@/lib/queries';
import { useStore } from '@/state/store';
import { space } from '@/theme';

const MAX_CHARS = 300; // the function's limit

export default function Ask() {
  const { symbol = '' } = useLocalSearchParams<{ symbol: string }>();
  const { remote, nameFor } = useStore();
  const [question, setQuestion] = useState('');
  const [reply, setReply] = useState<AskReply | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const name = nameFor(symbol) ?? symbol;

  async function send() {
    if (!question.trim() || busy) return;
    setBusy(true);
    setError('');
    try {
      setReply(await askQuestion(symbol, question.trim()));
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong. Try again.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen hasHeader>
      <View style={{ paddingHorizontal: space.side, gap: 6, paddingBottom: 16 }}>
        <Txt variant="title" accessibilityRole="header">
          Ask about {name}
        </Txt>
        <Txt variant="secondary" tone="muted">
          Answers use only what Tidings has stored about {symbol}: recent updates, filings and SEC
          numbers, with links to each source. 20 questions a day. Answers describe what happened
          and are not advice.
        </Txt>
      </View>
      {!remote ? (
        <Para tone="muted">Questions need an account. Sample mode has no stored data to ask about.</Para>
      ) : (
        <View style={{ paddingHorizontal: space.side, gap: 12 }}>
          <TextField
            label="Your question"
            placeholder="What did the last filing say?"
            value={question}
            onChangeText={(t) => setQuestion(t.slice(0, MAX_CHARS))}
            multiline
            returnKeyType="send"
            onSubmitEditing={send}
            hint={`${question.length} of ${MAX_CHARS} characters`}
          />
          <Button label={busy ? 'Asking' : 'Ask'} onPress={send} disabled={busy || !question.trim()} />
          {error ? (
            <Txt variant="secondary" tone="down" accessibilityLiveRegion="polite">
              {error}
            </Txt>
          ) : null}
        </View>
      )}
      {reply ? (
        <View accessibilityLiveRegion="polite">
          <SectionHeading>Answer</SectionHeading>
          <View style={{ paddingHorizontal: space.side, gap: 8 }}>
            {reply.text.split('\n').map((line, i) => (
              <Txt key={i} variant="body">
                {line}
              </Txt>
            ))}
          </View>
          {reply.sources.length > 0 ? (
            <>
              <SectionHeading>Sources</SectionHeading>
              <Rule />
              {reply.sources.map((s, i) => (
                <View key={i} style={{ paddingHorizontal: space.side }}>
                  {s.url ? (
                    <Button kind="link" label={s.name} onPress={() => Linking.openURL(s.url!)} />
                  ) : (
                    <Txt variant="secondary" style={{ paddingVertical: 10 }}>
                      {s.name}
                    </Txt>
                  )}
                </View>
              ))}
            </>
          ) : null}
          <Para variant="small" tone="muted">
            {reply.remaining === 1 ? '1 question left today.' : `${reply.remaining} questions left today.`}
          </Para>
        </View>
      ) : null}
    </Screen>
  );
}
