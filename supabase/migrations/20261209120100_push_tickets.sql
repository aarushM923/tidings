-- Push bookkeeping for Phase 4 (SPEC 10.5).
--
-- push_tickets: Expo answers each push with a ticket id per device. About 15 minutes
--   later the worker asks Expo for the receipts; one that says DeviceNotRegistered marks
--   that token invalid so nothing is sent to it again. Service role only.
-- register_push_token: the app calls this after the user allows notifications. A device
--   token belongs to one phone, so if another account used the phone before, the token
--   moves to the signed-in user. It also clears an old "invalid" mark.

create table public.push_tickets (
  ticket_id text primary key,
  token text not null,
  delivery_id bigint references public.deliveries (id) on delete cascade,
  created_at timestamptz not null default now(),
  checked_at timestamptz
);
create index push_tickets_unchecked on public.push_tickets (created_at) where checked_at is null;

alter table public.push_tickets enable row level security;
revoke all on public.push_tickets from anon, authenticated;
grant all on public.push_tickets to service_role;

create function public.register_push_token(p_token text, p_platform text)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  if auth.uid() is null then
    raise exception 'not signed in';
  end if;
  -- Expo tokens look like ExponentPushToken[...]; anything else is refused.
  if p_token !~ '^Expo(nent)?PushToken\[[A-Za-z0-9_-]+\]$' then
    raise exception 'not an Expo push token';
  end if;
  insert into public.push_tokens (token, user_id, platform)
  values (p_token, auth.uid(), p_platform)
  on conflict (token) do update
    set user_id = auth.uid(), platform = excluded.platform, invalid_at = null,
        created_at = now();
end;
$$;

revoke all on function public.register_push_token(text, text) from public, anon;
grant execute on function public.register_push_token(text, text) to authenticated;
