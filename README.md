# Tidings

Tidings is an iPhone and Android app that tells investors, in plain English, what just
happened to the companies they follow: big price moves with the likely reason, earnings
results, major SEC filings, insider trades and changes to a company's risk factors. It sends
a few well-chosen alerts by notification, email or text, a morning briefing at 9:00 on
trading days, a daily digest and a weekly summary. Users can ask questions about a company and get answers drawn only from stored
facts, and can see a check-up of their own holdings. A separate Ideas tab publishes ten
stocks to research each month from a rules-based quality, value and momentum model, with a
public scoreboard of every pick. The first users are about 500 working professionals who
already invest.

Status: every phase is built. Launch waits on the owner's gates (app store accounts, email
domain, text approval, data license, price history and legal reviews). See
`docs/PROGRESS.md`.

| Watchlist | Updates | Company | Settings |
|---|---|---|---|
| ![Watchlist](docs/img/08-watchlist-light.png) | ![Updates](docs/img/09-updates-light.png) | ![Company](docs/img/10-company-light.png) | ![Settings](docs/img/17-settings-light.png) |

| An update and its source | Ideas | Scoreboard | Methodology |
|---|---|---|---|
| ![Update](docs/img/11-event-light.png) | ![Ideas](docs/img/13-ideas-preview-light.png) | ![Scoreboard](docs/img/15-scoreboard-light.png) | ![Methodology](docs/img/16-methodology-light.png) |

## Set up on a Mac

1. Install the tools: Python 3.11 (`brew install python@3.11`), Node.js LTS
   (`brew install node`), Docker Desktop (docker.com), and on your phone the Expo Go app.
2. Clone the repo: `git clone https://github.com/aarushM923/tidings.git && cd tidings`.
3. Run `make setup`. It makes the Python environment in `worker/.venv` and installs the
   worker, the app and the Supabase command line tool.
4. Create the accounts in `docs/GATES.md`, gate H1: Supabase, Finnhub, Anthropic and Expo.
   Gate H2 is the contact email SEC asks for.
5. Copy `.env.example` to `.env` and fill in the values. Every variable is explained in the
   file. Never commit `.env`.
6. Turn on the local secret scan: `brew install gitleaks`, then
   `git config core.hooksPath .githooks`.
7. Start Docker Desktop, then run `make dev`. It starts a local Supabase (database, sign-in
   and Edge Functions) and the app's dev server. Scan the QR code with your phone's camera
   to open the app in Expo Go.
8. To fill the local database with every US stock and fund, run `make sync-local`. To run
   the worker once, `make tick`.
9. To use the hosted database instead, push the migrations
   (`npx supabase db push`), run `make app-env`, and restart the dev server.
10. For the scheduled jobs on GitHub, run `make github-secrets` once.

No phone? `make web-sample` opens the app in a browser at http://localhost:8082 with
sample data.

## How it works

```
Finnhub, SEC EDGAR, Tiingo, FRED, OpenFIGI
        |
Python worker (GitHub Actions, every 15 minutes on weekdays)
  - turns data into events, each with a tier
  - writes summaries with an LLM, then checks them against the sources
  - sends alerts by push (Expo), email (Resend) and text (Twilio)
        |
Supabase (Postgres with row-level security, email-code sign-in, Edge Functions)
        |
Expo app (reads Supabase directly; holds no secret key)
```

- **Event tiers.** Every event gets a tier. Tier 1 (a price move past your threshold, an
  earnings result, a CEO change, a bankruptcy, an insider purchase of $1 million or more)
  is sent right away. Tier 2 (most 8-Ks, smaller insider buys, earnings in 2 days, risk
  factor changes) waits for the 7:00 daily digest. Tier 3 (analyst trends, insider sales)
  shows only in the app and the weekly summary.
- **The price-move ladder.** At the Normal setting a stock alerts at 3%, again at 6%, again
  at 9%, and never twice at the same level. A move that reverses starts a new count. Funds
  use half the threshold. Fewer is 5%, More is 2%.
- **Caps, quiet hours and merging.** At most 4 notifications, 4 instant emails and 2 texts
  a day per person; the rest go into the digest. Notifications and texts wait through quiet
  hours (21:00 to 7:00 by default) and then go as one message. Three or more alerts in one
  run become one message.
