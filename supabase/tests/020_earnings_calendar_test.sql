-- The earnings calendar is shared market data: signed-in users read it, nobody else
-- touches it. Runs inside a transaction that is rolled back.
begin;
select plan(3);

insert into public.securities (symbol, name, short_name) values ('AAPL', 'Apple Inc.', 'Apple')
  on conflict (symbol) do nothing; -- a local database may already have it
insert into public.earnings_calendar (symbol, year, quarter, report_date, hour, eps_estimate)
  values ('AAPL', 2027, 1, '2027-01-27', 'amc', 2.9581);

set local role authenticated;
set local request.jwt.claims = '{"sub": "00000000-0000-0000-0000-00000000000a", "role": "authenticated"}';
select is((select report_date::text from public.earnings_calendar where symbol = 'AAPL'), '2027-01-27',
  'signed-in users can read earnings dates');
select throws_ok($$ update public.earnings_calendar set eps_estimate = 9 $$, '42501', null,
  'the app cannot change earnings dates');
reset role;

set local role anon;
select throws_ok($$ select count(*) from public.earnings_calendar $$, '42501', null,
  'signed-out users cannot read earnings dates');
reset role;

select * from finish();
rollback;
