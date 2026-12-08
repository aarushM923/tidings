-- Phase 8: publishing ideas (SPEC 11.5, 11.6).
--
-- A dry-run publication lets the owner check a month's ideas on his phone before Ideas is
-- turned on. Dry-run picks are visible only to the user ids listed in the settings row
-- `ideas_preview_users`; everyone else sees picks only once `ideas_enabled` is true, and
-- never dry-run ones.
alter table public.picks add column dry_run boolean not null default false;

insert into public.settings (key, value) values ('ideas_preview_users', '[]'::jsonb)
on conflict (key) do nothing;

create or replace function public.ideas_preview() returns boolean
language sql stable security definer set search_path = '' as $$
  select coalesce(
    (select value ? (select auth.uid())::text from public.settings where key = 'ideas_preview_users'),
    false
  )
$$;
revoke all on function public.ideas_preview() from public, anon;
grant execute on function public.ideas_preview() to authenticated;

drop policy "signed-in users read picks once ideas are enabled" on public.picks;
create policy "signed-in users read picks once ideas are enabled" on public.picks
  for select to authenticated
  using (((select public.ideas_enabled()) and not dry_run) or (select public.ideas_preview()));
