# Shortcuts for common tasks. Run "make <target>" from the repo root.
# Recipes must be indented with a tab character.

PY := worker/.venv/bin/python
SUPABASE := npx supabase

.PHONY: help setup dev web screenshots db-start db-stop test test-worker test-app test-db lint tick sync-local backtest secrets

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

web:  ## Preview the app in a browser at http://localhost:8082 (no phone needed)
	cd app && npm run web -- --port 8082

screenshots:  ## Save every screen, light and dark, to docs/img (run `make web` first)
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

sync-local:  ## Fill the local database with every US-listed stock and ETF (SEC + S&P 500 lists)
	cd worker && DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:54322/postgres .venv/bin/python -m tidings sync

backtest:  ## Run the Ideas backtest
	cd worker && .venv/bin/python -m tidings backtest

secrets:  ## Scan the repo history for leaked secrets (needs gitleaks installed)
	gitleaks git --redact .
