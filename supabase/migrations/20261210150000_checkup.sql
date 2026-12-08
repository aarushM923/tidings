-- Phase 10: the portfolio check-up (SPEC 19). Facts about a user's own holdings: how much
-- sits in one company or sector, how much their funds overlap, what their funds cost.
--
-- Until gate H12 (a lawyer's review) checkup_enabled stays false, and only the user ids in
-- settings.checkup_preview_users can enter shares; everyone can still read and delete their
-- own rows.

insert into public.settings (key, value) values
  ('checkup_enabled', 'false'::jsonb),
  ('checkup_preview_users', '[]'::jsonb)
on conflict (key) do nothing;

create or replace function public.checkup_visible() returns boolean
language sql stable security definer set search_path = '' as $$
  select coalesce((select value = 'true'::jsonb from public.settings where key = 'checkup_enabled'), false)
      or coalesce(
           (select value ? (select auth.uid())::text from public.settings where key = 'checkup_preview_users'),
           false)
$$;
revoke all on function public.checkup_visible() from public, anon;
grant execute on function public.checkup_visible() to authenticated;

-- Shares a user owns. Blank in the app means watched, not owned, and has no row here.
create table public.holdings (
  user_id uuid not null references auth.users (id) on delete cascade,
  symbol text not null references public.securities (symbol),
  shares numeric not null check (shares > 0),
  updated_at timestamptz not null default now(),
  primary key (user_id, symbol)
);
alter table public.holdings enable row level security;
create policy "read own holdings" on public.holdings
  for select to authenticated using (user_id = (select auth.uid()));
create policy "add own holdings" on public.holdings
  for insert to authenticated
  with check (user_id = (select auth.uid()) and (select public.checkup_visible()));
create policy "change own holdings" on public.holdings
  for update to authenticated
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()) and (select public.checkup_visible()));
create policy "delete own holdings" on public.holdings
  for delete to authenticated using (user_id = (select auth.uid()));

-- Owning shares puts the symbol on the watchlist; taking it off the watchlist deletes the
-- shares (SPEC 19.1). Done in the database so the two can never disagree.
create or replace function public.holdings_join_watchlist() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  insert into public.watchlist_items (user_id, symbol) values (new.user_id, new.symbol)
  on conflict do nothing;
  return new;
end;
$$;
create trigger holdings_join_watchlist after insert on public.holdings
  for each row execute function public.holdings_join_watchlist();

create or replace function public.watchlist_drops_holdings() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  delete from public.holdings where user_id = old.user_id and symbol = old.symbol;
  return old;
end;
$$;
create trigger watchlist_drops_holdings after delete on public.watchlist_items
  for each row execute function public.watchlist_drops_holdings();

-- A fund's latest long equity positions, from its N-PORT-P filing (SPEC 19.3).
create table public.fund_holdings (
  id bigint generated always as identity primary key,
  fund_symbol text not null references public.securities (symbol),
  as_of date not null,
  accession text not null,
  holding_symbol text, -- null when the position could not be matched to a ticker
  holding_name text not null,
  cusip text,
  isin text,
  pct numeric not null check (pct >= 0) -- fraction of the fund's net assets
);
create index fund_holdings_fund on public.fund_holdings (fund_symbol, as_of desc);
alter table public.fund_holdings enable row level security;
create policy "signed-in users read fund holdings" on public.fund_holdings
  for select to authenticated using (true);

-- What a fund's equity positions do not cover (cash, bonds, derivatives), per filing.
create table public.fund_other (
  fund_symbol text not null references public.securities (symbol),
  as_of date not null,
  accession text not null,
  other_pct numeric not null check (other_pct >= 0),
  primary key (fund_symbol, accession)
);
alter table public.fund_other enable row level security;
create policy "signed-in users read fund other" on public.fund_other
  for select to authenticated using (true);

-- Net expense ratios from the fund's prospectus (SPEC 19.3).
create table public.fund_fees (
  symbol text not null references public.securities (symbol),
  expense_ratio numeric not null check (expense_ratio >= 0), -- fraction: 0.0075 is 0.75%
  as_of date not null,
  accession text not null,
  source_url text not null,
  primary key (symbol, accession)
);
alter table public.fund_fees enable row level security;
create policy "signed-in users read fund fees" on public.fund_fees
  for select to authenticated using (true);

-- The latest check-up for each user, worked out by the checkup job after the close.
create table public.checkup_results (
  user_id uuid primary key references auth.users (id) on delete cascade,
  computed_at timestamptz not null,
  total_value numeric not null,
  findings jsonb not null, -- [{kind, sentence, value, threshold, ...numbers}]
  funds jsonb not null default '[]'::jsonb, -- the cost table: every owned fund
  other_pct numeric not null default 0, -- share of the money in unmatched fund positions
  fund_holdings_as_of date -- the oldest holdings date among the user's funds
);
alter table public.checkup_results enable row level security;
create policy "read own check-up" on public.checkup_results
  for select to authenticated using (user_id = (select auth.uid()));
