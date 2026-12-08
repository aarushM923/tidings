-- Every table from SPEC section 7, with row-level security (RLS) on all of them.
--
-- How access works:
-- - The app signs in as the `authenticated` role. RLS policies decide which rows it sees.
-- - The worker and Edge Functions use the service role (or the database owner), which
--   bypasses RLS. That is how market data, events and deliveries get written.
-- - `anon` (signed out) gets nothing at all.
-- Grants are written out by hand because the hosted project does not grant table access
-- to the Data API automatically.
--
-- Times are stored in UTC (timestamptz). Money is numeric, never float.

create extension if not exists pg_trgm with schema extensions; -- fast "contains" search on names

-- ---------------------------------------------------------------------------------------
-- Settings: small key/value rows the owner fills in (ideas_enabled, owner_holdings).
-- ---------------------------------------------------------------------------------------
create table public.settings (
  key text primary key,
  value jsonb not null,
  updated_at timestamptz not null default now()
);
insert into public.settings (key, value) values
  ('ideas_enabled', 'false'::jsonb),
  ('owner_holdings', '[]'::jsonb);

-- ---------------------------------------------------------------------------------------
-- Market tables (written by the worker, read by any signed-in user)
-- ---------------------------------------------------------------------------------------
create table public.securities (
  symbol text primary key check (symbol ~ '^[A-Z0-9.\-]{1,10}$'),
  name text not null,
  short_name text not null, -- name without suffixes like "Inc."; used by the news filter
  cik text check (cik ~ '^[0-9]{10}$'), -- SEC id, zero-padded to 10 digits
  kind text not null default 'stock' check (kind in ('stock', 'etf', 'adr')),
  exchange text,
  sector text, -- GICS sector, from the S&P 500 list
  in_sp500 boolean not null default false,
  active boolean not null default true,
  updated_at timestamptz not null default now()
);
create index securities_name_trgm on public.securities using gin (lower(name) extensions.gin_trgm_ops);
create index securities_cik on public.securities (cik);

create table public.quotes_daily (
  symbol text not null references public.securities (symbol),
  date date not null,
  close numeric(14, 4) not null,
  prev_close numeric(14, 4),
  fetched_at timestamptz not null default now(),
  primary key (symbol, date)
);

create table public.news_items (
  id bigint generated always as identity primary key,
  symbol text not null references public.securities (symbol),
  headline text not null,
  source_name text,
  url text not null,
  published_at timestamptz not null,
  vendor_id text,
  unique (symbol, vendor_id)
);
create index news_items_symbol_time on public.news_items (symbol, published_at desc);

create table public.filings (
  accession text primary key, -- e.g. 0000320193-26-000012
  cik text not null,
  symbol text references public.securities (symbol),
  form text not null check (form in ('8-K', '6-K', '4', '10-Q', '10-K', '20-F')),
  filed_at timestamptz not null,
  items text[] not null default '{}', -- 8-K item numbers like {5.02,9.01}
  url text not null,
  text_excerpt text -- first 20,000 characters of the main document, for summaries
);
create index filings_symbol_time on public.filings (symbol, filed_at desc);

