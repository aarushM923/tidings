-- The morning briefing table: user A cannot read B's briefing or write any, and the
-- notification setting can be changed by its owner.
begin;
select plan(5);

insert into auth.users (id, email) values
  ('00000000-0000-0000-0000-0000000000d1', 'a@example.com'),
  ('00000000-0000-0000-0000-0000000000d2', 'b@example.com');
insert into public.briefings (user_id, briefing_date, headline, content) values
  ('00000000-0000-0000-0000-0000000000d1', '2026-12-09', 'A', '{}'),
  ('00000000-0000-0000-0000-0000000000d2', '2026-12-09', 'B', '{}');

set local role authenticated;
set local request.jwt.claims = '{"sub": "00000000-0000-0000-0000-0000000000d1", "role": "authenticated"}';
select is((select count(*) from public.briefings)::int, 1, 'A sees only one briefing');
select is((select headline from public.briefings), 'A', 'and it is A''s own');
select throws_ok(
  $$insert into public.briefings (user_id, briefing_date, headline, content)
    values ('00000000-0000-0000-0000-0000000000d1', '2026-12-10', 'x', '{}')$$,
  '42501', null, 'the app cannot write briefings');
update public.profiles set briefing_on = false where id = '00000000-0000-0000-0000-0000000000d1';
reset role;
select is((select briefing_on from public.profiles where id = '00000000-0000-0000-0000-0000000000d1'),
  false, 'a user can turn the 9:00 notification off');
select lives_ok(
  $$insert into public.deliveries (user_id, bundle, channel, status)
    values ('00000000-0000-0000-0000-0000000000d1', 'briefing', 'push', 'sent')$$,
  'briefing is a known bundle');

select * from finish();
rollback;
