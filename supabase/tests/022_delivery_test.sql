-- Delivery bookkeeping (SPEC 10.2, 10.5): an alert never goes twice on one channel at one
-- level, a reversal counts afresh, bundles go once a day, push tickets are worker-only, and
-- the app registers its own push token safely. Runs inside a rolled-back transaction.
begin;
select plan(10);

insert into auth.users (id, email, raw_user_meta_data) values
  ('00000000-0000-0000-0000-0000000000a1', 'a1@example.com', '{"name": "A"}'),
  ('00000000-0000-0000-0000-0000000000b1', 'b1@example.com', '{"name": "B"}');
insert into public.securities (symbol, name, short_name) values ('AAPL', 'Apple Inc.', 'Apple')
  on conflict (symbol) do nothing;
insert into public.events (id, symbol, kind, tier, occurred_at, title, summary, dedupe_key)
  values ('00000000-0000-0000-0000-0000000000e1', 'AAPL', 'price_move', 1, now(), 'Down 3%', '', 'test:pm');

insert into public.deliveries (user_id, event_id, channel, status, alert_level)
  values ('00000000-0000-0000-0000-0000000000a1', '00000000-0000-0000-0000-0000000000e1', 'push', 'sent', -1);
select throws_ok($$ insert into public.deliveries (user_id, event_id, channel, status, alert_level)
  values ('00000000-0000-0000-0000-0000000000a1', '00000000-0000-0000-0000-0000000000e1', 'push', 'sent', -1) $$,
  '23505', null, 'the same alert level never goes twice on one channel');
select lives_ok($$ insert into public.deliveries (user_id, event_id, channel, status, alert_level)
  values ('00000000-0000-0000-0000-0000000000a1', '00000000-0000-0000-0000-0000000000e1', 'push', 'sent', -2) $$,
  'the next multiple of the threshold can go');
select lives_ok($$ insert into public.deliveries (user_id, event_id, channel, status, alert_level)
  values ('00000000-0000-0000-0000-0000000000a1', '00000000-0000-0000-0000-0000000000e1', 'push', 'sent', 1) $$,
  'a move that reverses counts afresh');

insert into public.deliveries (user_id, channel, status, bundle, bundle_key)
  values ('00000000-0000-0000-0000-0000000000a1', 'email', 'sent', 'digest', 'digest:2026-12-09');
select throws_ok($$ insert into public.deliveries (user_id, channel, status, bundle, bundle_key)
  values ('00000000-0000-0000-0000-0000000000a1', 'email', 'sent', 'digest', 'digest:2026-12-09') $$,
  '23505', null, 'a digest goes once a day');

-- ---- The app, signed in as A --------------------------------------------------------
set local role authenticated;
set local request.jwt.claims = '{"sub": "00000000-0000-0000-0000-0000000000a1", "role": "authenticated"}';
select lives_ok($$ select public.register_push_token('ExponentPushToken[phone1]', 'ios') $$,
  'the app can register its push token');
select throws_ok($$ select public.register_push_token('not a token', 'ios') $$,
  'P0001', 'not an Expo push token', 'only Expo push tokens are accepted');
select throws_ok($$ select count(*) from public.push_tickets $$, '42501', null,
  'the app cannot read push tickets');
reset role;

select is((select user_id from public.push_tokens where token = 'ExponentPushToken[phone1]'),
  '00000000-0000-0000-0000-0000000000a1'::uuid, 'the token belongs to A');

-- The same phone, now signed in as B, with the token marked invalid in between.
update public.push_tokens set invalid_at = now() where token = 'ExponentPushToken[phone1]';
set local role authenticated;
set local request.jwt.claims = '{"sub": "00000000-0000-0000-0000-0000000000b1", "role": "authenticated"}';
select public.register_push_token('ExponentPushToken[phone1]', 'ios');
reset role;
select is((select user_id from public.push_tokens where token = 'ExponentPushToken[phone1]'),
  '00000000-0000-0000-0000-0000000000b1'::uuid, 'a phone that changes account moves its token');
select is((select invalid_at from public.push_tokens where token = 'ExponentPushToken[phone1]'),
  null, 'registering again clears the invalid mark');

select * from finish();
rollback;
