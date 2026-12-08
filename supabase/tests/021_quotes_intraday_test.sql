-- Intraday prices are shared market data: signed-in users read them, nobody else touches
-- them. Runs inside a transaction that is rolled back.
begin;
select plan(3);

insert into public.securities (symbol, name, short_name) values ('AAPL', 'Apple Inc.', 'Apple')
  on conflict (symbol) do nothing; -- a local database may already have it
insert into public.quotes_intraday (symbol, at, price) values ('AAPL', '2026-12-08 15:30:00+00', 345.87);

set local role authenticated;
set local request.jwt.claims = '{"sub": "00000000-0000-0000-0000-00000000000a", "role": "authenticated"}';
select is((select price from public.quotes_intraday where symbol = 'AAPL' and at = '2026-12-08 15:30:00+00'),
  345.8700::numeric, 'signed-in users can read intraday prices');
select throws_ok($$ delete from public.quotes_intraday $$, '42501', null,
  'the app cannot delete intraday prices');
reset role;

set local role anon;
select throws_ok($$ select count(*) from public.quotes_intraday $$, '42501', null,
  'signed-out users cannot read intraday prices');
reset role;

select * from finish();
rollback;
