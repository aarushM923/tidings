// Development-only preview of the Ideas list. With an account it shows the latest dry run,
// which row-level security shows only to the user ids in settings.ideas_preview_users; in
// sample mode it shows sample data. In a store build it shows nothing but a note.
import { IdeasList } from '@/components/IdeasList';
import { IdeasState } from '@/components/IdeasState';
import { Screen } from '@/components/Screen';
import { Para } from '@/components/Section';
import { useIdeas } from '@/lib/ideasHooks';
import { backendConfigured } from '@/lib/supabase';

export default function IdeasPreview() {
  const { data, loading, failed } = useIdeas();
  if (!__DEV__) {
    return (
      <Screen hasHeader>
        <Para tone="muted">Ideas start after review.</Para>
      </Screen>
    );
  }
  const note = !backendConfigured
    ? 'Sample data for design review. These are not real ideas.'
    : data?.dryRun
      ? 'Dry run: only you can see these. Ideas stay off for everyone else.'
      : 'Published ideas.';
  return (
    <Screen hasHeader>
      <Para variant="small" tone="muted">
        {note}
      </Para>
      {data ? <IdeasList data={data} /> : <IdeasState loading={loading} failed={failed} />}
    </Screen>
  );
}
