-- Phase 10: the "ask" function and one ledger of LLM spending (SPEC 16).
--
-- llm_usage: every LLM call's tokens and cost, from the worker jobs and from ask. Both read
-- the month's total and stop calling the model at the $20 cap (then template text only).
-- Only the service role reads or writes it.
create table public.llm_usage (
  id bigint generated always as identity primary key,
  at timestamptz not null default now(),
  source text not null check (source in ('worker', 'ask')),
  model text not null,
  input_tokens integer not null check (input_tokens >= 0),
  output_tokens integer not null check (output_tokens >= 0),
  cost_usd numeric(10, 6) not null check (cost_usd >= 0)
);
create index llm_usage_at on public.llm_usage (at);
alter table public.llm_usage enable row level security;
-- No policies: users cannot see it.

-- ask_log: one row per question, for the limit of 20 a day. The question itself is not
-- stored, only that it was asked, about which company, and what happened.
create table public.ask_log (
  id bigint generated always as identity primary key,
  user_id uuid not null references auth.users (id) on delete cascade,
  symbol text not null references public.securities (symbol),
  asked_at timestamptz not null default now(),
  outcome text not null check (outcome in ('answered', 'declined', 'no_answer', 'budget')),
  llm_meta jsonb
);
create index ask_log_user_time on public.ask_log (user_id, asked_at);
alter table public.ask_log enable row level security;
create policy "read own questions" on public.ask_log
  for select to authenticated using (user_id = auth.uid());
-- Written only by the ask function with the service role.
