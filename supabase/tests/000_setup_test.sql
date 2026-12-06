-- Smoke test: the database starts, migrations apply, and pgTAP works.
-- Row-level security tests for every user table are added in Phase 2.
begin;
select plan(1);
select has_extension('pgtap', 'pgTAP is installed');
select * from finish();
rollback;
