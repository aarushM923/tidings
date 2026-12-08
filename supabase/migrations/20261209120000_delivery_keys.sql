-- Delivery bookkeeping for Phase 4 (SPEC 10.2).
--
-- alert_level: a price move is one event per stock per day, but it alerts again at each
--   next multiple of the user's threshold (SPEC 9.2: 3%, 6%, 9%). The "never twice on the
--   same channel" rule therefore applies per level. A fall is stored as a negative level,
--   so a move that reverses during the day counts afresh. Every other kind uses level 0.
-- message_id: rows sent in one message share it, so a merged message of 3 alerts counts
--   once against the daily cap.
-- bundle_key: digests and weekly summaries have no single event; "digest:2026-12-09" makes
--   each one go at most once per user and channel.

alter table public.deliveries
  add column alert_level smallint not null default 0,
  add column message_id uuid,
  add column bundle_key text;

drop index public.deliveries_once;
create unique index deliveries_once on public.deliveries (user_id, event_id, channel, alert_level)
  where event_id is not null;
create unique index deliveries_bundle_once on public.deliveries (user_id, bundle_key, channel)
  where bundle_key is not null;
-- Push receipts and email webhooks find their row by the provider's id.
create index deliveries_provider on public.deliveries (provider_id) where provider_id is not null;
