-- Row-level security: user A cannot read or change user B's rows in any user table
-- (SPEC 7, Phase 2 acceptance). Runs inside a transaction that is rolled back.
begin;
select plan(41);

-- Two users. Creating an auth user also creates their profile (trigger).
insert into auth.users (id, email, raw_user_meta_data) values
  ('00000000-0000-0000-0000-00000000000a', 'a@example.com', '{"name": "User A"}'),
  ('00000000-0000-0000-0000-00000000000b', 'b@example.com', '{"name": "User B"}');

insert into public.securities (symbol, name, short_name, in_sp500) values
  ('AAPL', 'Apple Inc.', 'Apple', true),
  ('AAP', 'Advance Auto Parts', 'Advance Auto Parts', false),
  ('MSFT', 'Microsoft Corp', 'Microsoft', true)
-- Another local test may have left AAPL behind; the rollback at the end undoes this.
on conflict (symbol) do update set name = excluded.name, short_name = excluded.short_name,
  in_sp500 = excluded.in_sp500;

-- Rows for B, written as the database owner (like the worker would).
insert into public.watchlist_items (user_id, symbol) values ('00000000-0000-0000-0000-00000000000b', 'MSFT');
insert into public.consents (user_id, kind, granted, text_version, text_shown, source)
  values ('00000000-0000-0000-0000-00000000000b', 'sms', true, 'sms-v1', 'Text me alerts...', 'app');
insert into public.push_tokens (token, user_id, platform) values ('ExponentPushToken[b]', '00000000-0000-0000-0000-00000000000b', 'ios');
insert into public.user_alert_state (user_id, symbol, date, direction, last_level)
  values ('00000000-0000-0000-0000-00000000000b', 'MSFT', '2026-12-08', 'down', 1);
insert into public.deliveries (user_id, channel, status, bundle) values ('00000000-0000-0000-0000-00000000000b', 'email', 'sent', 'digest');
insert into public.app_events (user_id, name) values ('00000000-0000-0000-0000-00000000000b', 'app_open');
insert into public.picks (month, published_on, symbol, rank, entry_price, composite, evidence, explanation)
  values ('2026-12-01', '2026-12-07', 'AAPL', 1, 345.87, 1.2, '{}', 'Sample');

select is((select name from public.profiles where id = '00000000-0000-0000-0000-00000000000a'), 'User A',
  'sign-up creates a profile with the name from the form');

-- ---- Act as user A -------------------------------------------------------------------
set local role authenticated;
set local request.jwt.claims = '{"sub": "00000000-0000-0000-0000-00000000000a", "role": "authenticated"}';

-- profiles
select is((select count(*)::int from public.profiles), 1, 'A sees only one profile');
select is((select id::text from public.profiles), '00000000-0000-0000-0000-00000000000a', 'and it is their own');
update public.profiles set name = 'Hacked' where id = '00000000-0000-0000-0000-00000000000b';
select lives_ok($$ update public.profiles set sensitivity = 'more' where id = '00000000-0000-0000-0000-00000000000a' $$,
  'A can change their own settings');
select throws_ok($$ update public.profiles set email = 'x@example.com' $$, '42501', null,
  'A cannot change the email column directly');
select throws_ok($$ update public.profiles set phone_verified_at = now() $$, '42501', null,
  'A cannot mark their own phone as verified');
select throws_ok($$ update public.profiles set sms_on = true where id = '00000000-0000-0000-0000-00000000000a' $$, '23514', null,
  'texts cannot be turned on without a verified phone');

-- watchlist
select lives_ok($$ insert into public.watchlist_items (user_id, symbol) values ('00000000-0000-0000-0000-00000000000a', 'AAPL') $$,
  'A can add to their own watchlist');
select throws_ok($$ insert into public.watchlist_items (user_id, symbol) values ('00000000-0000-0000-0000-00000000000b', 'AAPL') $$,
  '42501', null, 'A cannot add to B''s watchlist');
select is((select count(*)::int from public.watchlist_items), 1, 'A sees only their own watchlist row');
delete from public.watchlist_items where user_id = '00000000-0000-0000-0000-00000000000b';

-- consents
select lives_ok($$ insert into public.consents (user_id, kind, granted, text_version, text_shown, source)
  values ('00000000-0000-0000-0000-00000000000a', 'sms', true, 'sms-v1', 'Text me alerts...', 'app') $$,
  'A can record their own consent');
select throws_ok($$ insert into public.consents (user_id, kind, granted, text_version, text_shown, source)
  values ('00000000-0000-0000-0000-00000000000b', 'sms', false, 'sms-v1', 'x', 'app') $$,
  '42501', null, 'A cannot record consent for B');
select throws_ok($$ insert into public.consents (user_id, kind, granted, text_version, text_shown, source)
  values ('00000000-0000-0000-0000-00000000000a', 'sms', true, 'sms-v1', 'x', 'sms_keyword') $$,
  '42501', null, 'the app cannot pretend a consent came from a text keyword');
select is((select count(*)::int from public.consents), 1, 'A sees only their own consent');
select throws_ok($$ update public.consents set granted = false $$, '42501', null, 'consents cannot be edited');
select throws_ok($$ delete from public.consents $$, '42501', null, 'consents cannot be deleted by the app');

