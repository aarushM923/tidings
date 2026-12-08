// "Shares you own (optional)" for one stock or fund (SPEC 19.1). Blank means watched, not
// owned. Saved when the field loses focus or the user presses done. Shown only to people
// who can see the check-up (see src/lib/checkup.ts). The stored value can arrive after the
// first render, so callers give it key={`${symbol}:${initial}`} to start fresh when it does.
import { useState } from 'react';

import { parseShares, saveShares } from '@/lib/checkup';

import { TextField } from './TextField';

type Props = { symbol: string; initial: number | undefined; compact?: boolean };

export function SharesField({ symbol, initial, compact }: Props) {
  const [text, setText] = useState(initial === undefined ? '' : String(initial));
  const [saved, setSaved] = useState<number | null>(initial ?? null);
  const [note, setNote] = useState('');

  async function save() {
    const n = parseShares(text);
    if (n === undefined) {
      setNote('Enter a number of shares, like 12 or 3.5.');
      return;
    }
    if (n === saved) return;
    try {
      await saveShares(symbol, n);
      setSaved(n);
      setNote(n === null ? 'Saved as watched, not owned.' : 'Saved.');
    } catch (e) {
      setNote(e instanceof Error && e.message ? e.message : 'Could not save. Try again.');
    }
  }

  return (
    <TextField
      label={compact ? `Shares of ${symbol} you own (optional)` : 'Shares you own (optional)'}
      hint={note || 'Leave blank if you only watch it. Used only for your check-up.'}
      value={text}
      onChangeText={(t) => {
        setText(t);
        setNote('');
      }}
      onBlur={save}
      onSubmitEditing={save}
      keyboardType="decimal-pad"
      returnKeyType="done"
      placeholder="0"
    />
  );
}
