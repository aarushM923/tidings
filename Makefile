# Shortcuts for common tasks. Run "make <target>" from the repo root.
# Recipes must be indented with a tab character.

PY := worker/.venv/bin/python
SUPABASE := npx supabase

.PHONY: help setup dev web web-sample screenshots db-start db-stop test test-worker test-app test-db lint tick sync-local app-env app-env-local hosted-email github-secrets backtest secrets metrics

help:  ## List the targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed 's/:.*## /\t/'

setup:  ## Install everything: worker venv, app packages, Supabase CLI
	python3.11 -m venv worker/.venv
	$(PY) -m pip install -q --upgrade pip
	$(PY) -m pip install -q -e "worker[dev]"
	npm install
	cd app && npm install

dev: db-start  ## Start local Supabase (needs Docker running) and the Expo dev server
	cd app && npx expo start --go --tunnel

app-env:  ## Point the app at the hosted Supabase: copy only the EXPO_PUBLIC_ lines of .env to app/.env
	@grep '^EXPO_PUBLIC_' .env > app/.env && echo "app/.env now points at the hosted project. Restart the Expo server."

github-secrets:  ## Copy the keys the scheduled jobs need from .env into GitHub Actions secrets
	$(PY) worker/scripts/copy_github_secrets.py

hosted-email:  ## Push only the sign-in email settings (6-digit code, code email) to the hosted project
	mkdir -p supabase/hosted-email/supabase/templates
	cp supabase/templates/code.html supabase/hosted-email/supabase/templates/code.html
	npx supabase config push --workdir supabase/hosted-email --remote=aalsmdqibcaeimsmqjaf

app-env-local:  ## Point the app at local Supabase (web preview only; a phone cannot reach 127.0.0.1)
	@printf 'EXPO_PUBLIC_SUPABASE_URL=http://127.0.0.1:54321\nEXPO_PUBLIC_SUPABASE_ANON_KEY=sb_publishable_ACJWlzQHlZjBrEguHvfOxg_3BJgxAaH\n' > app/.env && echo "app/.env now points at local Supabase. Restart the Expo server."

web:  ## Preview the app in a browser at http://localhost:8082 (no phone needed)
	cd app && npm run web -- --port 8082

web-sample:  ## Browser preview on sample data, signed in as a sample user (for screenshots)
	cd app && EXPO_PUBLIC_SAMPLE_DATA=1 npm run web -- --port 8082

screenshots:  ## Save every screen, light and dark, to docs/img (run `make web-sample` first)
	cd app && node scripts/screenshots.mjs

db-start:  ## Start the local Supabase stack in Docker
	$(SUPABASE) start

db-stop:  ## Stop the local Supabase stack
	$(SUPABASE) stop

test: test-worker test-app  ## Run worker and app tests (add test-db when Supabase is running)

test-worker:  ## Worker unit tests with coverage
	cd worker && .venv/bin/pytest --cov=tidings --cov-report=term-missing:skip-covered

test-app:  ## App tests (Jest)
	cd app && npx jest

test-db:  ## Row-level security tests against local Supabase
	$(SUPABASE) test db

lint:  ## ruff, mypy and the TypeScript type check and linter
	cd worker && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy
	cd app && npx tsc --noEmit && npx expo lint

tick:  ## Run one worker tick locally
	cd worker && .venv/bin/python -m tidings tick

backfill-prices:  ## Fill a year of daily closes for watched stocks in the hosted database (needs TIINGO_API_KEY)
	cd worker && .venv/bin/python -m tidings backfill

sync-local:  ## Fill the local database with every US-listed stock and ETF (SEC + S&P 500 lists)
	cd worker && DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:54322/postgres .venv/bin/python -m tidings sync --force

metrics:  ## Write reports/metrics.md from the hosted database (needs DATABASE_URL in .env)
	cd worker && .venv/bin/python -m tidings metrics --force

backtest:  ## Run the Ideas backtest
	cd worker && .venv/bin/python -m tidings backtest

secrets:  ## Scan the repo history for leaked secrets (needs gitleaks installed)
	gitleaks git --redact .