-- push tokens
select lives_ok($$ insert into public.push_tokens (token, user_id, platform) values ('ExponentPushToken[a]', '00000000-0000-0000-0000-00000000000a', 'android') $$,
  'A can register their own device');
select throws_ok($$ insert into public.push_tokens (token, user_id, platform) values ('ExponentPushToken[x]', '00000000-0000-0000-0000-00000000000b', 'ios') $$,
  '42501', null, 'A cannot register a device for B');
select is((select count(*)::int from public.push_tokens), 1, 'A sees only their own device');
delete from public.push_tokens where user_id = '00000000-0000-0000-0000-00000000000b';

-- app events
select lives_ok($$ insert into public.app_events (name) values ('view_company') $$, 'A can log their own app event');
select throws_ok($$ insert into public.app_events (user_id, name) values ('00000000-0000-0000-0000-00000000000b', 'app_open') $$,
  '42501', null, 'A cannot log events as B');
select throws_ok($$ select count(*) from public.app_events $$, '42501', null, 'the app cannot read app events');

-- worker-written user tables
select is((select count(*)::int from public.user_alert_state), 0, 'A cannot see B''s alert state');
select is((select count(*)::int from public.deliveries), 0, 'A cannot see B''s deliveries');
select throws_ok($$ insert into public.deliveries (user_id, channel, status) values ('00000000-0000-0000-0000-00000000000a', 'push', 'sent') $$,
  '42501', null, 'the app cannot write deliveries');

-- shared market data
select is((select count(*)::int from public.securities), 3, 'signed-in users can read securities');
select throws_ok($$ insert into public.securities (symbol, name, short_name) values ('ZZZ', 'Z', 'Z') $$,
  '42501', null, 'the app cannot write market data');
select is((select count(*)::int from public.picks), 0, 'picks are hidden while ideas are off');
select throws_ok($$ select count(*) from public.job_runs $$, '42501', null, 'job runs are service-only');
select throws_ok($$ select count(*) from public.backtest_runs $$, '42501', null, 'backtest runs are service-only');

-- search
select is((select array_agg(symbol) from public.search_securities('aap')), array['AAP', 'AAPL'],
  'search puts the exact ticker first, then tickers that start with the query');
select is((select array_agg(symbol) from public.search_securities('micro')), array['MSFT'], 'search matches company names');
select is((select count(*)::int from public.search_securities('  ')), 0, 'an empty search returns nothing');

-- ---- Back to the owner: B's rows were not touched -------------------------------------
reset role;
select is((select name from public.profiles where id = '00000000-0000-0000-0000-00000000000b'), 'User B', 'B''s name was not changed');
select is((select count(*)::int from public.watchlist_items where user_id = '00000000-0000-0000-0000-00000000000b'), 1,
  'B''s watchlist row was not deleted');
select is((select count(*)::int from public.push_tokens where user_id = '00000000-0000-0000-0000-00000000000b'), 1,
  'B''s device was not deleted');

-- picks appear once the owner turns ideas on
update public.settings set value = 'true'::jsonb where key = 'ideas_enabled';
set local role authenticated;
set local request.jwt.claims = '{"sub": "00000000-0000-0000-0000-00000000000a", "role": "authenticated"}';
select is((select count(*)::int from public.picks), 1, 'picks are visible once ideas are enabled');
reset role;

-- signed out: nothing at all
set local role anon;
select throws_ok($$ select count(*) from public.securities $$, '42501', null, 'signed-out users cannot read securities');
select throws_ok($$ select count(*) from public.profiles $$, '42501', null, 'signed-out users cannot read profiles');
reset role;

-- watchlist limit of 50
insert into public.securities (symbol, name, short_name)
  select 'T' || i, 'Test ' || i, 'Test ' || i from generate_series(1, 50) i;
insert into public.watchlist_items (user_id, symbol)
  select '00000000-0000-0000-0000-00000000000a', 'T' || i from generate_series(1, 49) i;
select throws_ok($$ insert into public.watchlist_items (user_id, symbol) values ('00000000-0000-0000-0000-00000000000a', 'T50') $$,
  '23514', 'A watchlist holds at most 50 stocks', 'the 51st stock is refused');

-- deleting the account removes every row tied to it
delete from auth.users where id = '00000000-0000-0000-0000-00000000000b';
select is((select count(*)::int from public.profiles where id = '00000000-0000-0000-0000-00000000000b')
  + (select count(*)::int from public.watchlist_items where user_id = '00000000-0000-0000-0000-00000000000b')
  + (select count(*)::int from public.consents where user_id = '00000000-0000-0000-0000-00000000000b')
  + (select count(*)::int from public.push_tokens where user_id = '00000000-0000-0000-0000-00000000000b')
  + (select count(*)::int from public.user_alert_state where user_id = '00000000-0000-0000-0000-00000000000b')
  + (select count(*)::int from public.deliveries where user_id = '00000000-0000-0000-0000-00000000000b')
  + (select count(*)::int from public.app_events where user_id = '00000000-0000-0000-0000-00000000000b'),
  0, 'deleting a user removes every row tied to them');

select * from finish();
rollback;