-- ---------------------------------------------------------------------------------------
-- Events and delivery
-- ---------------------------------------------------------------------------------------
create table public.events (
  id uuid primary key default gen_random_uuid(),
  symbol text not null references public.securities (symbol),
  kind text not null check (kind in (
    'price_move', 'earnings_upcoming', 'earnings_result', 'filing_8k', 'filing_6k',
    'insider_buy', 'insider_sell', 'analyst_trend', 'risk_factors_changed'
  )),
  tier smallint not null check (tier between 1 and 3),
  occurred_at timestamptz not null,
  title text not null,
  summary text not null,
  source_urls text[] not null default '{}',
  payload jsonb not null default '{}', -- the numbers behind the text
  dedupe_key text not null unique, -- the same event is never stored twice
  llm_meta jsonb, -- model, prompt_version, source ids used, input hash
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index events_symbol_time on public.events (symbol, occurred_at desc);

-- ---------------------------------------------------------------------------------------
-- User tables. Every row belongs to one auth user and is deleted with them (cascade).
-- ---------------------------------------------------------------------------------------
create table public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  name text not null default '' check (char_length(name) <= 100),
  email text not null,
  phone text check (phone ~ '^\+[1-9][0-9]{7,14}$'), -- E.164, like +14155550123
  phone_verified_at timestamptz,
  email_on boolean not null default true,
  instant_email_on boolean not null default true,
  sms_on boolean not null default false,
  push_on boolean not null default true,
  digest_on boolean not null default true,
  weekly_on boolean not null default true,
  sensitivity text not null default 'normal' check (sensitivity in ('fewer', 'normal', 'more')),
  timezone text not null default 'America/New_York',
  quiet_start time not null default '21:00',
  quiet_end time not null default '07:00',
  created_at timestamptz not null default now(),
  last_seen_at timestamptz,
  -- Texts can only be on for a phone number that was confirmed with a code (SPEC 10.4).
  constraint sms_needs_verified_phone check (not sms_on or phone_verified_at is not null)
);

create table public.consents (
  id bigint generated always as identity primary key,
  user_id uuid not null references auth.users (id) on delete cascade,
  kind text not null check (kind in ('sms', 'email')),
  granted boolean not null,
  text_version text not null, -- e.g. sms-v1
  text_shown text not null, -- the exact words the user saw
  at timestamptz not null default now(),
  source text not null check (source in ('app', 'sms_keyword'))
);
create index consents_user on public.consents (user_id, at desc);

create table public.watchlist_items (
  user_id uuid not null references auth.users (id) on delete cascade,
  symbol text not null references public.securities (symbol),
  added_at timestamptz not null default now(),
  primary key (user_id, symbol)
);
create index watchlist_items_symbol on public.watchlist_items (symbol); -- "who watches X"

create table public.push_tokens (
  token text primary key,
  user_id uuid not null references auth.users (id) on delete cascade,
  platform text not null check (platform in ('ios', 'android')),
  created_at timestamptz not null default now(),
  invalid_at timestamptz -- set when Expo says DeviceNotRegistered
);
create index push_tokens_user on public.push_tokens (user_id);

create table public.app_events (
  id bigint generated always as identity primary key,
  user_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  name text not null check (name in (
    'app_open', 'view_company', 'view_event', 'view_idea', 'notification_open', 'email_click'
  )),
  props jsonb not null default '{}',
  at timestamptz not null default now()
);
create index app_events_user_time on public.app_events (user_id, at desc);

create table public.user_alert_state (
  user_id uuid not null references auth.users (id) on delete cascade,
  symbol text not null references public.securities (symbol),
  date date not null,
  direction text not null check (direction in ('up', 'down')),
  last_level integer not null check (last_level >= 0),
  primary key (user_id, symbol, date, direction)
);

create table public.deliveries (
  id bigint generated always as identity primary key,
  user_id uuid not null references auth.users (id) on delete cascade,
  event_id uuid references public.events (id) on delete set null,
  bundle text check (bundle in ('digest', 'weekly', 'merged_alert', 'ideas')),
  channel text not null check (channel in ('push', 'email', 'sms')),
  status text not null check (status in ('queued', 'held_quiet', 'sent', 'failed', 'capped')),
  provider_id text,
  queued_at timestamptz not null default now(),
  sent_at timestamptz,
  opened_at timestamptz,
  clicked_at timestamptz,
  error text
);
-- The same event never goes twice on the same channel (SPEC 10.2).
create unique index deliveries_once on public.deliveries (user_id, event_id, channel) where event_id is not null;
create index deliveries_user_time on public.deliveries (user_id, queued_at desc);

create table public.job_runs (
  id bigint generated always as identity primary key,
  job text not null,
  started_at timestamptz not null default now(),
  finished_at timestamptz,
  ok boolean,
  stats jsonb not null default '{}'
);
create index job_runs_job_time on public.job_runs (job, started_at desc);

