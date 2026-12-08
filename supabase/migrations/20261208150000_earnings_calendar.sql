-- Earnings dates and results from the Finnhub earnings calendar (SPEC 8.1, 9.1).
-- The Company screen shows the next report date from here; the earnings job writes the
-- estimates before the report and the actual numbers after it.
-- One row per company per fiscal quarter. The date can move, so it is not part of the key.

create table public.earnings_calendar (
  symbol text not null references public.securities (symbol),
  year smallint not null, -- fiscal year, as Finnhub reports it
  quarter smallint not null check (quarter between 1 and 4),
  report_date date not null,
  hour text check (hour in ('bmo', 'amc', 'dmh')), -- before the open, after the close, during market hours
  eps_estimate numeric(14, 4),
  eps_actual numeric(14, 4),
  revenue_estimate numeric(20, 2),
  revenue_actual numeric(20, 2),
  updated_at timestamptz not null default now(),
  primary key (symbol, year, quarter)
);
create index earnings_calendar_date on public.earnings_calendar (report_date);

-- Same access as the other market tables: the worker writes, signed-in users read.
-- Start from no access: a local Supabase grants new tables to anon and authenticated.
alter table public.earnings_calendar enable row level security;
revoke all on public.earnings_calendar from anon, authenticated;
grant all on public.earnings_calendar to service_role;
grant select on public.earnings_calendar to authenticated;
create policy "signed-in users read earnings dates" on public.earnings_calendar
  for select to authenticated using (true);
