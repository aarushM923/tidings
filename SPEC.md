# Tidings: build specification

Source: `Tidings build specification.pdf` (Dec 5, 2026). This file is a Markdown transcription; if they differ, the PDF wins, except for sections marked "added after the PDF", where this file is the source.

Dec 5, 2026 · EM

## Summary

Tidings is an iPhone and Android app that tells people, in plain English, what just happened to the companies they follow, and suggests stocks to research from a rules-based model with a public track record. The first users are about 500 friends of the owner's dad: working professionals aged roughly 40 to 65 who already invest.

What a user does:

1. Downloads the app and registers with name and email, confirmed by a 6-digit code.
2. Adds stocks to a watchlist.
3. Chooses how to get updates: email, text, or both. In-app push notifications are on top of that.
4. Gets an alert when something important happens, a daily digest and a weekly summary, and browses the Ideas tab.

This file is the complete brief. Claude Code should build the whole project from it, stopping only at the human gates in section 2. "Tidings" is a working name stored in one constant (`APP_NAME`) in the app and the worker, so it can change later.

## 1. Instructions for Claude Code

Read this whole file before writing any code. Then:

1. Create `CLAUDE.md` in the repo root with the rules in 1.1, plus `docs/PROGRESS.md` (what is done, what is next, open questions) and `docs/DECISIONS.md` (one line per decision with its reason).
2. Before Phase 0 code, check the current docs, prices and terms of every external service in section 8. They change often. Log every difference from this spec in `docs/DECISIONS.md`. If an endpoint this spec treats as free is now paid, stop and ask.
3. Work through the phases in section 13 in order. Do not start a phase until the previous phase's acceptance checks pass.
4. At the end of every phase: run the full test suite, lint and type checks, update `docs/PROGRESS.md`, commit, push, and write the owner a short summary of what was built and how to see it on his phone.
5. Keep going without asking unless you hit a human gate (section 2) or a decision this spec does not cover. When something is ambiguous, pick the option that keeps the acceptance targets in section 3 true and the Ideas rules in 11.6 intact, log it in `docs/DECISIONS.md`, and continue.
6. Start the slow gates (H3 texting registration, H4 app store accounts) during Phase 0 so their approvals run in parallel with the build.
7. If a step fails three times in a row, stop, write what you tried in `docs/PROGRESS.md`, and ask.

### 1.1 Rules for CLAUDE.md

- Mobile app: TypeScript in strict mode, Expo (current SDK), Expo Router. Worker: Python 3.11 with type hints everywhere. Edge functions: TypeScript on Supabase.
- Every calculation (percent moves, thresholds, caps, factor math, backtest statistics, scoreboard returns, metrics) has a unit test with a hand-checked expected value.
- Tests never call a real outside service: Finnhub, SEC, Tiingo, FRED, the LLM, Resend, Twilio or Expo push. Use saved fixtures and fakes. Live calls happen only in scripts the owner runs on purpose.
- Secrets live only in `.env` files that are in `.gitignore`, and in GitHub Actions secrets. Commit `.env.example` with every variable name and no values. The Supabase service-role key never goes in the mobile app.
- Small commits with plain English messages, for example "Add Form 4 parser with fixture tests". No emoji.
- Never add Co-Authored-By lines, "Generated with Claude Code", or any mention of Claude in commits, pull requests, code comments or the README.
- Ask before: spending money beyond section 16, deleting files, sending any email, text or push to anyone other than the owner, and submitting anything to Apple, Google, Twilio or a carrier.
- The owner is new to Python and the terminal. Before running a command, say in one line what it does. Comment any code that is not obvious. He must be able to explain every part of this project in an interview.
- All text a user sees follows the copy rules in 12.4.
- The Ideas rules in 11.6 are hard constraints. Never pick or rank ideas from a user's watchlist or any other personal data.

## 2. Human gates

Claude Code stops at each gate and tells the owner exactly what to do. Everything else it does on its own.

| Gate | When | What the owner does |
|---|---|---|
| H1. Accounts and keys | Start of Phase 0 | Create a Supabase project, a Finnhub key, an Anthropic API key and an Expo account. Put the keys in `.env` and GitHub Actions secrets |
| H2. SEC contact | Start of Phase 0 | Give the email address that goes in the SEC User-Agent header |
| H3. Texting registration | Phase 0 (approval can take weeks) | Create a Twilio account, buy a toll-free number, and submit toll-free verification using the text Claude Code drafts |
| H4. App store accounts | Phase 0 | Enroll in the Apple Developer Program ($99 a year) and Google Play Console ($25 once) |
| H5. Domain and email | Start of Phase 4 | Buy a domain (about $12 a year), add the DNS records Resend shows, and move to Resend Pro once sends pass 100 a day |
| H6. Design review | End of Phase 1 | Approve screenshots of every screen or send changes |
| H7. Data license | Before Phase 9 | Read `docs/DATA_LICENSING.md` and pick an option (8.4) |
| H8. Price history | Start of Phase 7 | Approve one month of Tiingo Power ($30) for the price backfill, or pick another source |
| H9. Backtest review | End of Phase 7 | Read `reports/backtest.md` and decide whether Ideas launches |
| H10. Legal review | Before `IDEAS_ENABLED=true` | Have a securities lawyer read the Ideas tab and its disclaimers, then flip the flag |
| H11. Launch | Phase 9 | Send the TestFlight and Play testing invites to the first users |
| H12. Check-up legal review | Before `CHECKUP_ENABLED=true` | Have a securities lawyer read the portfolio check-up screen and its copy (section 19), then flip the flag |

## 3. Acceptance targets

The owner's resume will say these five things. The project is done only when each one is literally true and provable from the repo. Numbers in brackets get filled from `reports/metrics.md` after launch, never estimated.

| # | Resume line | Proof required |
|---|---|---|
| R1 | Built and launched Tidings, a React Native app that sends plain-English updates on the companies investors follow; [N] users, [M] weekly active | App live in TestFlight and Google Play testing; `reports/metrics.md` shows signups, weekly active users and 4-week retention computed from logged events |
| R2 | Built an event pipeline over SEC EDGAR filings, earnings and price data that scores each event's importance and routes it to push, email or text | Events from all four sources in the database; tier rules unit-tested; deliveries logged per channel |
| R3 | Used an LLM to summarize filings and explain price moves, grounded in source text with automated citation checks | Every summary stores the source ids it used; tests prove an ungrounded answer is rejected |
| R4 | Backtested a quality, value and momentum stock model from 2012 to today with a pre-registered out-of-sample test, and published monthly picks with a live public scoreboard | `reports/backtest.md`, the methodology screen and the scoreboard screen |
| R5 | Kept alerts useful with a materiality filter, per-user caps and quiet hours; [X]% of push alerts opened | Cap and quiet-hour tests pass; `reports/metrics.md` shows the open rate |

## 4. Goals and non-goals

Goals:

- Correct numbers first. Every number shown traces to a source row with a timestamp, and every summary links to its source.
- Calm. Few notifications, each one worth opening. A user who gets spammed deletes the app.
- Easy to read for people aged 40 to 65: large type, high contrast, plain words.
- Near-zero running cost for 500 users (section 16).
- Code a reviewer can understand in 15 minutes.

Non-goals for v1:

- No trading, no brokerage linking, no cost basis. The watchlist holds tickers only. Share counts are optional and used only by the portfolio check-up (section 19, added after the PDF).
- No personalized buy or sell advice of any kind (11.6). The check-up in section 19 states facts about a user's own holdings and never says buy, sell or switch.
- No intraday charts. Daily closes only.
- No stocks listed only on non-US exchanges. US-listed Indian ADRs are in scope.
- No social features, no paid tiers, no web app (except static privacy and terms pages).
- Extra ideas go to `docs/IDEAS.md`, not into code.

## 5. Architecture

A Python worker on a GitHub Actions schedule pulls data, turns it into events and sends alerts. Supabase holds everything. The Expo app reads from Supabase directly, protected by row-level security. Small Supabase Edge Functions handle the few actions that need a secret.

*Diagram (an image in the PDF), titled "The worker turns data into events; the app only reads Supabase" (system architecture · 8 parts). Its 8 parts:*

