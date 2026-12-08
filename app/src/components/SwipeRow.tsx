// A row you can swipe left to reveal a "Remove" button (SPEC 12.2: swipe to remove).
// Built on React Native's own PanResponder so it needs no extra library.
import { type ReactNode, useState } from 'react';
import { Animated, PanResponder, Pressable, View } from 'react-native';

import { space, useTheme } from '@/theme';

import { Txt } from './Txt';

const ACTION_WIDTH = 96;

export function SwipeRow({ children, onRemove, label }: { children: ReactNode; onRemove: () => void; label: string }) {
  const colors = useTheme();
  // Created once per row. useState with a function runs it only on the first render.
  // `drag` is a plain object the gesture handlers update; it does not affect rendering.
  const [{ x, pan }] = useState(() => {
    const x = new Animated.Value(0);
    const drag = { open: false };

    const settle = (toOpen: boolean) => {
      drag.open = toOpen;
      Animated.spring(x, { toValue: toOpen ? -ACTION_WIDTH : 0, useNativeDriver: true, bounciness: 0 }).start();
    };

    const pan = PanResponder.create({
      // Only take over for clearly horizontal drags, so vertical scrolling still works.
      onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dx) > 12 && Math.abs(g.dx) > Math.abs(g.dy) * 1.5,
      onPanResponderMove: (_, g) => {
        const base = drag.open ? -ACTION_WIDTH : 0;
        x.setValue(Math.min(0, Math.max(-ACTION_WIDTH * 1.2, base + g.dx)));
      },
      onPanResponderRelease: (_, g) => {
        const base = drag.open ? -ACTION_WIDTH : 0;
        settle(base + g.dx < -ACTION_WIDTH / 2);
      },
      onPanResponderTerminate: () => settle(drag.open),
    });
    return { x, pan };
  });

  return (
    <View
      // Screen readers cannot swipe, so they get the same action from the actions menu.
      accessibilityActions={[{ name: 'remove', label: `Remove ${label}` }]}
      onAccessibilityAction={(e) => {
        if (e.nativeEvent.actionName === 'remove') onRemove();
      }}
    >
      <View style={{ position: 'absolute', top: 0, bottom: 0, right: 0, width: ACTION_WIDTH }}>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={`Remove ${label}`}
          onPress={onRemove}
          style={{ flex: 1, backgroundColor: colors.ink, borderRadius: space.cardRadius, alignItems: 'center', justifyContent: 'center' }}
        >
          <Txt variant="secondaryStrong" style={{ color: colors.paper }}>
            Remove
          </Txt>
        </Pressable>
      </View>
      <Animated.View
        style={{ transform: [{ translateX: x }], backgroundColor: colors.paper }}
        {...pan.panHandlers}
      >
        {children}
      </Animated.View>
    </View>
  );
}
