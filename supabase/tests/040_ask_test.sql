-- The ask function's tables (Phase 10): a user reads only their own question log, nobody
-- but the service role sees LLM spending, and deleting the account removes the log.
begin;
select plan(6);

insert into auth.users (id, email) values
  ('00000000-0000-0000-0000-0000000000a1', 'a@example.com'),
  ('00000000-0000-0000-0000-0000000000a2', 'b@example.com');
insert into public.securities (symbol, name, short_name) values ('ZZAK', 'Ask Co', 'Ask')
on conflict (symbol) do nothing;
insert into public.ask_log (user_id, symbol, outcome) values
  ('00000000-0000-0000-0000-0000000000a1', 'ZZAK', 'answered'),
  ('00000000-0000-0000-0000-0000000000a2', 'ZZAK', 'declined');
insert into public.llm_usage (source, model, input_tokens, output_tokens, cost_usd)
values ('ask', 'm', 10, 10, 0.01);

set local role authenticated;
set local request.jwt.claims = '{"sub": "00000000-0000-0000-0000-0000000000a1", "role": "authenticated"}';
select is((select count(*) from public.ask_log)::int, 1, 'a user sees only their own questions');
select is((select outcome from public.ask_log), 'answered', 'and it is theirs');
select throws_ok(
  $$insert into public.ask_log (user_id, symbol, outcome)
    values ('00000000-0000-0000-0000-0000000000a1', 'ZZAK', 'answered')$$,
  '42501', null, 'a user cannot add to the log (only the function can)');
select is((select count(*) from public.llm_usage)::int, 0, 'a user cannot see LLM spending');

reset role;
select is((select count(*) from public.llm_usage)::int, 1, 'the service role can');
delete from auth.users where id = '00000000-0000-0000-0000-0000000000a2';
select is(
  (select count(*) from public.ask_log where user_id = '00000000-0000-0000-0000-0000000000a2')::int,
  0, 'deleting the account deletes its questions');

select * from finish();
rollback;