1. **Finnhub**: Prices, news, earnings (feeds the Python worker)
2. **SEC EDGAR**: Filings, Form 4, XBRL (feeds the Python worker)
3. **Tiingo and FRED**: Backtest history (feeds the Python worker)
4. **LLM (Haiku-class)**: Writes summaries and reasons; Checked against sources (two-way link with the Python worker)
5. **Python worker**: GitHub Actions, every 15 min; Builds events and tiers; Scores ideas, sends alerts
6. **Supabase**: Postgres, row-level security; Auth by email code; Edge Functions (the worker "writes" to it)
7. **Delivery**: Expo Push, Resend, Twilio; Push, email and text (the worker hands it alerts; it sends "alerts" to the Expo app)
8. **Expo app**: iPhone and Android; Watchlist, Updates, Ideas (two-way link with Supabase labeled "reads, RLS")

Data flows into the worker, which writes to Supabase and sends alerts; the app never calls a vendor or holds a secret.

Stack:

- **App:** Expo (current SDK), React Native, TypeScript, Expo Router, `@supabase/supabase-js` with sessions in `expo-secure-store`, `expo-notifications`, `react-native-svg` for hand-drawn charts (no chart library), `expo-font`.
- **Database and auth:** Supabase Postgres with Auth (email one-time code), row-level security on every table, Edge Functions in TypeScript. Local development with the Supabase CLI; schema changes only through files in `supabase/migrations/`.
- **Worker:** Python 3.11, `httpx`, `pydantic` v2, `psycopg` 3 with plain SQL, `pandas`, `numpy`, `scipy`, `lxml`, `beautifulsoup4`, `exchange_calendars` for NYSE holidays, the Anthropic SDK, `pytest`, `respx`, `ruff`, `mypy`. `statsmodels` is a test-only dependency for cross-checks.
- **Scheduling:** GitHub Actions cron in a public repo (unlimited free minutes on public repos). The worker checks the time in America/New_York and the NYSE calendar itself, so daylight saving and holidays are handled in code, not in cron. GitHub can start scheduled runs several minutes late; that is accepted for v1 and written in `docs/METHODOLOGY.md`. Logs never print a user's name, email or phone.
- **LLM:** one provider behind `worker/tidings/llm/client.py`, default a Claude Haiku-class model, temperature 0, JSON output validated with pydantic, plus a `FakeLLM` for tests.
- **Delivery:** Expo Push Service for push, Resend for email, Twilio Programmable Messaging and Twilio Verify for text.
- **Edge Functions:** `verify-phone` (start and check), `delete-account`, `unsubscribe` (one-click email links), `twilio-inbound` (STOP, START, HELP), and in Phase 10 `ask`.

## 6. Repository layout

```
tidings/
  CLAUDE.md
  SPEC.md                      # this file
  README.md
  Makefile                     # make dev, make test, make lint, make tick, make backtest
  .env.example
  app/                         # Expo app
    app/                       # Expo Router screens (section 12)
      (onboarding)/            # welcome, name-email, code, add-stocks, delivery, phone, notifications
      (tabs)/                  # watchlist, updates, ideas, settings
      company/[symbol].tsx
      event/[id].tsx
      ideas/[pickId].tsx
      ideas/scoreboard.tsx
      ideas/method.tsx
    src/
      config.ts                # APP_NAME, feature flags
      theme/                   # tokens, type scale, fonts (12.3)
      components/              # Row, PriceChange, LineChart, Rule, Button, Field, Disclaimer
      lib/supabase.ts
      lib/queries.ts
      lib/analytics.ts
    __tests__/
  worker/
    pyproject.toml
    tidings/
      __main__.py              # CLI: tick, earnings, digest, weekly, sync, ideas, scoreboard, backtest, metrics
      config.py
      db.py
      market/                  # MarketData interface + finnhub.py, tiingo.py, fake.py
      sec/                     # edgar.py, form4.py, filing_text.py, xbrl.py
      universe/                # securities.py, sp500.py, adrs.py
      events/                  # prices.py, news_filter.py, earnings.py, filings.py, insiders.py, analyst.py, tiers.py
      llm/                     # client.py, prompts.py, grounding.py
      delivery/                # dispatch.py, caps.py, push.py, email.py, sms.py, digest.py, weekly.py, templates/
      ideas/                   # factors.py, portfolio.py, backtest.py, stats.py, publish.py, scoreboard.py, evidence.py
      metrics.py
    tests/
      fixtures/                # saved Finnhub JSON, SEC JSON, 8-K HTML, Form 4 XML, XBRL companyfacts, Wikipedia S&P page
      unit/
      integration/
  supabase/
    migrations/
    functions/                 # verify-phone, delete-account, unsubscribe, twilio-inbound, ask
    tests/                     # row-level security tests
    seed.sql
  reports/                     # backtest.md, metrics.md (generated)
  docs/
    PROGRESS.md, DECISIONS.md, METHODOLOGY.md, DATA_LICENSING.md, INTERVIEW_NOTES.md, IDEAS.md
    img/                       # screenshots
    legal/                     # privacy.md, terms.md, sms-terms.md
  .github/workflows/
    ci.yml, tick.yml, daily.yml, weekly.yml, monthly.yml
```

## 7. Data model

All timestamps are stored in UTC and shown in the user's time zone (default America/New_York). Money is `numeric`, never float.

**User tables**

- `profiles`: `id` (uuid, = auth user id), `name`, `email`, `phone` (E.164, nullable), `phone_verified_at`, `email_on` (bool, default true), `instant_email_on` (bool, default true), `sms_on` (bool, default false), `push_on` (bool, default true), `digest_on` (default true), `weekly_on` (default true), `sensitivity` (fewer, normal, more; default normal), `timezone` (default America/New_York), `quiet_start` (default 21:00), `quiet_end` (default 07:00), `created_at`, `last_seen_at`.
- `consents`: `user_id`, `kind` (sms, email), `granted` (bool), `text_version`, `text_shown` (the exact words), `at`, `source` (app, sms_keyword).
- `watchlist_items`: `user_id`, `symbol`, `added_at`. Primary key (`user_id`, `symbol`). At most 50 per user.
- `push_tokens`: `user_id`, `token`, `platform`, `created_at`, `invalid_at`.
- `app_events`: `id`, `user_id`, `name` (app_open, view_company, view_event, view_idea, notification_open, email_click), `props` (jsonb), `at`.

**Market tables**

- `securities`: `symbol` (primary key), `name`, `short_name` (suffixes removed, used by the news filter), `cik`, `kind` (stock, etf, adr), `exchange`, `sector` (GICS, from the S&P list), `in_sp500` (bool), `active`, `updated_at`.
- `quotes_daily`: `symbol`, `date`, `close`, `prev_close`, `fetched_at`. Primary key (`symbol`, `date`). Keep 2 years in Postgres; the 15-year backfill lives in local Parquet files under `worker/data/` (gitignored) to stay inside Supabase's free storage.
- `news_items`: `id`, `symbol`, `headline`, `source_name`, `url`, `published_at`, `vendor_id`. Never store article bodies.
- `filings`: `accession` (primary key), `cik`, `symbol`, `form` (8-K, 6-K, 4, 10-Q, 10-K, 20-F), `filed_at`, `items` (text array, 8-K item numbers), `url`, `text_excerpt` (first 20,000 characters of the main document, for summaries).

**Event and delivery tables**

- `events`: `id`, `symbol`, `kind` (price_move, earnings_upcoming, earnings_result, filing_8k, filing_6k, insider_buy, insider_sell, analyst_trend, risk_factors_changed), `tier` (1, 2, 3), `occurred_at`, `title` (one line, for lists), `summary` (one or two sentences), `source_urls` (text array), `payload` (jsonb: the numbers behind the text), `dedupe_key` (unique), `llm_meta` (jsonb: model, prompt_version, source ids used, input hash), `created_at`, `updated_at`.
- `user_alert_state`: `user_id`, `symbol`, `date`, `direction` (up, down), `last_level` (int). Tracks which multiple of a user's threshold they were already alerted for (9.2).
- `deliveries`: `id`, `user_id`, `event_id` (nullable), `bundle` (digest, weekly, merged_alert, ideas; nullable), `channel` (push, email, sms), `status` (queued, held_quiet, sent, failed, capped), `provider_id`, `queued_at`, `sent_at`, `opened_at`, `clicked_at`, `error`. Unique (`user_id`, `event_id`, `channel`) where `event_id` is not null. Rows older than 180 days are deleted.
- `job_runs`: `job`, `started_at`, `finished_at`, `ok`, `stats` (jsonb). Used to skip work that already ran and to show health.

