// Development-only preview of the Ideas list with sample data, for the design review
// (gate H6). In a store build it shows nothing but a note.
import { IdeasList } from '@/components/IdeasList';
import { Para } from '@/components/Section';
import { Screen } from '@/components/Screen';

export default function IdeasPreview() {
  if (!__DEV__) {
    return (
      <Screen hasHeader>
        <Para tone="muted">Ideas start after review.</Para>
      </Screen>
    );
  }
  return (
    <Screen hasHeader>
      <Para variant="small" tone="muted">
        Sample data for design review. These are not real ideas.
      </Para>
      <IdeasList />
    </Screen>
  );
}
