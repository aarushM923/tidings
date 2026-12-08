// What an Ideas screen shows while its data loads, when it fails, or when there is nothing.
import { Para } from './Section';

export function IdeasState({ loading, failed }: { loading: boolean; failed: boolean }) {
  return (
    <Para tone="muted">
      {loading
        ? 'Loading.'
        : failed
          ? 'Ideas could not load. Check your connection and try again.'
          : 'No ideas have been published yet. They come out on the first Monday of each month.'}
    </Para>
  );
}
