-- The morning briefing (owner's request, 2026-12-09): at 9:00 New York time on trading days
-- the worker writes each user's briefing (what happened to their stocks since the last
-- close, earnings today and this week, yesterday's closes) and sends one notification that
-- it is ready. The app's Briefing tab shows the latest one.

-- Whether the 9:00 notification goes out. The briefing itself is always in the tab.
alter table public.profiles add column briefing_on boolean not null default true;
grant update (briefing_on) on public.profiles to authenticated;

-- The 9:00 notification is recorded in deliveries like the digest and weekly summary.
alter table public.deliveries drop constraint deliveries_bundle_check;
alter table public.deliveries add constraint deliveries_bundle_check
  check (bundle in ('digest', 'weekly', 'merged_alert', 'ideas', 'briefing'));

-- One briefing per user per trading day. `content` is built by worker/tidings/briefing.py
-- from stored data only; the app renders it and never writes it. Kept 30 days.
create table public.briefings (
  user_id uuid not null references auth.users (id) on delete cascade,
  briefing_date date not null, -- the New York trading day it is for
  created_at timestamptz not null default now(),
  headline text not null, -- also the notification text
  content jsonb not null,
  primary key (user_id, briefing_date)
);
alter table public.briefings enable row level security;
grant select on public.briefings to authenticated;
create policy "read own briefings" on public.briefings
  for select to authenticated using (user_id = (select auth.uid()));
