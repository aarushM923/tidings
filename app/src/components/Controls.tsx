// Form controls: an on/off switch row, a checkbox with its full label, and a radio list.
import { Pressable, Switch, View } from 'react-native';

import { space, useTheme } from '@/theme';

import { Rule } from './Rule';
import { Txt } from './Txt';

// A setting with a platform switch on the right. The "on" color is ink, because green is
// reserved for price changes and the accent for links and the primary button.
export function SwitchRow({ label, note, value, onChange }: {
  label: string;
  note?: string;
  value: boolean;
  onChange: (v: boolean) => void;
}) {
  const colors = useTheme();
  return (
    <View>
      <View
        style={{
          minHeight: space.touch,
          paddingHorizontal: space.side,
          paddingVertical: 10,
          flexDirection: 'row',
          alignItems: 'center',
          gap: 12,
        }}
      >
        <View style={{ flex: 1, gap: 2 }}>
          <Txt>{label}</Txt>
          {note ? (
            <Txt variant="small" tone="muted">
              {note}
            </Txt>
          ) : null}
        </View>
        <Switch
          accessibilityLabel={label}
          value={value}
          onValueChange={onChange}
          trackColor={{ true: colors.ink, false: colors.rule }}
          thumbColor={colors.paper}
          ios_backgroundColor={colors.rule}
          // Web preview only: react-native-web paints the "on" knob teal unless told otherwise.
          {...({ activeThumbColor: colors.paper } as object)}
        />
      </View>
      <Rule />
    </View>
  );
}

// A square checkbox. The whole label is part of the tap target. Starts unchecked.
export function Checkbox({ label, checked, onChange }: {
  label: string;
  checked: boolean;
  onChange: (v: boolean) => void;
}) {
  const colors = useTheme();
  return (
    <Pressable
      accessibilityRole="checkbox"
      accessibilityState={{ checked }}
      accessibilityLabel={label}
      onPress={() => onChange(!checked)}
      style={{ flexDirection: 'row', gap: 12, alignItems: 'flex-start', minHeight: space.touch, paddingVertical: 4 }}
    >
      <View
        style={{
          width: 24,
          height: 24,
          marginTop: 1,
          borderRadius: space.radius,
          borderWidth: 1.5,
          borderColor: colors.ink,
          backgroundColor: checked ? colors.ink : 'transparent',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        {/* A check drawn with two borders, so there is no icon outside the tab bar. */}
        {checked ? (
          <View
            style={{
              width: 7,
              height: 12,
              marginTop: -2,
              borderRightWidth: 2,
              borderBottomWidth: 2,
              borderColor: colors.paper,
              transform: [{ rotate: '45deg' }],
            }}
          />
        ) : null}
      </View>
      <Txt variant="secondary" style={{ flex: 1 }}>
        {label}
      </Txt>
    </Pressable>
  );
}

// A list of choices where one is picked, each a full-width row with a round marker.
export function RadioList<T extends string>({ options, value, onChange, accessibilityLabel }: {
  // disabled: shown but cannot be picked yet (for example texts before they launch).
  options: readonly { value: T; label: string; note?: string; disabled?: boolean }[];
  value: T | null;
  onChange: (v: T) => void;
  accessibilityLabel: string;
}) {
  const colors = useTheme();
  return (
    <View accessibilityRole="radiogroup" accessibilityLabel={accessibilityLabel}>
      <Rule />
      {options.map((o) => {
        const selected = o.value === value;
        return (
          <View key={o.value}>
            <Pressable
              accessibilityRole="radio"
              accessibilityState={{ selected, disabled: o.disabled === true }}
              accessibilityLabel={o.label}
              disabled={o.disabled}
              onPress={() => onChange(o.value)}
              style={({ pressed }) => ({
                minHeight: 56,
                paddingHorizontal: space.side,
                paddingVertical: 12,
                flexDirection: 'row',
                alignItems: 'center',
                gap: 14,
                backgroundColor: pressed ? colors.rule : 'transparent',
              })}
            >
              <View
                style={{
                  width: 22,
                  height: 22,
                  borderRadius: 11,
                  borderWidth: 1.5,
                  borderColor: colors.ink,
                  alignItems: 'center',
                  justifyContent: 'center',
                }}
              >
                {selected ? (
                  <View style={{ width: 12, height: 12, borderRadius: 6, backgroundColor: colors.ink }} />
                ) : null}
              </View>
              <View style={{ flex: 1, gap: 2 }}>
                <Txt variant={selected ? 'bodyStrong' : 'body'} tone={o.disabled ? 'muted' : 'ink'}>
                  {o.label}
                </Txt>
                {o.note ? (
                  <Txt variant="small" tone="muted">
                    {o.note}
                  </Txt>
                ) : null}
              </View>
            </Pressable>
            <Rule />
          </View>
        );
      })}
    </View>
  );
}
