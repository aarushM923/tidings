# Progress

## Done

### Phase 0: scaffold and slow gates (done except H3 approval and H4)

- Repo layout from SPEC 6, the working rules (kept locally since 2026-12-09, not in the repo), `SPEC.md` transcribed from the PDF.
- `.env.example` with every variable name, `.gitignore` covering `.env` and worker data.
- Worker package (`worker/`): Python 3.11 venv, CLI with every scheduled job
  (`python -m tidings <job>`), settings loader, log masking for emails and phones, NYSE
  market clock with daylight saving and holidays. 36 unit tests, ruff and mypy strict clean.
- Expo app (`app/`): SDK 58, Expo Router, strict TypeScript, opens to a blank screen.
  Jest and React Native Testing Library, ESLint, expo-doctor 20/20.
- Supabase CLI (pinned in root `package.json`), local config, starting migration, pgTAP
  smoke test.
- GitHub Actions: `ci.yml` (worker, app, Supabase tests, gitleaks), and `tick`, `daily`,
  `weekly`, `monthly` with schedules commented out.
- Pre-commit secret scan hook in `.githooks/`.
- Checked every external service's current price and terms; differences logged in
  `docs/DECISIONS.md`. No free endpoint has become paid.
- `docs/DATA_LICENSING.md` with the options table and a recommendation (gate H7).
- `docs/GATES.md` with steps for H1 to H4 and the drafted Twilio toll-free verification text.

### Phase 1: design system and static screens (done, H6 approved 2026-12-08)

- Theme tokens (`app/src/theme/`): the light and dark colors, type sizes and spacing from SPEC 12.3.
- Components (`app/src/components/`): text, rules, rows, buttons, inputs, radio list,
  checkbox, switch row, underline filter, price change, hand-drawn line chart, swipe to
  remove, stock search, event row, the Ideas disclaimer.
- Every screen in SPEC 12 with sample data: onboarding (welcome, name and email, code, add
  stocks, how to reach you with the text consent, notifications), Watchlist, Updates,
  Company, Event, Ideas (locked until H10, plus a development-only preview), Idea detail,
  Scoreboard, How these are picked, Settings, Add stocks.
- Tests: number and date formats, chart math, sorting and grouping, phone numbers, WCAG
  contrast for every color pair, a scan of every visible string for banned words, em
  dashes, exclamation marks and emoji, the Ideas wording rules and the disclaimer.
- Screenshots of every screen in light and dark: `docs/img/`, listed with the 12.5
  checklist in `docs/DESIGN_REVIEW.md`.

### Phase 2: accounts and watchlist (done 2026-12-08)

- Database: every SPEC 7 table with row-level security and hand-written grants, the
  sign-up profile trigger, the 50-stock limit, and `search_securities` (exact ticker
  first, then S&P 500 names). 41 pgTAP checks pass (`make test-db`).
- Worker `sync` job (`python -m tidings sync`, `make sync-local`): SEC ticker list, S&P 500
  list and sectors from Wikipedia, Indian ADRs, popular ETFs, 180-day cleanup of deliveries
  and app events, and a `job_runs` log. On real data: 6,425 securities, all 503 S&P 500
  members. Tests use saved fixtures, plus database tests against local Supabase.
- App: email code sign-in through Supabase, sign-in kept on the phone in secure storage,
  real profile, search and watchlist, sign out, delete account. Onboarding is welcome,
  name and email, code, add stocks, notifications, then the watchlist.
- `delete-account` Edge Function; an end-to-end test shows 0 rows left afterwards.
- Checked in the browser preview against local Supabase: sign up with a real emailed
  code, wrong code and unknown email messages, add from suggestions and search, the list
  kept after a reload, remove, sign out, sign back in, delete.
- Hosted project: tables and security rules pushed, `sync` filled it (6,425 securities),
  `delete-account` deployed, sign-in email sent through Resend with 6-digit codes
  (`make hosted-email`). The owner signed up on the iPhone with an emailed code and built
  a watchlist (AAPL, MSFT, NVDA), which stayed after closing the app. Phase 2 acceptance
  passed.

