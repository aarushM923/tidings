-- Phase 6: usage metrics (SPEC 13).
--
-- Email unsubscribe links now leave a record in `consents`, so the metrics job can count the
-- unsubscribe rate. Only the unsubscribe function (service role) writes these rows.
alter table public.consents drop constraint consents_source_check;
alter table public.consents add constraint consents_source_check
  check (source in ('app', 'sms_keyword', 'unsubscribe_link'));

-- The metrics job looks up opened pushes by the message id the app logs.
create index app_events_name_time on public.app_events (name, at);