**Check-up tables:** `holdings`, `fund_holdings`, `fund_fees` and `checkup_results`, defined in 19.4.

**Ideas tables**

- `fundamentals`: `cik`, `concept`, `period_start`, `period_end`, `fiscal_period` (Q1, Q2, Q3, FY), `value`, `form`, `filed_at`, `accession`. Only the concepts in 11.3.
- `factor_scores`: `as_of` (month-end date), `symbol`, `quality`, `value`, `momentum` (raw), `z_quality`, `z_value`, `z_momentum`, `composite`, `rank`.
- `picks`: `id`, `month` (first day of month), `published_on`, `symbol`, `rank`, `entry_price`, `composite`, `evidence` (jsonb, 11.5), `explanation` (text), `exit_price`, `retired_on`.
- `scoreboard_daily`: `date`, `portfolio_index`, `spy_index` (both start at 100 at the first publication).
- `backtest_runs`: `id`, `run_at`, `params` (jsonb), `metrics` (jsonb), `monthly` (jsonb: every month's holdings and returns).

**Row-level security**

- A user can read and update only their own row in `profiles`, `consents`, `watchlist_items`, `push_tokens`, `user_alert_state`, and read only their own `deliveries`. They can insert their own `app_events`.
- `securities`, `quotes_daily`, `news_items`, `filings`, `events`, `picks` and `scoreboard_daily` are readable by any signed-in user and writable only by the service role. `picks` rows are hidden from users while `IDEAS_ENABLED` is false (a policy that reads a `settings` table row).
- `fundamentals`, `factor_scores`, `backtest_runs` and `job_runs` are service-role only.
- `supabase/tests/` proves user A cannot read or change user B's rows in every user table.

## 8. Data sources

SEC EDGAR is public data and carries most of the app. Prices and news come from vendors whose licenses limit display to other people, so market data sits behind one interface (`worker/tidings/market/`) and the provider can be swapped by changing one file.

| Source | Used for | Limits (check in Phase 0) | Cost |
|---|---|---|---|
| Finnhub | Live quotes, company news, earnings calendar with estimates and actuals, analyst recommendation trends, company profile | Free key: about 60 calls a minute; stock candles are premium; license is personal use | Free key for building; display license decided at H7 |
| SEC EDGAR | Ticker to CIK map, filings list per company, 8-K, 6-K and Form 4 documents, XBRL fundamentals | User-Agent with a contact email; stay at or under 5 requests a second | Free, public data |
| Tiingo | 15-year daily adjusted prices for the backtest, fetched once | Free plan too small (500 symbols a month); Power plan for one month | $30 once (H8) |
| FRED | 3-month Treasury bill rate (DTB3) for Sharpe ratios | 120 requests a minute | Free |
| Wikipedia | S&P 500 constituents and GICS sectors | Parse the table, keep a fixture, refresh weekly | Free |
| SEC N-PORT and fund prospectus XBRL | Fund holdings and expense ratios for the check-up (19.3) | Same SEC limits as EDGAR | Free, public data |
| OpenFIGI | Matching fund holdings (CUSIP or ISIN) to tickers for the check-up (19.3) | Free with rate limits; check current terms | Free |

### 8.1 Finnhub endpoints

- `/quote`: current price, previous close, day change. One call per symbol.
- `/company-news?symbol=&from=&to=`: headlines for the news filter (9.3).
- `/calendar/earnings?from=&to=&symbol=`: dates, EPS and revenue estimates and actuals.
- `/stock/recommendation`: monthly analyst counts (strong buy, buy, hold, sell, strong sell).
- `/stock/profile2`: name and exchange for securities missing from the SEC list.
- Rate limiter: 55 calls a minute shared across the whole worker run, retry 429 and 5xx with exponential backoff (3 tries), cache company news per symbol for 10 minutes. Never log the key.

### 8.2 SEC EDGAR

- `https://www.sec.gov/files/company_tickers.json` for ticker, name and CIK.
- `https://data.sec.gov/submissions/CIK##########.json` per watched company for new filings (form, accession, filing date, 8-K items, primary document).
- Filing documents under `https://www.sec.gov/Archives/edgar/data/<cik>/<accession>/`. Form 4 is parsed from its XML; 8-K and 6-K from the main HTML document, text extracted with boilerplate and exhibit indexes removed.
- `https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json` for fundamentals (11.3). Keep the `filed` date of every fact.
- Send `User-Agent: Tidings <owner email from .env>`. Cache every downloaded document under `worker/data/cache/sec/` so reruns never fetch twice.

### 8.3 Universe

- `securities` holds every ticker in the SEC list plus the S&P 500 flags and sectors. Users can watch any US-listed stock or ETF.
- Indian ADRs seeded as suggestions during onboarding: INFY, HDB, IBN, WIT, RDY, MMYT. They file 6-K reports instead of 8-Ks (9.1).
- The worker only polls the watched universe: every symbol on any watchlist, every current pick, plus SPY and QQQ. If that passes 700 symbols, price polling drops to every 30 minutes and the decision is logged.

### 8.4 Data license (gate H7)

Showing vendor prices and headlines to 500 people is redistribution, and the vendors' standard plans do not cover it. Finnhub's published plans are personal use, and Tiingo's plans are internal use with redistribution sold separately. During Phase 0, Claude Code researches current display-license options and prices (at least Finnhub, Massive, Tiingo, Twelve Data, Financial Modeling Prep, Alpaca and Nasdaq Data Link) and writes `docs/DATA_LICENSING.md` with a table and a recommendation. The owner picks before launch. Rules that hold whatever he picks:

- Headlines are shown with the source name and a link out. Article text is never copied.
- Prices on screen carry an "as of" time and, if the provider requires it, its attribution line.
- Anything derived only from SEC filings needs no license.

## 9. Event pipeline

Every source turns into rows in `events`, each with a tier that decides how loudly it reaches people. Tier 1 alerts right away (section 10). Tier 2 waits for the daily digest. Tier 3 appears only in the app and the weekly summary.

### 9.1 Event kinds and tiers

| Kind | Trigger | Tier | Text comes from |
|---|---|---|---|
| `price_move` | Day change crosses the user's threshold (9.2) | 1 | Numbers + LLM reason (9.4) |
| `earnings_result` | Finnhub calendar shows actual EPS for a watched symbol | 1 | Template from numbers |
| `filing_8k` | New 8-K | By item (table below) | LLM summary of the filing (9.4) |
| `filing_6k` | New 6-K from an ADR | 2 | LLM summary |
| `insider_buy` | Form 4, open-market purchase (code P), total of $100,000 or more | 2; 1 if $1,000,000 or more, or the buyer is the CEO or CFO | Template |
| `insider_sell` | Form 4, open-market sale (code S), total of $1,000,000 or more | 3 | Template, says if the sale was under a 10b5-1 plan |
| `earnings_upcoming` | Earnings date 2 trading days away | 2 | Template with estimates |
| `analyst_trend` | New monthly recommendation counts | 3 | Template: "Analysts: 32 buy, 8 hold, 1 sell (last month 30, 9, 2)" |
| `risk_factors_changed` | New 10-Q or 10-K whose risk section changed (Phase 10) | 2 | LLM summary of the diff |

8-K item tiers. A filing's tier is the most urgent tier among its items. Item 9.01 (exhibits) is ignored.

| Item | Meaning | Tier |
|---|---|---|
| 1.03 | Bankruptcy or receivership | 1 |
| 2.01 | Acquisition or sale of assets completed | 1 |
| 2.05 | Restructuring or layoffs | 1 |
| 3.01 | Delisting notice | 1 |
| 4.02 | Past financial statements can no longer be relied on | 1 |
| 5.02 | Officer or director change | 1 if the text names the CEO, CFO or President; else 2 |
| 1.01, 1.02 | Material agreement signed or ended | 2 |
| 2.06 | Impairment | 2 |
| 4.01 | Auditor change | 2 |
| 8.01 | Other events | 2 |
| 2.02 | Results (linked to the earnings event instead) | 3 |
| 2.03, 5.03, 5.07, 7.01 | Debt, bylaws, shareholder votes, Reg FD | 3 |

Earnings result text: "Beat the EPS estimate by 8% ($1.52 vs $1.41). Revenue $94.9B vs $94.3B expected." Surprise = (actual − estimate) / |estimate|. Use "beat" above +1%, "missed" below −1%, "matched" in between.

### 9.2 Price moves

The idea comes from Eshita's alert app: alert at a threshold, then again at each next multiple of it, so a stock falling 3%, then 6%, then 9% in one day sends three alerts and no more.

- Day change = (price − previous close) / previous close, from `/quote`, during market hours only (9:30 to 16:15 New York time on NYSE trading days).
- Thresholds by sensitivity setting: fewer = 5% for stocks and 2.5% for ETFs; normal = 3% and 1.5%; more = 2% and 1%.
- The worker keeps one `price_move` event per symbol per trading day, updated in place with the latest change and the day's largest move.
- For each user watching the symbol, level = floor(|change| / threshold). Alert when level ≥ 1 and level > `user_alert_state.last_level` for that day and direction, then store the new level. A move that reverses direction starts a new count.
- Unit tests with hand-checked values: 2.99% at normal sends nothing; 3.00% sends level 1; 6.10% after level 1 sends level 2; 5.9% after level 1 sends nothing; an ETF at 1.6% sends at normal.

### 9.3 News filter

Also adapted from Eshita's app, which kept only headlines that name the company or its ticker, cutting the sector stories vendors tag to every company.

- Short name = company name with these removed: Inc, Inc., Corp, Corporation, Co, Company, Ltd, plc, Holdings, Group, Class A, Class B, ADR, and a leading "The".
- Keep a headline only if it contains the short name as whole words, or the ticker as a whole word when the ticker has 3 or more letters, or `$TICKER` or `(TICKER)` for shorter tickers. This avoids matching "IT" or "ON" in ordinary sentences.
- Dedupe: lowercase, strip punctuation, and drop a headline whose word set has Jaccard similarity of 0.8 or more with an earlier one. Keep the earliest.
- Keep at most 5 headlines per symbol per day.

### 9.4 LLM summaries with grounding

Every LLM call gets numbered sources and must return JSON `{"text": string, "source_ids": [int]}`.

Grounding check in `llm/grounding.py`:

1. `source_ids` is non-empty and every id exists in the input. Exception: the exact no-news sentence below may have an empty list.
2. Every number in `text` (regex for numbers, percents and dollar amounts) appears in a cited source or in the structured facts passed in.
3. Length is within the limit.

On failure, retry once with the error appended. On a second failure, use the template fallback ("AAPL is down 6.2% today." or "New 8-K filed: Item 5.02, officer change.") and log it. Store model, prompt version, cited ids and an input hash in `events.llm_meta`.

`PRICE_WHY_V1`:

> You explain stock moves to busy investors. {name} ({symbol}) is {up or down} {pct}% today. Below are numbered news headlines from the last 36 hours. If one or more clearly explains the move, write one sentence under 25 words naming the cause, and list the headline numbers you used. If none clearly explains it, return the text "No clear news explains this move yet." and an empty list. Use only the headlines. No predictions, no advice, no words like soared or plunged. Return JSON with fields text and source_ids.

`FILING_SUMMARY_V1`:

> Summarize this SEC filing for an investor in at most 2 sentences and 45 words. Say what happened and include any number that matters: dollar amounts, dates, names of executives. The filing is split into numbered paragraphs. Use only those paragraphs. No opinions and no predictions. Return JSON with fields text and source_ids, where source_ids are the paragraph numbers you used.

### 9.5 Schedule

All times are New York time. The worker decides what is due; the cron files only wake it up.

| Job | When | What it does |
|---|---|---|
| `tick` | Every 15 minutes, 6:00 to 22:00, weekdays | Prices (market hours only), news for symbols that moved, new filings for watched companies, Form 4s, then dispatch of tier 1 events |
| `earnings` | 7:00, 17:00 and 20:30 on weekdays | Earnings calendar: upcoming and results |
| `digest` | 7:00 on weekdays | Daily digest emails |
| `weekly` | Saturday 9:00 | Weekly summary emails and push |
| `sync` | Sunday 3:00 | Refresh securities, S&P 500 list, analyst trends (monthly change only) |
| `ideas` | First Monday of the month, 6:00 | Score and publish picks (11.5) |
| `scoreboard` | 17:30 on trading days | Update pick returns |
| `metrics` | Monday 8:00 | Write `reports/metrics.md` |

Every job is idempotent: running it twice creates no duplicate events or sends, enforced by `dedupe_key` and the unique index on `deliveries`.

## 10. Delivery

At signup the user answers "How should we reach you?" with Email, Text, or Both. Push is a separate switch that turns on when they allow notifications. Everything can be changed in Settings.

### 10.1 What goes where

| What | Push | Email | Text |
|---|---|---|---|
| Tier 1 event | Yes | Yes, right away, if instant emails are on (default on) | Yes, if text is on |
| Daily digest | No | Weekdays 7:00, only if there is at least one tier 1 or 2 item since the last digest | No |
| Weekly summary | "Your weekly summary is ready" | Saturday 9:00 | No |
| New monthly ideas (once `IDEAS_ENABLED`) | One push | Inside the weekly email | No |

### 10.2 Caps, quiet hours and merging

- Per user per day: at most 4 pushes, 4 instant emails and 2 texts. Anything past a cap is marked `capped` and goes into the next digest.
- Quiet hours (default 21:00 to 7:00 in the user's time zone): push and text are held, then sent at the end of quiet hours as one merged message. Email is not held.
- If one dispatch run has 3 or more tier 1 events for the same user, send one merged message ("3 updates: AAPL down 6.2%, MSFT 8-K, NVDA earnings beat") instead of three.
- The same event never goes twice on the same channel (unique index).
- Tests with hand-checked cases: the 4th push sends and the 5th is capped; 20:59 sends, 21:00 is held, 6:59 is held, 7:00 sends; a held message and a new one at 7:00 merge into one.

### 10.3 Email (Resend)

- From `Tidings <updates@<domain>>`. HTML plus a plain-text part. Simple table layout that follows the design system in 12.3: serif headings, no images, no buttons except one link.
- Headers: `List-Unsubscribe` and `List-Unsubscribe-Post` for one-click unsubscribe, handled by the `unsubscribe` Edge Function with a signed token. Footer: "Change what you get" (opens the app's settings) and "Unsubscribe".
- Daily digest layout, per company with news: name and ticker, close and day change, then each event as one line with its source link. Then "Earnings this week" and one market line for SPY and QQQ.
- Weekly summary layout, per watched company: the week's change, the week's events, the analyst trend and insider activity. Then the Ideas section when enabled.
- Resend webhooks record delivered, opened, clicked and bounced into `deliveries`. A hard bounce turns `email_on` off.
- Until gate H5, email goes to the console only.

### 10.4 Text (Twilio)

- Until the toll-free number is verified (H3), the SMS channel is a console fake and the Text option is shown but explained as "coming soon".
- Phone numbers are confirmed with Twilio Verify before any alert text is sent.
- Consent is a separate unchecked checkbox, never bundled with other terms. Exact text (version `sms-v1`): "Text me alerts about stocks on my watchlist. Up to 2 texts a day. Msg and data rates may apply. Reply STOP to cancel, HELP for help." Store it in `consents` with the time.
- The first text confirms the opt-in and repeats the STOP and HELP line.
- The `twilio-inbound` Edge Function handles STOP, UNSUBSCRIBE, CANCEL, END, QUIT (turn `sms_on` off), START and UNSTOP (turn it back on) and HELP (reply with a short help line and the support email). Verify Twilio's signature on every request.
- Message format, one segment of 160 characters or fewer, no links: "Tidings: AAPL down 6.2% today. Likely cause: iPhone forecast cut. Open the app for details."

### 10.5 Push (Expo)

- Ask for notification permission only after a screen that explains what they will get (12.2), never on first launch.
- Store one token per device. Check Expo push receipts and mark tokens that error with `DeviceNotRegistered` as invalid.
- Title: "AAPL down 6.2%". Body: the one-line reason. Tapping opens `tidings://event/<id>`, logged as `notification_open`.

## 11. Ideas tab

Once a month the app publishes 10 stocks to research, picked by fixed rules with long academic support (quality, value, momentum), each with an evidence card, and keeps a public scoreboard of every pick against the S&P 500. Rules choose the stocks. The LLM only writes explanations. Everything in 11.3 and 11.4 was pre-registered on 2026-12-05, before any data was pulled: do not change it after seeing results. If a change is unavoidable, log it in `docs/DECISIONS.md` as a post-registration change and report both versions.

### 11.1 What users see

- The month's 10 ideas, each with rank, ticker, name, a one-line reason and the return since publication.
- An evidence card per idea (11.5).
- The scoreboard: every pick ever published, winners and losers, and the portfolio against SPY since the first publication. Backtest history is shown separately, labeled "Backtest, not real money".
- A methodology screen in plain English, and the disclaimer on every Ideas screen (11.6).

### 11.2 Universe

Current S&P 500 members, minus the Financials and Real Estate sectors, where gross profitability does not mean the same thing. Using today's list for past years adds survivorship bias (companies that failed or left the index are missing), which flatters the backtest. `reports/backtest.md` and the methodology screen say so.

### 11.3 Factors and portfolio

At each month-end date t:

- **Quality:** trailing 12-month gross profit divided by total assets (Novy-Marx, 2013). Gross profit = `GrossProfit`, or `Revenues` minus `CostOfRevenue` (or `CostOfGoodsAndServicesSold`) when it is missing.
- **Value:** trailing 12-month net income (`NetIncomeLoss`) divided by market cap. Market cap = close at t times the latest `dei:EntityCommonStockSharesOutstanding`.
- **Momentum:** total return from 12 months before t to 1 month before t, from adjusted closes (Jegadeesh and Titman, 1993).
- **Point in time:** use only XBRL facts with a `filed` date on or before t. Trailing 12 months = the last 4 quarters, with Q4 derived as the fiscal year minus Q1, Q2 and Q3. A fact more than 15 months old counts as missing.
- Winsorize each raw factor at the 1st and 99th percentile across the universe at t, then turn it into a z-score:

  ```
  z_{i,t} = (x_{i,t} - mean_t) / s_t
  ```

  (PDF LaTeX: `z_{i,t} = \frac{x_{i,t} - \bar{x}_t}{s_t}`)

- Composite score, for stocks with all three factors:

  ```
  C_{i,t} = (z^quality_{i,t} + z^value_{i,t} + z^momentum_{i,t}) / 3
  ```

  (PDF LaTeX: `C_{i,t} = \frac{z^{\text{quality}}_{i,t} + z^{\text{value}}_{i,t} + z^{\text{momentum}}_{i,t}}{3}`)

- **Portfolio:** the top 10 by composite, at most 2 per GICS sector, equal weight, formed at the close of each month's last trading day and held one month. Trading cost: 10 basis points per side, charged on turnover.

### 11.4 Backtest

- Sample: January 2012 to the latest month-end. Design period 2012 to 2019; holdout 2020 to today. Nothing is tuned on either period (the rules above are fixed), but the holdout is reported separately as the honest out-of-sample number.
- Benchmark: SPY total return from adjusted closes. Risk-free rate: 3-month Treasury bill (FRED DTB3).
- Metrics, for the full sample, the design period and the holdout: annualized return, annualized volatility, Sharpe ratio (mean monthly excess return over its standard deviation, times the square root of 12), maximum drawdown, share of months beating SPY with a binomial test against 50%, annual turnover, and monthly alpha and beta from this regression:

  ```
  r^p_t - r^f_t = alpha + beta * (r^m_t - r^f_t) + epsilon_t
  ```

  (PDF LaTeX: `r^{p}_t - r^{f}_t = \alpha + \beta\,(r^{m}_t - r^{f}_t) + \varepsilon_t`)

- Alpha's standard error is Newey-West with a Bartlett kernel and lag L = floor(4 (n/100)^(2/9)), no small-sample adjustment. Write OLS and Newey-West by hand in numpy so every line can be explained; cross-check against `statsmodels` (`cov_type="HAC"`, `use_correction=False`) in a test.
- Two pre-registered robustness checks, reported the same way: a top-20 portfolio, and the top 10 with no sector cap.
- Report the result honestly whatever it is. If the holdout alpha is negative or the holdout return trails SPY, the first line of `reports/backtest.md` says so. The owner decides at gate H9.
- Tests: a point-in-time test (a fact filed one day after t is not used), the Q4 derivation, winsorizing and z-scores on a hand-checked 5-stock example, the sector cap, a synthetic dataset where one factor fully predicts returns and the code finds it, and the `statsmodels` cross-check.

### 11.5 Live publishing and the scoreboard

- The `ideas` job runs on the first Monday of each month at 6:00 and publishes the top 10 from the previous month-end's scores, identical for every user.
- Entry price = close on the publication day. The scoreboard updates every trading day at 17:30: each pick's price return since entry against SPY's price return over the same days. A pick that drops out keeps its final return from the next publication's close.
- Portfolio index and SPY index both start at 100 on the first publication day.
- Evidence card, all from stored numbers:
  - Rank and composite score.
  - Each factor in plain words with its percentile: "Earns $0.42 of gross profit per $1 of assets, more than 84% of companies in the list."
  - Context that is not part of the score: analyst counts, insider buys in the last 90 days, next earnings date.
  - Risks, by rule: 1-year volatility in the top fifth ("Price swings more than most stocks"), price 25% or more below its 52-week high, earnings within 14 days, liabilities over 70% of assets.
  - A 2-sentence summary written by the LLM from the card's numbers only, checked by the grounding rules in 9.4.

### 11.6 Legal rules (hard constraints)

These keep the Ideas tab an impersonal publication rather than personalized investment advice. A lawyer reviews them at gate H10.

- The same ideas for every reader. Never use a user's watchlist, activity or any personal data to choose, rank, filter or reorder ideas.
- Published on a fixed schedule (first Monday of the month), never triggered by a user.
- Copy says "ideas to research". Never "buy", "sell", "you should", "guaranteed" or a price target.
- Every Ideas screen and the Ideas part of the weekly email shows this disclaimer: "These ideas come from a published, rules-based model and are the same for every reader. They are not personalized advice or a recommendation to buy or sell. Past results, including backtests, do not predict future returns."
- The methodology screen lists the owner's holdings of any current pick (from a `settings` row he fills in). The README states the owner's rule: he does not trade a pick in the 3 trading days before or after its publication.
- `IDEAS_ENABLED` is false until gate H10. While false, the tab shows the methodology and "Ideas start after review".

## 12. Screens and design

The app should feel like a well-edited financial newspaper on a phone: calm, dense with facts, nothing decorative. If a screen could pass for a generic AI-built startup template, it fails gate H6.

### 12.1 Onboarding (one screen per step)

1. **Welcome:** "Know what happened to the companies you own, in plain English." One button: Get started. Small link: I already have an account.
2. **Name and email:** two fields, large labels above them.
3. **Code:** 6-digit code from email, iOS and Android one-time-code autofill, "Send a new code" after 30 seconds.
4. **Add stocks:** search by ticker or company name. Suggestions under the search box: AAPL, MSFT, NVDA, AMZN, GOOGL, JPM, INFY, HDB, IBN. Can skip, but the button reads "Add at least 3 to get useful updates" until 3 are added.
5. **How should we reach you?** Email, Text, Both. Choosing Text or Both shows the phone field, the consent checkbox (10.4) and then a code screen.
6. **Notifications:** explains in one sentence what a push looks like, with a sample ("AAPL down 6.2%. Likely cause: iPhone forecast cut."), then the system prompt.
7. **Done:** lands on Watchlist.

### 12.2 Main screens

Tabs: Watchlist, Updates, Ideas, Settings.

- **Watchlist:** full-width rows separated by thin rules. Each row: ticker (bold), company name (muted), last price and day change right-aligned in tabular figures, and under them one line with the latest event and its age ("CFO steps down · 2h"). Sort: biggest move first, or A to Z. Swipe to remove. "Add" at top right. Empty state: "Add the stocks you own or follow. We'll tell you when something important happens."
- **Updates:** every event for the user's stocks, newest first, grouped under day headings (Today, Yesterday, Tue Dec 1). Filter: All, Important only (tier 1). Each item: ticker, one-sentence text, time, source name.
- **Company:** name in serif, ticker, price and change with an "as of" time. Line chart with 1M and 1Y. "What happened" timeline of events with source links. Next earnings date with EPS and revenue estimates. Insider activity over 90 days. Analyst counts with last month's for comparison. "Remove from watchlist" at the bottom.
- **Event:** the full text, the numbers behind it, every source link, and the company's recent events below.
- **Ideas:** "December ideas" with the publication date, 10 rows (rank, ticker, name, one-line reason, return since publication), then links to Scoreboard and How these are picked, then the disclaimer.
- **Idea detail:** the evidence card (11.5) and the disclaimer.
- **Scoreboard:** portfolio against SPY since the first publication as a two-line chart, then every pick in a table.
- **Settings:** name and email; delivery (Email, Text, Both; push on or off; instant emails on or off); alert sensitivity with the actual numbers shown (Fewer: 5% for stocks, Normal: 3%, More: 2%); quiet hours; daily digest on or off; weekly summary on or off; phone number; privacy policy; terms; Delete account (confirms, then deletes everything); Sign out; version.

### 12.3 Design system

- **Type:** Source Serif 4 for screen titles, section headings and company names on detail screens. IBM Plex Sans for everything else. Both are free fonts under the SIL Open Font License; bundle them with `expo-font`. All numbers use tabular figures (`fontVariant: ['tabular-nums']`) so prices line up.
- **Sizes:** body 17, secondary 15, smallest 13, section headings 20 serif, screen titles 28 serif. Layouts must still work at 130% system text size.
- **Light colors:** paper `#FAF8F3`, ink `#1B1B1A`, muted `#5F5E5A`, rules `#E3DFD6`, accent `#1F3A5F` (links and the primary button), up `#0B6E3A`, down `#B3261E`.
- **Dark colors:** paper `#121211`, ink `#EDEBE6`, muted `#A3A19B`, rules `#2C2B28`, accent `#8FB0D9`, up `#5FBF87`, down `#F08A80`.
- A test checks every text and background pair meets WCAG AA contrast (4.5 to 1).
- **Layout:** full-width rows divided by 1-point rules, 16-point side margins, 44-point minimum touch targets. No cards, no shadows, no gradients. Corner radius 6, on buttons and inputs only.
- **Color for meaning only:** green and red appear only on price changes, and always next to a + or − sign so color is never the only signal. The accent appears only on links and the one primary button per screen.
- **Icons:** only in the tab bar (Phosphor, regular weight). No emoji anywhere in the app, emails or texts.
- **Charts:** drawn with `react-native-svg`: one 1.5-point line in ink, no fill under it, three faint horizontal rules with muted labels, the latest value labeled at the end of the line.
- **Motion:** platform defaults only.

### 12.4 Copy rules

- Sentence case everywhere. Plain words. Numbers with units and signs.
- Say what happened, never how to feel about it.
- Never use: AI, smart, insights, unlock, supercharge, seamless, game-changer, crucial, delve, enhance, foster, leverage, empower, vibrant, robust, exclamation marks, em dashes.

| Write | Not |
|---|---|
| Apple fell 4% after cutting its iPhone forecast | Significant price movement detected for AAPL |
| Nothing new today for your stocks | You're all caught up! |
| Turn on texts | Unlock SMS alerts |
| Ideas to research | Top picks you should buy |

### 12.5 Things that make an app look AI-generated (all banned)

- Purple, blue or rainbow gradients; glass blur effects.
- Sparkle icons, emoji, robot or brain icons.
- Everything in rounded cards with drop shadows.
- A centered hero headline over a gradient blob.
- Pill-shaped badges on every row.
- "Welcome back" with a wave, or any greeting that is not information.

At gate H6, Claude Code sends screenshots of every screen in light and dark mode, on iPhone and Android, with this checklist ticked.

## 13. Build phases

Each phase ends with tests green, lint and type checks clean, `docs/PROGRESS.md` updated, a commit and a push.

**Phase 0: scaffold and slow gates (H1 to H4)**

- Repo layout from section 6, `CLAUDE.md`, `.env.example`, Makefile, Supabase CLI with an empty migration, an Expo app that opens to a blank screen, the worker package with its CLI, GitHub Actions CI (worker tests, ruff, mypy, app type check and Jest, Supabase tests) and workflow files with schedules commented out.
- `docs/DATA_LICENSING.md` (8.4). Draft text for Twilio toll-free verification (use case, sample messages, opt-in description with a screenshot of the consent screen once it exists). Instructions for H3 and H4.
- Accept when: `make dev` starts Supabase locally and the Expo app on the owner's phone through Expo Go; CI is green; H3 and H4 are submitted.

**Phase 1: design system and static screens**

- Theme tokens, fonts, components, and every screen in section 12 built with fake data.
- Accept when: every screen renders on an iPhone simulator and an Android emulator in light and dark mode; screenshots are in `docs/img/`; the 12.5 checklist passes; the contrast test passes; the owner approves (H6).

**Phase 2: accounts and watchlist**

- All migrations from section 7 with row-level security, email code sign-in, onboarding steps 1 to 4 and 7, the `sync` job (SEC list, S&P 500 list, ADRs), search, watchlist add and remove, the `delete-account` function.
- Accept when: RLS tests prove user A cannot read or change user B's data; the owner signs up on his phone and builds a watchlist; deleting an account removes every row tied to it.

**Phase 3: event pipeline**

- Finnhub and SEC clients, price moves, news filter, LLM reasons and summaries with grounding, earnings, 8-K and 6-K, Form 4, analyst trends, tiers. Updates, Company and Event screens on real data. `tick` and `earnings` workflows switched on, with dispatch still off.
- Accept when: every source has fixture tests (8-K HTML from at least 3 companies, Form 4 XML with purchases, sales and derivative-only rows, ADR 6-K); the grounding tests reject an answer citing a missing source and an answer with a made-up number; the owner reviews one week of real events and the duplicate check finds none.

**Phase 4: push and email (H5)**

- Dispatch, caps, quiet hours, merging, Expo push, Resend instant emails, daily digest, weekly summary, unsubscribe, webhooks.
- Accept when: the tests in 10.2 pass; the owner and his dad receive every message type on real devices; one-click unsubscribe works from Gmail.

**Phase 5: text (after H3 is approved)**

- Onboarding step 5 with Twilio Verify, consent storage, sending, `twilio-inbound`.
- Accept when: the owner receives an alert text; STOP turns texts off and START turns them back on; tests cover every keyword and the daily cap of 2.

**Phase 6: analytics**

- `app_events` logging in the app, push and email open tracking, `metrics` job writing `reports/metrics.md`: signups, weekly active users (opened the app or clicked an email in the last 7 days), 4-week retention by signup week, push open rate, email open and click rates, unsubscribe rate.
- Accept when: every metric matches a hand-computed value on seeded test data.

**Phase 7: Ideas model and backtest (H8, H9)**

- Tiingo backfill to Parquet, XBRL fundamentals, factors, portfolio, backtest, statistics, `reports/backtest.md` with a chart of cumulative returns and a plain-English paragraph.
- Accept when: every test in 11.4 passes and the owner has read the report (H9).

**Phase 8: Ideas in the app (flag off)**

- `ideas` and `scoreboard` jobs, Ideas, Idea detail, Scoreboard and Methodology screens, disclaimers, holdings disclosure.
- Accept when: a dry-run publication shows correctly for the owner only; `IDEAS_ENABLED` is false by default; no code path reads personal data to build ideas (a test checks the publish function's inputs).

**Phase 9: launch (H7, H11)**

- EAS builds, TestFlight external testing, Google Play closed testing, store listing text and screenshots, privacy policy and terms pages, the data license choice applied.
- Accept when: 10 beta testers install the app, sign up and receive an alert; then the owner sends the full invites.

**Phase 10: after launch**

- **Ask about my stock:** the `ask` Edge Function answers questions about one company using only its stored events, filing excerpts and fundamentals, cites its sources, allows 20 questions a day per user, and declines "should I buy or sell" questions with a short explanation and facts instead.
- **Risk factor changes:** compare Item 1A of each new 10-K or 10-Q with the previous one at the paragraph level and summarize what was added or removed as a `risk_factors_changed` event.
- **Portfolio check-up (section 19, added after the PDF):** optional share counts, fund holdings and fees from SEC filings, the `checkup` job and the Check-up screen, behind `CHECKUP_ENABLED`.
- Accept when: grounding and refusal tests pass, and the check-up acceptance in 19.7 passes.

**Phase 11: polish and proof**

- README (18.1), `docs/METHODOLOGY.md`, `docs/INTERVIEW_NOTES.md`, a fresh-clone test following the README from scratch.
- Accept when: the checklist in 18.2 is fully ticked.

## 14. Testing

CI runs with no network access to any outside service, and must finish in under 10 minutes.

- **Unit (worker):** every formula and rule: day change, threshold levels, news filter matching and dedupe, surprise percent, 8-K tiers, Form 4 totals, caps, quiet hours, merging, factor math, portfolio rules, backtest statistics, scoreboard returns, metrics. Each with a hand-checked expected value.
- **Parsers:** saved fixtures for Finnhub JSON, SEC submissions JSON, 8-K and 6-K HTML, Form 4 XML, XBRL companyfacts and the Wikipedia S&P 500 page.
- **LLM:** `FakeLLM` returning canned answers, including invalid JSON, a missing source id and an invented number, to test the retry and fallback paths.
- **Integration:** a throwaway local Supabase database seeded from fixtures; run `tick` end to end with fakes for Finnhub, the LLM, Resend, Twilio and Expo; assert the right deliveries and no duplicates on a second run.
- **Security:** row-level security tests in `supabase/tests/` for every user table; Twilio signature check; signed unsubscribe tokens.
- **App:** Jest and React Native Testing Library for components and the screens' empty, loading and error states; a contrast test over the theme tokens. Optional Maestro flow for onboarding if it keeps CI under 10 minutes.
- **Coverage:** 85% or more for `worker/tidings/events`, `delivery` and `ideas`.

## 15. Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Ideas tab treated as unregistered investment advice | Medium | High | Rules in 11.6, flag off until a lawyer reviews (H10) |
| Showing vendor data breaks its license | High without action | High | Gate H7, provider behind one interface, headlines link out |
| Alert spam makes people delete the app | Medium | High | Tiers, caps, quiet hours, merging, sensitivity setting |
| LLM invents a cause or a number | Medium | High | Grounding check, one retry, template fallback, source links on every summary |
| Texting registration delayed or rejected | Medium | Medium | Start in Phase 0; email and push work without it |
| App Store review rejects the app | Medium | Medium | In-app account deletion, privacy policy, no claims of returns, demo account for reviewers |
| Backtest flattered by survivorship bias or look-ahead | High | Medium | Point-in-time facts with tests; bias stated plainly in the report and app |
| Model underperforms SPY live | Medium | Medium | Scoreboard shows it honestly; owner can pause Ideas |
| GitHub cron runs late or skips | Medium | Low | Idempotent jobs that catch up on the next run; `job_runs` health check |
| Finnhub rate limit with a large watched universe | Medium | Medium | Shared limiter, 30-minute fallback past 700 symbols |
| Personal data exposed | Low | High | Row-level security tests, no service key in the app, masked logs |
| Scope creep | Medium | Medium | Non-goals in section 4; extras go to `docs/IDEAS.md` |

## 16. Costs

Running cost for 500 users should be about $30 to $60 a month plus the data license chosen at H7. Claude Code confirms each price in Phase 0 and stops if a cap would be passed.

| Item | Cost | Cap or note |
|---|---|---|
| Apple Developer Program | $99 a year | Needed for TestFlight and the App Store |
| Google Play Console | $25 once | |
| Domain | About $12 a year | For email sending |
| Resend | Free up to 100 emails a day; Pro $20 a month for 50,000 | 500 daily digests need Pro |
| Twilio | Toll-free number plus per-message and carrier fees (estimate $10 to $40 a month) | Hard cap: stop texts and alert the owner past $50 in a month |
| LLM | Estimate under $10 a month with a Haiku-class model | Hard cap: $20 a month, then template text only |
| Tiingo Power | $30 once, one month for the backfill | Gate H8 |
| Supabase, GitHub Actions, Expo push, SEC, FRED | Free | Supabase free storage limit: keep only 2 years of quotes in Postgres |
| Market data display license | Unknown until H7 | Decided by the owner before launch |

The worker records LLM tokens and texts sent per day in `job_runs.stats` and refuses to pass the caps.

## 17. Security, privacy and app stores

- **Data kept:** name, email, optional phone, watchlist tickers, delivery settings, consent records and app usage events. Optional share counts for the check-up (section 19). Nothing else. No cost basis, no account balances, no contacts, no location.
- **Keys:** the app holds only the Supabase anon key. The service-role key, Finnhub, LLM, Resend and Twilio keys live in GitHub Actions secrets and Supabase function secrets.
- **Logs:** never print a full email, phone number or name; mask them (`aa***@gmail.com`). The repo is public, so this matters.
- **Pre-commit:** a secret scanner (gitleaks) locally and in CI.
- **Deletion:** Settings has Delete account, which removes the auth user and every row tied to it at once. Apple requires in-app deletion for apps with sign-up.
- **Retention:** `deliveries` and `app_events` older than 180 days are deleted by the `sync` job.
- **Legal pages:** `docs/legal/privacy.md`, `terms.md` and `sms-terms.md`, drafted by Claude Code, reviewed by the owner, published as static pages (GitHub Pages) and linked from Settings, the store listings and the SMS consent screen.
- **Store listing:** category Finance. No claims about returns. Provide a demo account for Apple's reviewers. Describe the Ideas tab as research ideas from a published model.

## 18. README, final checklist and interview prep

### 18.1 README

- One plain-English paragraph on what Tidings does and who uses it.
- Screenshots of the main screens.
- Setup in numbered steps for a Mac: install tools, create accounts, fill `.env`, `make dev`, run the app on a phone.
- How each part works: the event tiers, the price-move ladder, the grounding check, the Ideas model with its formulas.
- Backtest results table with a 2 to 3 sentence interpretation, stating that the rules were pre-registered.
- Usage numbers from `reports/metrics.md`.
- Limitations: survivorship bias, delayed cron runs, vendor data limits, LLM text is a summary and not the source.
- The owner's trading rule for picks (11.6), project structure, how to run tests.

### 18.2 Final checklist

- [ ] A fresh clone plus the README steps rebuilds everything without help
- [ ] R1 to R5 in section 3 are each literally true, with numbers from `reports/metrics.md`
- [ ] Every event kind in 9.1 has appeared in production at least once, or is listed as not yet seen
- [ ] Grounding, caps, quiet hours and row-level security tests pass
- [ ] `reports/backtest.md` reports every metric in 11.4 for all three periods and both robustness checks
- [ ] Ideas rules in 11.6 verified by test and by the lawyer review (H10)
- [ ] Data license option chosen and applied (H7)
- [ ] CI is green and coverage targets are met
- [ ] No secrets in git history (`gitleaks detect` is clean)
- [ ] No commit or file mentions Claude or carries a Co-Authored-By line
- [ ] `docs/METHODOLOGY.md` explains every number in plain English

### 18.3 Interview prep

Claude Code drafts short answers in `docs/INTERVIEW_NOTES.md` for:

1. Walk through what happens between an 8-K hitting EDGAR and a user's phone buzzing.
2. How do you decide what deserves a push notification? Why tiers, caps and quiet hours?
3. How do you stop the LLM from making things up? What happens when it fails the check?
4. Why row-level security instead of an API server? What would change at 50,000 users?
5. Why is the alert ladder (3%, 6%, 9%) better than one alert per move?
6. Explain quality, value and momentum, and why each might predict returns.
7. What is look-ahead bias, and how does using the `filed` date prevent it?
8. What is survivorship bias, and how much could it flatter your backtest?
9. What does pre-registration mean, and why does it matter?
10. What is a Newey-West standard error, and why use one for monthly alpha?
11. Why keep the Ideas tab identical for every user?
12. What did the usage numbers teach you, and what would you change?

## 19. Portfolio check-up (added after the PDF, 2026-12-08)

The owner added this section after the PDF. For this section, this file is the source.

The check-up tells a user facts about their own holdings that stay true whatever the market does next: how much of their money sits in one company or one sector, how much their funds overlap, and what their funds cost each year. It never predicts prices and never says buy, sell or switch. It is separate from the Ideas tab and never feeds it.

### 19.1 What users see

- **Shares you own (optional):** a number field on the Company screen and on Add stocks. Blank means watched, not owned. Adding shares to a symbol adds it to the watchlist; removing a symbol from the watchlist deletes its shares.
- **Check-up screen:** opened from a "Check-up" link at the top of Watchlist (the tabs stay at four). It shows the total value with an "as of" time, then up to 5 findings, the biggest first. Each finding is one sentence with its numbers and a "How this is worked out" link to the methodology screen.
- With fewer than 2 owned holdings: "Add the number of shares you own for at least 2 stocks or funds to see a check-up."
- With no findings: "Nothing stands out in your holdings today."
- A table of every owned fund with its yearly cost in dollars, shown whether or not it is flagged.
- This disclaimer at the bottom: "This check-up describes your own holdings using public data. It is not advice to buy, sell or switch anything."
- No push, email or text alerts for the check-up in v1. It is a screen the user opens.

### 19.2 Checks

Value of holding i is shares times the latest stored close. Weights are each value over the total:

```
v_i = shares_i * close_i
w_i = v_i / sum_j v_j
```

(LaTeX: `w_i = \frac{v_i}{\sum_j v_j}`)

Look-through exposure to company c counts shares owned directly plus what the user's funds hold, where h_{f,c} is fund f's weight in company c from its latest holdings (19.3):

```
E_c = w_c + sum_f w_f * h_{f,c}
```

(LaTeX: `E_c = w_c + \sum_f w_f \, h_{f,c}`)

1. **One company:** flag when E_c is 20% or more. Example: "NVIDIA is 24% of your money: 15% from shares you own and 9% through QQQ and VOO."
2. **One sector:** the same look-through summed by GICS sector. Flag when a sector is 40% or more, and compare with the S&P 500's weight in that sector, computed from SPY's latest holdings. Example: "Technology is 52% of your money. The S&P 500 is 33% technology."
3. **Fund overlap:** for each pair of owned funds a and b, overlap is the sum over companies of the smaller weight. Flag at 50% or more. Example: "VOO and IVV hold 99% the same companies at the same weights."

   ```
   O_{a,b} = sum_c min(h_{a,c}, h_{b,c})
   ```

   (LaTeX: `O_{a,b} = \sum_c \min(h_{a,c}, h_{b,c})`)

4. **Fund costs:** yearly cost is the holding's value times its net expense ratio. Flag a fund whose expense ratio is 0.50% or more. Example: "ARKK charges 0.75% a year, about $112 on your $15,000." Never name a cheaper fund; that would be a recommendation.

Thresholds compare in Decimal, so exactly 20.00% flags. Order findings by how far past its threshold each one is.

### 19.3 Data

- **Fund holdings:** the latest public Form N-PORT-P for each owned fund. Map ticker to fund series with `https://www.sec.gov/files/company_tickers_mf.json`. From the holdings XML keep name, CUSIP, ISIN and percent of net assets for long equity positions; everything else (cash, bonds, derivatives) counts as "Other". These filings run 2 to 3 months behind, so the screen shows "Fund holdings as of Sep 30, 2026".
- **Matching holdings to tickers:** CUSIP or ISIN through OpenFIGI, then exact name match against `securities`. Unmatched positions count as "Other", and the screen says what share of the user's money that is when it passes 5%.
- **Expense ratios:** the net expense ratio from the fund's prospectus risk/return XBRL (form 485BPOS) for the share class that matches the ticker. Check the current tag name (for example `oef:ExpensesOverAssets`) before building. If none is found, show "Cost not found" and skip check 4 for that fund.
- **Schedule:** fund holdings and fees refresh in the Sunday `sync` for every owned fund. The `checkup` job runs on trading days at 17:30, after closes are stored.
- Everything here comes from SEC filings and stored closes, so it needs no extra data license (8.4).

### 19.4 Data model

- `holdings`: `user_id`, `symbol`, `shares` (numeric, greater than 0), `updated_at`. Primary key (`user_id`, `symbol`). Row-level security: a user reads and writes only their own rows. Deleted with the account.
- `fund_holdings`: `fund_symbol`, `as_of`, `accession`, `holding_symbol` (nullable when unmatched), `holding_name`, `cusip`, `isin`, `pct` (numeric fraction). Readable by signed-in users, written by the service role.
- `fund_fees`: `symbol`, `expense_ratio` (numeric fraction), `as_of`, `accession`, `source_url`. Readable by signed-in users, written by the service role.
- `checkup_results`: `user_id`, `computed_at`, `total_value`, `findings` (jsonb: kind, the numbers, the sentence), `other_pct`. Row-level security: own row only.

### 19.5 Rules (hard constraints)

- Copy follows 12.4. Never "buy", "sell", "switch", "you should", "too much", "risky" or "diversify". Say the number and a neutral comparison only.
- Check-up data never reaches Ideas (11.6). A test checks that the Ideas publish function cannot read `holdings` or `checkup_results`.
- Logs never print shares or dollar values next to a user id.
- No cost basis and no tax suggestions in v1. Tax-loss reminders are listed in `docs/IDEAS.md`.
- `CHECKUP_ENABLED` is false until gate H12. While false, only the owner sees the screen and the share fields.

### 19.6 Tests

- A hand-checked example with 2 stocks and 2 funds with made-up holdings: every exposure, sector share, overlap and yearly cost matches a value worked out by hand.
- A fund's overlap with itself is 100%; two funds with no shared companies overlap 0%.
- Threshold edges: exactly 20.00%, 40.00%, 50.00% and 0.50% flag; one basis point less does not.
- Unmatched fund positions count as "Other" and are not dropped.
- N-PORT and prospectus parsing from saved fixtures for at least SPY, QQQ and one actively managed fund.
- Row-level security: user A cannot read or change user B's `holdings` or `checkup_results`.
- The copy scan from Phase 1 covers every check-up sentence.

### 19.7 Build and acceptance

Built in Phase 10, after launch.

- Accept when: every test in 19.6 passes; on the owner's real holdings, the numbers for at least 2 funds match a hand calculation in a spreadsheet; screenshots of the Check-up screen in light and dark pass the 12.5 checklist; gate H12 is done before the flag turns on.

## Sources

- [Finnhub pricing](https://finnhub.io/pricing) (plan licenses)
- [Massive vs Finnhub](https://massive.com/compare/massive-vs-finnhub) and [Massive vs Tiingo](https://massive.com/compare/massive-vs-tiingo) (display and redistribution terms, free-plan limits)
- [Tiingo API documentation](https://api.tiingo.com/documentation)
- [Resend pricing](https://resend.com/pricing.md)
- [Greenberg Traurig on the Seeking Alpha publisher's exclusion case](https://www.gtlaw.com/ja/insights/2024/8/no-need-for-seeking-alpha-to-seek-registration)
- [Lowe v. SEC, 472 U.S. 181 (1985)](https://www.law.cornell.edu/supremecourt/text/472/181)
