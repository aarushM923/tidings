-- Picks: hidden until ideas are enabled; dry-run picks only for preview users (SPEC 11.6).
begin;
select plan(5);

insert into auth.users (id, email) values
  ('00000000-0000-0000-0000-0000000000f1', 'owner@example.com'),
  ('00000000-0000-0000-0000-0000000000f2', 'reader@example.com');
insert into public.securities (symbol, name, short_name) values ('ZZZT', 'Test Co', 'Test')
on conflict (symbol) do nothing;
insert into public.picks (month, published_on, symbol, rank, entry_price, composite, evidence,
  explanation, dry_run)
values ('2026-12-01', '2026-12-07', 'ZZZT', 1, 10, 1.2, '{}', 'x', true);
update public.settings set value = '["00000000-0000-0000-0000-0000000000f1"]'::jsonb
where key = 'ideas_preview_users';

set local role authenticated;
set local request.jwt.claims = '{"sub": "00000000-0000-0000-0000-0000000000f2", "role": "authenticated"}';
select is((select count(*) from public.picks)::int, 0, 'a reader sees no dry-run picks');

set local request.jwt.claims = '{"sub": "00000000-0000-0000-0000-0000000000f1", "role": "authenticated"}';
select is((select count(*) from public.picks)::int, 1, 'a preview user sees the dry run');

reset role;
update public.settings set value = 'true'::jsonb where key = 'ideas_enabled';
set local role authenticated;
set local request.jwt.claims = '{"sub": "00000000-0000-0000-0000-0000000000f2", "role": "authenticated"}';
select is((select count(*) from public.picks)::int, 0, 'even with ideas on, readers never see dry runs');

reset role;
update public.picks set dry_run = false;
set local role authenticated;
select is((select count(*) from public.picks)::int, 1, 'with ideas on, readers see real picks');

reset role;
update public.settings set value = 'false'::jsonb where key = 'ideas_enabled';
set local role authenticated;
select is((select count(*) from public.picks)::int, 0, 'with ideas off, readers see none');

select * from finish();
rollback;