-- ---------------------------------------------------------------------------------------
-- Ideas tables (SPEC 11). Picks are visible only when settings.ideas_enabled is true.
-- ---------------------------------------------------------------------------------------
create table public.fundamentals (
  cik text not null,
  concept text not null,
  period_start date,
  period_end date not null,
  fiscal_period text check (fiscal_period in ('Q1', 'Q2', 'Q3', 'FY')),
  value numeric not null,
  form text not null,
  filed_at date not null, -- point in time: a fact is usable only on or after this date
  accession text not null,
  primary key (cik, concept, period_end, accession)
);

create table public.factor_scores (
  as_of date not null,
  symbol text not null,
  quality numeric,
  value numeric,
  momentum numeric,
  z_quality numeric,
  z_value numeric,
  z_momentum numeric,
  composite numeric,
  rank integer,
  primary key (as_of, symbol)
);

create table public.picks (
  id bigint generated always as identity primary key,
  month date not null check (extract(day from month) = 1),
  published_on date not null,
  symbol text not null references public.securities (symbol),
  rank smallint not null check (rank between 1 and 20),
  entry_price numeric(14, 4) not null,
  composite numeric not null,
  evidence jsonb not null,
  explanation text not null,
  exit_price numeric(14, 4),
  retired_on date,
  unique (month, symbol)
);

create table public.scoreboard_daily (
  date date primary key,
  portfolio_index numeric(12, 4) not null,
  spy_index numeric(12, 4) not null
);

create table public.backtest_runs (
  id bigint generated always as identity primary key,
  run_at timestamptz not null default now(),
  params jsonb not null,
  metrics jsonb not null,
  monthly jsonb not null
);

-- ---------------------------------------------------------------------------------------
-- Turn on RLS everywhere and start from no access, then grant what each role needs.
-- ---------------------------------------------------------------------------------------
do $$
declare t text;
begin
  for t in
    select tablename from pg_tables where schemaname = 'public'
  loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from anon, authenticated', t);
    execute format('grant all on public.%I to service_role', t);
  end loop;
end $$;
grant usage on all sequences in schema public to service_role;

-- Readable by any signed-in user; written only by the service role.
grant select on public.securities, public.quotes_daily, public.news_items, public.filings,
  public.events, public.picks, public.scoreboard_daily, public.settings to authenticated;

create policy "signed-in users read securities" on public.securities for select to authenticated using (true);
create policy "signed-in users read quotes" on public.quotes_daily for select to authenticated using (true);
create policy "signed-in users read news" on public.news_items for select to authenticated using (true);
create policy "signed-in users read filings" on public.filings for select to authenticated using (true);
create policy "signed-in users read events" on public.events for select to authenticated using (true);
create policy "signed-in users read scoreboard" on public.scoreboard_daily for select to authenticated using (true);
create policy "signed-in users read settings" on public.settings for select to authenticated using (true);

-- Picks stay hidden until the owner flips ideas_enabled after the legal review (gate H10).
create or replace function public.ideas_enabled() returns boolean
language sql stable security definer set search_path = '' as $$
  select coalesce((select value = 'true'::jsonb from public.settings where key = 'ideas_enabled'), false)
$$;
revoke all on function public.ideas_enabled() from public, anon;
grant execute on function public.ideas_enabled() to authenticated;
create policy "signed-in users read picks once ideas are enabled" on public.picks
  for select to authenticated using ((select public.ideas_enabled()));

-- Profiles: read and update your own row. Some columns are off limits to the app:
-- email (changed through auth), phone and phone_verified_at (set by verify-phone after a
-- code check), created_at.
grant select on public.profiles to authenticated;
grant update (name, email_on, instant_email_on, sms_on, push_on, digest_on, weekly_on,
  sensitivity, timezone, quiet_start, quiet_end, last_seen_at) on public.profiles to authenticated;
create policy "read own profile" on public.profiles for select to authenticated
  using ((select auth.uid()) = id);
create policy "update own profile" on public.profiles for update to authenticated
  using ((select auth.uid()) = id) with check ((select auth.uid()) = id);

