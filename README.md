# Tidings

Tidings is an iPhone and Android app that tells investors, in plain English, what just
happened to the companies they follow: big price moves with the likely reason, earnings
results, major SEC filings and insider trades. It sends a few well-chosen alerts by push,
email or text, a daily digest and a weekly summary. A separate Ideas tab publishes ten
stocks to research each month from a rules-based quality, value and momentum model, with a
public scoreboard of every pick. The first users are about 500 working professionals who
already invest.

Status: Phase 0 (scaffold). See `docs/PROGRESS.md`.

## Set up on a Mac

1. Install Python 3.11, Node.js (LTS) and Docker Desktop.
2. Clone this repo and run `make setup` (installs the worker, the app and the Supabase CLI).
3. Copy `.env.example` to `.env` and fill in the keys (see `docs/GATES.md`, gate H1).
4. Turn on the local secret scan: `git config core.hooksPath .githooks`.
5. Run `make dev`. Scan the QR code with the Expo Go app on your phone.

## Commands

| Command | What it does |
|---|---|
| `make dev` | Starts the local database and the app's dev server |
| `make test` | Runs the worker and app tests |
| `make test-db` | Runs the row-level security tests (needs `make db-start`) |
| `make lint` | Lint and type checks for the worker and the app |
| `make tick` | Runs one worker tick |

## Project structure

```
app/        Expo app (Expo Router screens in app/app, shared code in app/src)
worker/     Python worker run by GitHub Actions on a schedule
supabase/   Database migrations, Edge Functions and row-level security tests
docs/       Progress, decisions, methodology, gates and legal pages
reports/    Generated backtest and usage reports
```

## Trading rule for Ideas

The owner does not trade a published pick in the 3 trading days before or after its
publication.