- **The grounding check.** The LLM gets numbered sources and must return the ids it used.
  The answer is rejected if it cites nothing, cites a source that does not exist, contains
  any number that is not in a cited source, is too long, or uses a banned word. It gets one
  retry; then a plain template is used instead. All LLM use shares a $20 monthly cap.
- **The Ideas model.** At each month-end, three scores for every S&P 500 stock outside
  Financials and Real Estate:

  ```
  quality  = trailing 12-month gross profit / total assets
  value    = trailing 12-month net income / market cap
  momentum = return from 12 months ago to 1 month ago
  z        = (x - mean) / standard deviation, after clipping at the 1st and 99th percentiles
  score    = (z_quality + z_value + z_momentum) / 3
  ```

  The 10 highest scores, at most 2 per sector, equal weight, held a month, 10 basis points
  of trading cost per side. Only SEC facts filed on or before the month-end are used.
- **The check-up.** From the shares a person enters, the value of each holding, what their
  funds hold (from the funds' SEC filings), and four facts: one company 20% or more of
  their money, one sector 40% or more, two funds overlapping 50% or more, and fund costs of
  0.50% a year or more.

Every number is explained in `docs/METHODOLOGY.md`.

## Backtest

The rules above were pre-registered on 2026-12-05, before any price data was pulled, and
have not changed. The backtest has not been run yet: it needs 15 years of daily prices
(gate H8). `make backtest` writes `reports/backtest.md` with the results for 2012 to 2019,
for 2020 to today (the holdout), and for the whole period, plus two robustness checks (a
top 20, and no sector cap). The table and a short reading of it go here once it has run,
whatever the result.

| Period | Annual return | SPY | Sharpe | Max drawdown | Monthly alpha (t) |
|---|---|---|---|---|---|
| 2012 to 2019 | not yet run | | | | |
| 2020 to today (holdout) | not yet run | | | | |
| 2012 to today | not yet run | | | | |

## Usage

From `reports/metrics.md`, written by `make metrics` every Monday. Signups, weekly active
users, 4-week retention and open rates fill in after launch.

## Limitations

- **Survivorship bias.** The backtest uses today's S&P 500 list for past years, so
  companies that failed or left the index are missing. That flatters the results.
- **Delayed runs.** GitHub can start scheduled jobs several minutes late, so an alert can
  arrive later than the move. Prices come from a 15-minute check, not a live feed.
- **Vendor data.** Free and low-cost data can be late, missing or wrong, and the display
  license is not settled (gate H7). Fund holdings are reported to the SEC 2 to 3 months
  late.
- **Summaries are not the source.** An LLM summary passes an automatic check of its numbers
  and sources, but it is still a summary. Every update links to the source document.

## Trading rule for Ideas

The owner does not trade a published pick in the 3 trading days before or after its
publication.

## Project structure

```
app/                Expo app
  app/              screens (Expo Router: one file per screen)
  src/              components, data loading, app state, theme
  __tests__/        Jest tests, including copy and contrast rules
worker/             Python worker
  tidings/          jobs: tick, earnings, digest, weekly, sync, ideas, scoreboard,
                    checkup, metrics; sec/, events/, llm/, delivery/, ideas/, funds/
  tests/            unit and integration tests with saved fixtures
  scripts/          scripts the owner runs on purpose (key check, review account)
supabase/
  migrations/       every schema change, with row-level security
  functions/        Edge Functions: delete-account, verify-phone, unsubscribe,
                    twilio-inbound, resend-webhook, open, ask
  tests/            row-level security tests (pgTAP)
docs/               progress, decisions, methodology, gates, legal pages, store listing,
                    interview notes
reports/            backtest and usage reports (generated)
.github/workflows/  CI and the scheduled jobs
```

## Running the tests

| Command | What it does |
|---|---|
| `make test` | Worker and app tests |
| `make test-db` | Row-level security tests (needs `make db-start`) |
| `make lint` | ruff, mypy (strict), the TypeScript type check and the app linter |
| `make secrets` | Scans the whole git history for leaked keys |

Tests never call an outside service: SEC, Finnhub, the LLM, Resend, Twilio and Expo are
replaced by saved fixtures and fakes. CI runs them all on every push.
