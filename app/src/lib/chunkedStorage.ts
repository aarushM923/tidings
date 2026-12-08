// Keeps the sign-in session in the phone's secure storage (Keychain on iPhone, Keystore on
// Android). Secure storage warns above about 2 KB per value, and a Supabase session is
// often bigger, so long values are split into numbered pieces:
//   key      -> "3"          (how many pieces)
//   key.0    -> first piece
//   key.1    -> second piece ...
// Supabase only needs getItem, setItem and removeItem, which is what this returns.

export type KeyValueStore = {
  getItem: (key: string) => Promise<string | null>;
  setItem: (key: string, value: string) => Promise<void>;
  removeItem: (key: string) => Promise<void>;
};

export const CHUNK_SIZE = 1800; // characters per piece, under the 2 KB limit

export function chunkedStorage(store: KeyValueStore, size = CHUNK_SIZE): KeyValueStore {
  const countOf = async (key: string) => Number((await store.getItem(key)) ?? '0') || 0;

  return {
    async getItem(key) {
      const count = await countOf(key);
      if (count === 0) return null;
      const pieces: string[] = [];
      for (let i = 0; i < count; i++) {
        const piece = await store.getItem(`${key}.${i}`);
        if (piece === null) return null; // a piece went missing: treat as signed out
        pieces.push(piece);
      }
      return pieces.join('');
    },

    async setItem(key, value) {
      const old = await countOf(key);
      const count = Math.max(1, Math.ceil(value.length / size));
      for (let i = 0; i < count; i++) {
        await store.setItem(`${key}.${i}`, value.slice(i * size, (i + 1) * size));
      }
      await store.setItem(key, String(count));
      // A shorter value needs fewer pieces: remove the leftovers.
      for (let i = count; i < old; i++) await store.removeItem(`${key}.${i}`);
    },

    async removeItem(key) {
      const count = await countOf(key);
      for (let i = 0; i < count; i++) await store.removeItem(`${key}.${i}`);
      await store.removeItem(key);
    },
  };
}
