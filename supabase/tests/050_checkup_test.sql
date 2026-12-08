-- The portfolio check-up's tables (SPEC 19.4, 19.6): user A cannot read or change user B's
-- holdings or results; while the check-up is off only preview users can enter shares; and
-- shares follow the watchlist.
begin;
select plan(10);

insert into auth.users (id, email) values
  ('00000000-0000-0000-0000-0000000000b1', 'a@example.com'),
  ('00000000-0000-0000-0000-0000000000b2', 'b@example.com');
insert into public.securities (symbol, name, short_name) values ('ZZCU', 'Check Co', 'Check')
on conflict (symbol) do nothing;
-- B already has shares and a result (written as the service role).
insert into public.holdings (user_id, symbol, shares)
values ('00000000-0000-0000-0000-0000000000b2', 'ZZCU', 10);
insert into public.checkup_results (user_id, computed_at, total_value, findings)
values ('00000000-0000-0000-0000-0000000000b2', now(), 1000, '[]');

set local role authenticated;
set local request.jwt.claims = '{"sub": "00000000-0000-0000-0000-0000000000b1", "role": "authenticated"}';
select is((select count(*) from public.holdings)::int, 0, 'A cannot read B''s holdings');
select is((select count(*) from public.checkup_results)::int, 0, 'A cannot read B''s check-up');
update public.holdings set shares = 99 where symbol = 'ZZCU';
delete from public.holdings where symbol = 'ZZCU';
select throws_ok(
  $$insert into public.holdings (user_id, symbol, shares)
    values ('00000000-0000-0000-0000-0000000000b1', 'ZZCU', 5)$$,
  '42501', null, 'with the check-up off, a user outside the preview cannot enter shares');
select is(public.checkup_visible(), false, 'and does not see the check-up');

reset role;
select is((select shares from public.holdings where user_id = '00000000-0000-0000-0000-0000000000b2')::int,
  10, 'A''s update and delete did not touch B''s shares');

update public.settings set value = '["00000000-0000-0000-0000-0000000000b1"]'::jsonb
where key = 'checkup_preview_users';
set local role authenticated;
set local request.jwt.claims = '{"sub": "00000000-0000-0000-0000-0000000000b1", "role": "authenticated"}';
select is(public.checkup_visible(), true, 'a preview user sees the check-up');
insert into public.holdings (user_id, symbol, shares)
values ('00000000-0000-0000-0000-0000000000b1', 'ZZCU', 5);
select is((select count(*) from public.watchlist_items where symbol = 'ZZCU')::int, 1,
  'entering shares puts the stock on the watchlist');
select throws_ok(
  $$insert into public.holdings (user_id, symbol, shares)
    values ('00000000-0000-0000-0000-0000000000b2', 'ZZCU', 5)
    on conflict (user_id, symbol) do update set shares = 5$$,
  '42501', null, 'a preview user still cannot write someone else''s shares');
delete from public.watchlist_items where symbol = 'ZZCU';
select is((select count(*) from public.holdings)::int, 0, 'removing it from the watchlist deletes the shares');

reset role;
select throws_ok(
  $$insert into public.holdings (user_id, symbol, shares)
    values ('00000000-0000-0000-0000-0000000000b1', 'ZZCU', 0)$$,
  '23514', null, 'shares must be more than 0');

select * from finish();
rollback;