-- Consents are a record of what the user agreed to, so the app can add rows and read its
-- own, but never change or delete one.
grant select, insert on public.consents to authenticated;
create policy "read own consents" on public.consents for select to authenticated
  using ((select auth.uid()) = user_id);
create policy "add own consents from the app" on public.consents for insert to authenticated
  with check ((select auth.uid()) = user_id and source = 'app');

-- Watchlist: read, add and remove your own tickers.
grant select, insert, delete on public.watchlist_items to authenticated;
create policy "read own watchlist" on public.watchlist_items for select to authenticated
  using ((select auth.uid()) = user_id);
create policy "add to own watchlist" on public.watchlist_items for insert to authenticated
  with check ((select auth.uid()) = user_id);
create policy "remove from own watchlist" on public.watchlist_items for delete to authenticated
  using ((select auth.uid()) = user_id);

-- Push tokens: register and remove your own devices.
grant select, insert, delete on public.push_tokens to authenticated;
create policy "read own push tokens" on public.push_tokens for select to authenticated
  using ((select auth.uid()) = user_id);
create policy "add own push tokens" on public.push_tokens for insert to authenticated
  with check ((select auth.uid()) = user_id);
create policy "remove own push tokens" on public.push_tokens for delete to authenticated
  using ((select auth.uid()) = user_id);

-- App events: the app can only add its own. Reading them is for the metrics job.
grant insert on public.app_events to authenticated;
create policy "add own app events" on public.app_events for insert to authenticated
  with check ((select auth.uid()) = user_id);

-- Alert state and deliveries are written by the worker; users can read their own.
grant select on public.user_alert_state, public.deliveries to authenticated;
create policy "read own alert state" on public.user_alert_state for select to authenticated
  using ((select auth.uid()) = user_id);
create policy "read own deliveries" on public.deliveries for select to authenticated
  using ((select auth.uid()) = user_id);

-- fundamentals, factor_scores, backtest_runs and job_runs: no policies, so only the
-- service role can use them.

-- ---------------------------------------------------------------------------------------
-- Rules enforced by the database
-- ---------------------------------------------------------------------------------------

-- A new sign-up gets a profile row. The name comes from the sign-up form (user metadata).
create or replace function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  insert into public.profiles (id, email, name)
  values (new.id, coalesce(new.email, ''), left(coalesce(new.raw_user_meta_data ->> 'name', ''), 100));
  return new;
end $$;
create trigger on_auth_user_created after insert on auth.users
  for each row execute function public.handle_new_user();

-- At most 50 tickers per user (SPEC 7).
create or replace function public.limit_watchlist() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if (select count(*) from public.watchlist_items where user_id = new.user_id) >= 50 then
    raise exception 'A watchlist holds at most 50 stocks' using errcode = 'check_violation';
  end if;
  return new;
end $$;
create trigger watchlist_max_50 before insert on public.watchlist_items
  for each row execute function public.limit_watchlist();

-- Search by ticker or company name. Exact ticker first, then tickers that start with the
-- query, then names that contain it. Runs with the caller's rights, so RLS applies.
create or replace function public.search_securities(q text)
returns setof public.securities
language sql stable security invoker set search_path = '' as $$
  select s.* from public.securities s
  where s.active
    and char_length(trim(q)) > 0
    and (s.symbol like upper(trim(q)) || '%' or lower(s.name) like '%' || lower(trim(q)) || '%')
  order by
    (s.symbol = upper(trim(q))) desc,
    (s.symbol like upper(trim(q)) || '%') desc,
    s.in_sp500 desc,
    s.symbol
  limit 20
$$;
revoke all on function public.search_securities(text) from public, anon;
grant execute on function public.search_securities(text) to authenticated;

-- Keep events.updated_at current when the worker updates a price move in place.
create or replace function public.touch_updated_at() returns trigger
language plpgsql set search_path = '' as $$
begin
  new.updated_at = now();
  return new;
end $$;
create trigger events_touch before update on public.events
  for each row execute function public.touch_updated_at();