### Phase 3: data feeds (built 2026-12-08; acceptance waits on a week of real events)

- Worker clients: Finnhub (quotes, company news, earnings calendar, analyst counts; 55
  calls a minute, retries, 10-minute news cache) and SEC EDGAR (filing lists, 8-K, 6-K and
  Form 4 documents; 5 requests a second, every document cached on disk).
- Events, each with numbers and source links: price moves (alert levels from SPEC 9.2,
  one event per symbol per day updated in place), news filter (9.3), earnings results and
  upcoming reports, 8-K with item tiers, 6-K from ADRs, insider buys and sales from Form 4,
  monthly analyst counts.
- LLM reasons for price moves and summaries of 8-Ks and 6-Ks, with the grounding check
  (9.4): every cited source must exist and every number must appear in a cited source or
  the facts given. One retry, then the plain template. Checked live on 5 real filings and
  one real price move.
- Jobs: `tick` (every 15 minutes, 6:00 to 22:00 New York time on weekdays), `earnings`
  (7:00, 17:00, 20:30) and analyst counts in the Sunday `sync`. Each runs twice with no
  duplicates (tests with fakes and against a real database). Dispatch stays off until
  Phase 4. Schedules are on in GitHub and wait for the repository secrets.
- New table `earnings_calendar`, pushed to the hosted database.
- App: Updates, Watchlist, Company and Event screens read the real events, prices, earnings
  dates, insider trades and analyst counts, and refresh each time a screen comes into view.
- Live run on 2026-12-08 against the hosted database: prices for 5 symbols, a real
  "Microsoft up 3.1%" event with a reason from a cited headline, 4 Form 4s read, next
  earnings dates for AAPL, MSFT and NVDA, analyst counts for all three.
- Tests: 203 worker unit tests (fixtures: 7 real 8-Ks from 6 companies, 2 Infosys 6-Ks, 6
  Form 4s with purchases, sales, a 10b5-1 plan and a derivative-only filing), 12 worker
  database tests, 3 more pgTAP checks, 6 app tests for the data conversions.

### Design change (2026-12-09, the owner's request)

- Watchlist, Updates, Company and Event moved to cards with green and red tints and change
  badges. Event titles no longer start with "8-K:", "6-K:" or "Analysts:".
- Company chart: 1D, 1W, 1M and 1Y, drag to read any price, dots for events. New table
  `quotes_intraday` (pushed to the hosted database) records a price each tick for 1D and 1W.
- Details and the spec rules this replaces: `docs/DECISIONS.md`, "Design change after H6".
- Tests: 205 worker unit tests, 12 worker database tests, 253 app tests (new: chart ranges,
  drag position, event dots, card contrast).

### Phase 4: push and email (built 2026-12-09; acceptance waits on gate H5 and real devices)

- Dispatch at the end of every tick (`worker/tidings/delivery/`): price alerts at each new
  multiple of the user's threshold, caps of 4 pushes, 4 instant emails and 2 texts a day,
  quiet hours that hold pushes and texts and release them merged at the end, 3 or more
  alerts merged into one message. Every SPEC 10.2 case has a test.
- Senders: Expo push (with receipt checks that drop uninstalled phones), Resend email with
  the one-click unsubscribe headers, Twilio text. A console sender prints instead; real
  sends happen only in live mode and only for user ids on the allowlist.
- Daily digest (weekdays 7:00) and weekly summary email and push (Saturday 9:00), in the
  design system's colors and fonts, with a plain-text part.
- Edge Functions: `open` (email links into the app), `unsubscribe` (signed links, one
  click), `resend-webhook` (opens, clicks, bounces). Written and tested; not yet deployed.
- Database: `deliveries` keyed per alert level, message and bundle; `push_tickets`;
  `register_push_token`. Pushed to the hosted database.
- App: the notifications step and the Settings switch ask for permission and save the
  phone's token; tapping a notification opens its screen and is logged. Linked to the Expo
  project `@aarushm923/tidings`.
- Tests: 288 worker tests (dispatch, rules, senders, digest and weekly, plus database
  runs), 58 database checks, 268 app tests.

