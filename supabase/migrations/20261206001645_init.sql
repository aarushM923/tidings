-- Phase 0: empty starting migration. The tables in SPEC section 7 arrive in Phase 2.
-- pgTAP is the Postgres testing extension used by supabase/tests (row-level security tests).
create extension if not exists pgtap with schema extensions;
