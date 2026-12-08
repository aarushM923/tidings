-- Prices recorded through the day, one row each time the tick reads a quote (every 15
-- minutes while the market is open). The Company screen draws its 1D and 1W charts from
-- these; longer ranges use quotes_daily. The tick deletes rows older than 10 days, so the
-- table stays small (about 30 rows a day per watched stock).

create table public.quotes_intraday (
  symbol text not null references public.securities (symbol),
  at timestamptz not null, -- the time of the last trade in the quote, not when we asked
  price numeric(14, 4) not null,
  primary key (symbol, at)
);

-- Same access as the other market tables: the worker writes, signed-in users read.
-- Start from no access: a local Supabase grants new tables to anon and authenticated.
alter table public.quotes_intraday enable row level security;
revoke all on public.quotes_intraday from anon, authenticated;
grant all on public.quotes_intraday to service_role;
grant select on public.quotes_intraday to authenticated;
create policy "signed-in users read intraday prices" on public.quotes_intraday
  for select to authenticated using (true);