### Phase 5: texts (built 2026-12-09; acceptance waits on gate H3 approval)

- `verify-phone` Edge Function: texts a 6-digit code through Twilio Verify, then checks it.
  A right code saves the number, turns texts on and stores the consent with its exact
  wording, version and time. The first text confirms the opt-in and repeats STOP and HELP.
- `twilio-inbound` Edge Function: checks Twilio's signature, then STOP (and STOPALL,
  UNSUBSCRIBE, CANCEL, END, QUIT) turns texts off, START (UNSTOP, YES) turns them back on,
  HELP (INFO) answers with the support email. Every change is stored in `consents`.
- App: "How should we reach you?" sends the code, the code screen checks it.
- Worker: texts only go to confirmed numbers; the daily cap of 2 was already tested; texts
  stop for everyone past $50 in a month (2,500 texts at 2 cents) and the job logs an error.
- Real texts need `SMS_LIVE=true` and live mode, so nothing goes out before H3 approval.
- Tests: every keyword, the Twilio signature (hand-computed), the consent wording matching
  the app word for word, the monthly budget.

### Phase 6: analytics (built 2026-12-09; numbers fill in once people use the app)

- App: logs app_open (at most once per half hour), view_company, view_event, view_idea and
  notification_open into `app_events`. Pushes carry their message id, so each open is
  matched to the push that was sent.
- Email opens and clicks come from Resend's webhook (`deliveries.opened_at`, `clicked_at`);
  unsubscribe links now leave a record in `consents`.
- `python -m tidings metrics` (Mondays 8:00, or `make metrics`) writes `reports/metrics.md`:
  signups, weekly active users, 4-week retention by signup week, push open rate, email open
  and click rates, unsubscribe rate. In GitHub Actions the report shows on the run's page.
- Tests: every metric on a made-up set counted by hand, plus a database run of the loader.

### Phase 7: Ideas model and backtest (code built 2026-12-09; the real run waits on gate H8)

- `worker/tidings/ideas/`: point-in-time SEC fundamentals with Q4 derived from the year
  (`xbrl.py`), the three factors, winsorizing, z-scores and the composite (`factors.py`),
  top 10 with at most 2 per sector and 10 basis points a side (`portfolio.py`), every
  statistic in SPEC 11.4 with OLS and Newey-West written by hand (`stats.py`), the monthly
  loop with the design and holdout split and both robustness checks (`backtest.py`), and
  `reports/backtest.md` with a chart and an honest first line (`report.py`).
- `python -m tidings backtest` (or `make backtest`) fetches what is missing and resumes
  where it stopped; `--offline` uses only files on disk.
- Checked on real SEC data: Apple's fiscal 2015 gross profit ($93.6B) and net income
  ($53.4B) come out right. Energy companies report no cost of revenue, so under the
  pre-registered rule they get no quality score; the report says how many were scored.
- Tests: every SPEC 11.4 test (point in time, Q4, a 5-stock winsorize and z-score by hand,
  sector cap, a made-up market where quality decides returns, statsmodels cross-check),
  plus the command end to end on made-up files.

### Phase 8: Ideas in the app (built 2026-12-09; nobody sees it until gates H9 and H10)

- `python -m tidings ideas` (first Monday of the month, 6:00 New York time) scores every
  stock at the last month-end, picks the top 10 and writes an evidence card for each: the
  three factor lines with plain-English percentiles, analyst counts, insider purchases in the
  last 90 days, the next earnings date, the risks (volatility, distance from the 52-week
  high, debt, earnings soon) and a two-sentence summary that may only restate the card
  (`evidence.py`, `publish.py`). `--dry-run` stores the picks so that only the user ids in
  `settings.ideas_preview_users` can see them.
- `python -m tidings scoreboard` (trading days at 17:30) sets each pick's entry price to the
  close on publication day, closes last month's picks at the next publication's close, and
  rebuilds the index of the ideas against SPY, both starting at 100 (`scoreboard.py`,
  `live.py`).
- The app's Ideas tab, idea page, scoreboard and methodology now read the database. Sample
  mode still shows sample ideas. The Ideas code sits in `src/lib/ideasHooks.ts`, outside the
  app state that holds the watchlist, and a test checks it never imports it.
