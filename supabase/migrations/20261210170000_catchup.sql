-- Catch-up for newly watched stocks (2026-12-09). The worker fills a stock's history,
-- analyst ratings, next earnings date, yearly SEC numbers and recent filings the first time
-- anyone watches it, then stamps caught_up_at so it is done once, not on every tick.
-- Only the worker (service role) writes this column; the app never reads it.
alter table public.securities add column caught_up_at timestamptz;
