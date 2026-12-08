# Progress

## Done

### Phase 0: scaffold and slow gates (done except H3 approval and H4)

- Repo layout from SPEC 6, `CLAUDE.md` with the working rules, `SPEC.md` transcribed from the PDF.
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

### Phase 2: accounts and watchlist (built and tested locally; hosted setup needs the owner)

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

## Next

1. Done: gates H1 and H2. Every key passes `worker/scripts/check_keys.py`.
2. Done: pushed to github.com/aarushM923/tidings; CI is green (worker, app, Supabase, secret scan).
3. Done: the app opens on the owner's iPhone in Expo Go (`npx expo start --go --tunnel` from `app/`).
4. Owner decided to keep the current Supabase secret key and Anthropic key. Copy the keys
   into GitHub Actions secrets before the scheduled jobs are turned on (Phase 3).
5. H3: toll-free number +1 855 463 4568 bought on 2026-12-08. The verification form still
   needs a website with the privacy policy and a screenshot of the text consent screen;
   both get made, then the owner submits the form. H4 (Apple and Google accounts) is next
   for the owner. Neither blocks Phase 1.
6. Done: gate H6, the owner approved the screens on 2026-12-08 after one design pass.
7. Phase 2 hosted setup (needs the owner): type the Supabase database password into
   `DATABASE_URL` in `.env`. Then the tables get pushed to the hosted project, the sync job
   fills it, the code email and `delete-account` are deployed, `make app-env` points the
   app at it, and the owner signs up on the phone and builds a watchlist (the Phase 2
   acceptance check). Sign-in codes reach only the owner's email until Resend is set up
   (gate H5).
8. Before the weekly schedule is turned on: copy `DATABASE_URL` and `SEC_CONTACT_EMAIL`
   into GitHub Actions secrets.

## Open questions

- Phase 0 acceptance still needs H3 and H4 submitted by the owner.
- Supabase's built-in email only reaches project team members, so the Resend domain from
  gate H5 is needed before anyone other than the owner can sign up (see DECISIONS).
- Push notifications cannot be tested in Expo Go; Phase 4 needs an EAS development build.
- Data license (H7): recommended option costs about $250 to $500 a month, well above the
  SPEC 16 running cost. The owner decides before launch.