- Row-level security: picks are visible when Ideas is on and the row is not a dry run, or to
  a preview user. A database test checks a normal user sees nothing.
- Nothing in `worker/tidings/ideas/` reads users, watchlists, events or deliveries; a test
  checks the source.
- The job needs the price history on disk from `make backtest`, so until gate H8 it runs on
  the owner's Mac: `python -m tidings ideas --dry-run`.

### Phase 10: risk factors, ask, portfolio check-up (built 2026-12-09)

- Risk factors: when a watched company files a 10-K or 10-Q, `tick` compares its Item 1A
  with the earlier filing and makes a tier 2 event such as "Risk factors changed: 24 new
  paragraphs, 2 removed" (`worker/tidings/sec/risk_factors.py`, `events/risk.py`).
- Ask: "Ask a question about AAPL" on the Company screen calls the `ask` Edge Function, which
  answers only from stored facts, cites them, passes the grounding check, declines advice
  questions and allows 20 questions a day. Every LLM call, worker or ask, now counts against
  one $20 monthly cap in `llm_usage`.
- Check-up: optional "shares you own" on the Company and Add stocks screens, a Check-up
  screen opened from the top of Watchlist, and "How the check-up works". The worker's
  `checkup` job works it out after each trading day's close; the Sunday sync stores the
  holdings and fees of owned funds and SPY from SEC filings. Hidden until gate H12; preview
  users see it first.

### Phase 9: launch prep (built 2026-12-09; the launch itself waits on gates H4, H5, H7, H11)

- `app/eas.json` build profiles; `docs/STORE_LISTING.md` with the listing text, review notes,
  privacy answers and the build and submit steps.
- `docs/legal/privacy.md`, `terms.md`, `sms-terms.md`, linked from Settings and the text
  consent step. Drafts for the owner's review.
- A demo account for store reviewers (`worker/scripts/create_review_account.py`).

### Phase 11: polish and proof (docs written 2026-12-09; the checklist finishes after launch)

- README (SPEC 18.1), `docs/METHODOLOGY.md` (every number in plain English, with the test
  that checks it) and `docs/INTERVIEW_NOTES.md` (the 12 questions in SPEC 18.3).
- A fresh clone from GitHub, installed by the README steps, passes the worker and app checks.

Final checklist (SPEC 18.2):

- [x] A fresh clone plus the README steps rebuilds everything without help
- [ ] R1 to R5 literally true with numbers from `reports/metrics.md` (after launch)
- [ ] Every event kind seen in production, or listed as not yet seen (after a few weeks live)
- [x] Grounding, caps, quiet hours and row-level security tests pass
- [ ] `reports/backtest.md` has every metric (waits on gate H8)
- [ ] Ideas rules verified by test (done) and by the lawyer review (gate H10)
- [ ] Data license chosen and applied (gate H7)
- [x] CI is green
- [ ] `gitleaks detect` clean over the whole history (CI scans each push; the owner runs
      `make secrets` once with gitleaks installed)
- [x] No commit names an AI author or carries a Co-Authored-By line (checked over the
      whole history). Files name the LLM's model id where the code needs it.
      `app/.claude/settings.json`, an editor plugin setting, is tracked; the owner decides
      whether to remove it from the repo
- [x] `docs/METHODOLOGY.md` explains every number in plain English

### Morning briefing (built 2026-12-09, the owner's request)

- Briefing tab, the `briefing` job at 9:00 on trading days, one notification with a Settings
  switch.

### New-stock catch-up (built 2026-12-09, the owner's request)

- A stock added for the first time gets its history, analyst ratings, earnings date, SEC
  numbers and recent filings at once (`catchup` job, `stock-added` function, `catchup`
  workflow). To make it start within minutes instead of at the next tick, the owner creates a
  fine-grained GitHub token (this repository, Actions: read and write) and sets
  `GITHUB_DISPATCH_TOKEN` on the functions (`GITHUB_REPO` is set).
- 2026-12-09: all migrations through 20261210170000 pushed to the hosted database and all
  8 Edge Functions deployed, with the owner's OK. `ANTHROPIC_API_KEY` set on the functions
  for Ask.

## Next

1. Done: gates H1 and H2. Every key passes `worker/scripts/check_keys.py`.
2. Done: pushed to github.com/aarushM923/tidings; CI is green (worker, app, Supabase, secret scan).
3. Done: the app opens on the owner's iPhone in Expo Go (`npx expo start --go --tunnel` from `app/`).
4. Owner: run `make github-secrets` once. It copies DATABASE_URL, SEC_CONTACT_EMAIL,
   FINNHUB_API_KEY and ANTHROPIC_API_KEY from `.env` into GitHub Actions secrets. Until
   then the scheduled jobs skip with a warning.
5. H3: toll-free number +1 855 463 4568 bought on 2026-12-08. The verification form still
   needs a website with the privacy policy and a screenshot of the text consent screen;
   both get made, then the owner submits the form. H4 (Apple and Google accounts) is next
   for the owner. Neither blocks Phase 1.
6. Done: gate H6, the owner approved the screens on 2026-12-08 after one design pass.
7. Done: Phase 2 hosted setup and the owner's phone sign-up.
8. Phase 3 acceptance: the owner reads one week of real events on the phone (Updates and
   Company screens) and reports anything wrong or missing. The worker's duplicate check
   (`select dedupe_key, count(*) from events group by 1 having count(*) > 1`) must find
   none. Then Phase 4.
9. Done: Tiingo key added; charts show the past year.
10. Owner, gate H5: buy the sending domain and set up Resend (`docs/GATES.md`, H5). Then
    the email functions get deployed and turns on live mode for the owner only.
11. Phase 4 acceptance: the owner and his dad get every message type on real phones, and
    one-click unsubscribe works from Gmail. Push works in Expo Go on iPhone; Android phones
    need a development build (Expo removed push from Expo Go on Android).

12. Owner, gate H3 (after approval): the steps "When Twilio approves" in `docs/GATES.md`.
    Then Phase 5 acceptance: a real alert text reaches the owner, STOP turns texts off and
    START turns them back on.

13. Owner, gate H8: choose how to get 15 years of prices. Either one month of Tiingo Power
    ($30), which fetches everything in minutes, or the free Tiingo plan, which allows about
    45 stocks an hour, so about 9 hours spread over one day (the command resumes on its
    own). Then `make backtest` writes `reports/backtest.md`.
14. Owner, gate H9: read `reports/backtest.md` and decide whether Ideas launches.
15. Owner, after H8: put your own user id in `settings.ideas_preview_users` (it can be
    done for you), then run `cd worker && .venv/bin/python -m tidings ideas --dry-run` and look at
    the Ideas preview in the app. Only you see it.
16. Owner: allow pushing the new database migrations (usage metrics, Ideas publishing, ask
    and the LLM ledger, check-up) to the hosted database, and deploying the changed and new
    Edge Functions (open, unsubscribe, resend-webhook, verify-phone, twilio-inbound, ask).
17. Owner, to try the check-up before gate H12: your user id goes in
    `settings.checkup_preview_users`, then enter shares on a few Company screens.
18. Owner, gate H12: a securities lawyer reads the Check-up screen and its copy (SPEC 19).
19. Owner: read `docs/legal/` and fill in the contact email and state. Then, after gate H4,
    run `create_review_account.py` and follow "Build and submit" in `docs/STORE_LISTING.md`.

## Open questions

- Phase 0 acceptance still needs H3 and H4 submitted by the owner.
- Sign-in email goes through Resend without a domain, so it reaches only the owner's own
  email. The Resend domain from gate H5 is needed before anyone else can sign up (see
  DECISIONS).
- Push works in Expo Go on iPhone only. If the owner's dad uses Android, he needs a
  development build (`eas build --profile development`), which is free on Expo's plan.
- Data license (H7): recommended option costs about $250 to $500 a month, well above the
  SPEC 16 running cost. The owner decides before launch.
- LLM sentences may name a headline's subject even when it is a word the app's own copy
  avoids (for example "AI policy"). Logged in DECISIONS; the owner can overrule.
