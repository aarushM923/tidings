# Decisions

One line per decision, with its reason. Newest at the bottom. "Post-registration change"
marks any change to the pre-registered Ideas rules (SPEC 11.3, 11.4).

## Phase 0 (2026-12-05)

- Repo is public under the owner's GitHub account; commits are authored only by the owner. Reason: SPEC 5 needs a public repo for free Actions minutes, and the owner asked that no assistant appear as a contributor.
- SPEC.md is a Markdown transcription of the PDF; the PDF wins if they differ. Reason: plain text is easier to search and diff than a PDF.
- Worker uses a plain venv (`worker/.venv`) and pip with `pyproject.toml`. Reason: Python 3.11 ships with the Mac; no extra tools for the owner to learn.
- Supabase CLI runs through npm (`npx supabase`, pinned in the root package.json). Reason: Homebrew is not installed; npm is.
- Local Supabase needs Docker Desktop. Reason: `supabase start` runs Postgres in Docker. Added to gate H1.
- Tests block every network connection except 127.0.0.1 (tests/conftest.py). Reason: SPEC 14, tests never call a real service; a missing fake should fail loudly.
- `DELIVERY_MODE=console` by default plus `DELIVERY_ALLOWLIST`. Reason: CLAUDE.md says ask before messaging anyone but the owner; real sends need both switches.
- Cron files wake the worker on wide UTC windows; `tidings/clock.py` decides in New York time with the NYSE calendar. Reason: SPEC 5 and 9.5, DST and holidays handled in code.
- Logs pass through a scrub filter that masks any email or phone. Reason: SPEC 17, the repo and Actions logs are public.

## Service check against SPEC 8 and 16 (2026-12-05)

No endpoint the spec treats as free is now paid. Differences:

- LLM model id is `claude-haiku-5-5` ($0.10 per million input tokens, $0.50 per million output). Expected cost about $1 a month, well under the $20 cap.
- Twilio at the spec's maximum (500 users x 2 texts a day, about 30,000 segments) would cost about $375 a month (base $0.0083 plus carrier fee about $0.004 per segment, number $2.15 a month). Decision: keep the SPEC 16 hard cap; the worker counts segments in `job_runs.stats` and stops texts and alerts the owner once the month's estimated spend passes $50. Reason: real volume is far lower (texts are opt-in and tier 1 only), and the cap keeps cost bounded.
- Twilio Verify costs about $0.058 per successful phone check. Logged; one check per user is under $30 for 500 users.
- Supabase built-in email only delivers to project team members, 2 emails an hour. Decision: sign-in codes go through Resend as custom SMTP, so the domain and Resend part of gate H5 is needed before other users sign up (Phase 2 owner-only testing works without it). Reason: without it no one but the owner can get a code.
- Supabase email code is 6 digits only if `{{ .Token }}` is in both the Magic Link and Confirm signup templates. Will be set in `supabase/config.toml` and the dashboard in Phase 2.
- Supabase free projects pause after 7 days without activity. Decision: the scheduled worker jobs touch the database every weekday, which counts as activity. Reason: no extra keep-alive job needed once tick runs.
- GitHub disables scheduled workflows after 60 days with no repo activity. Logged in METHODOLOGY later; the owner will get an email from GitHub and can re-enable.
- Finnhub free earnings calendar covers about 1 month of history, US only; company news is North America only. Fine for live alerts; not used for the backtest.
- Finnhub terms forbid redistributing data "or derived results" on free plans. Handled at gate H7 (docs/DATA_LICENSING.md).
- Tiingo Power is $30 a month for individuals ($50 for internal business use) with 30+ years of history. Still matches gate H8.
- Expo SDK 58 is current. Expo Go cannot receive remote push notifications, so push testing in Phase 4 needs an EAS development build (free tier: 15 iOS and 15 Android builds a month).
- Google Play requires new personal accounts to run a closed test with at least 12 testers for 14 days before production. Fits Phase 9 since launch is closed testing anyway.
- Resend free is 100 a day; daily digests to 500 users need Pro ($20 a month), as the spec already says.

## Phase 0 setup with the owner (2026-12-07)

- Hosted Supabase project is in us-west-2 with row level security on by default and no automatic Data API grants. Reason: closest region to the owner; every table must opt in to access through RLS policies.
- Supabase now issues `sb_publishable_` and `sb_secret_` keys; they go in the existing `SUPABASE_ANON_KEY` and `SUPABASE_SERVICE_ROLE_KEY` variables. Reason: the legacy anon and service_role keys are being retired in early 2027.
- `DATABASE_URL` is left for Phase 2, when the worker first writes to the database. Reason: nothing reads it before then, and the owner types the password into it.
- Docker Desktop runs without Rosetta. Reason: Rosetta failed to install on this Mac, and the Supabase images are built for Apple silicon anyway.
- `worker/scripts/check_keys.py` makes one small live request per service and prints only ok or the HTTP error, never a key. Reason: lets the owner confirm keys on purpose; tests still never call real services.
- The app is opened on the owner's phone with `npx expo start --go --tunnel`, with `@expo/ngrok` as an app dev dependency. Reason: the owner's phone is on cellular data, so it cannot reach the laptop over local Wi-Fi.
- Expo Go and the Expo CLI must both be signed in to the owner's Expo account. Reason: Expo Go refuses to open the project otherwise.

## Phase 1 (2026-12-08)

- Screenshots for gate H6 come from the web build at iPhone size (390 by 844), taken with the Chrome already on the Mac (`app/scripts/screenshots.mjs`, `playwright-core` with no browser download). Reason: no iPhone simulator or Android emulator is installed; Xcode needs a macOS update and about 10 GB. This differs from SPEC 13 (simulator and emulator screenshots). The real look is checked on the owner's phone in Expo Go.
- `react-native-web` and `@expo/metro-runtime` added so the app can run in a browser for previews. Reason: fast review without a simulator. No web app ships (SPEC 4 non-goal); the web build is for development only.
- Fonts come from the `@expo-google-fonts` packages, loaded with `expo-font`. Reason: they bundle the SIL Open Font License files of Source Serif 4 and IBM Plex Sans, so nothing is fetched at run time.
- Each font weight is its own family name and `fontWeight` is never set. Reason: Android ignores `fontWeight` on custom fonts.
- Swipe to remove is built on React Native's own PanResponder, with a screen-reader action as the alternative. Reason: no gesture or animation library needed for one gesture.
- Switches use ink for "on" and the checkbox is ink. Reason: SPEC 12.3 keeps green for price changes and the accent for links and the primary button.
- Sample data lives in `app/src/fake/` with a fixed "now" (Tue Dec 8, 2026, 4:30 PM New York) so screenshots do not change from run to run. None of it is real; Phase 2 and 3 replace it.
- The Ideas tab follows `IDEAS_ENABLED` (false). A development-only link (`__DEV__`) opens the Ideas list with sample data for the design review. Reason: the owner must approve those screens at H6, but users never see ideas before H10. Store builds have `__DEV__` false.
- Ideas screens say "Analyst ratings: 41 positive, 5 neutral, 0 negative" and "insider purchases" instead of buy and sell. Reason: SPEC 11.6 bans "buy" and "sell" in Ideas copy; the disclaimer is the only exception. Watchlist and Company screens keep the plain "buy" and "sell" wording.
- `TEXTS_AVAILABLE = false` in `app/src/config.ts` until gate H3. The Text choice is shown with "coming soon" (SPEC 10.4), but the phone field and consent checkbox are fully built so Twilio can see the opt-in screen.
- Onboarding "Done" (step 7) is not a separate screen: finishing the notifications step lands on the Watchlist, as SPEC 12.1 describes.
- New sign-ups start with an empty watchlist; the sample watchlist is only for the tabs. Reason: the add-stocks step should show the real starting state.
- Push notifications carry more detail than SPEC 10.5's example, at the owner's request during H6: the title adds where the price ended up ("AAPL down 6.2% to $345.87") and the body names the source of the reason ("...in an SEC filing this morning"). Filing alerts get their own title ("MSFT: CFO is stepping down") with the form named in the body. Reason: the owner found the short version not useful enough to act on without opening the app. Phase 4 builds pushes in this format.
- Design pass after the owner found the first version plain (H6 feedback): each tab opens with a newspaper-style masthead (the date, the serif title, a 2-point ink rule); section headings get a short 2-point ink rule above them; Watchlist rows show a one-month line of daily closes (64 by 28 points, 1.5-point ink line, no labels); Updates opens with the day's newest important event as a top story with its summary. Reason: more character while keeping SPEC 12.3 (no cards, shadows or gradients; color only for price changes). The small row chart has no guide rules or labels, unlike the full charts in 12.3, because it is too small for them; the row's price and signed change give the numbers.

## Phase 2 (2026-12-08)

- One migration (`supabase/migrations/20261208120000_schema.sql`) holds every table in SPEC 7. Every table has row-level security on, and access is granted by hand table by table: signed-in users read market data and their own rows; the app can never write market data, deliveries or job runs. Reason: the hosted project gives no automatic grants, and writing them out makes each permission visible. 41 pgTAP checks in `supabase/tests/010_rls_test.sql` prove user A cannot read or change user B's rows.
- The app may update only some profile columns. Email changes go through sign-in, and phone and phone check time through the phone check function (Phase 5). Consents can be added but never edited or deleted. Reason: a consent record must show what the user really agreed to.
- The sign-in email template lives in `supabase/templates/code.html` and is set in `supabase/config.jsonc` (not `config.toml`, which this CLI version replaced) for both the sign-up and the returning-user email. Reason: both emails must show the 6-digit code (`{{ .Token }}`) instead of a link.
- The sync job reads `company_tickers_exchange.json`, which has the same rows as `company_tickers.json` (SPEC 8.2) plus each company's exchange. Rows on NYSE, Nasdaq, Cboe and the Texas Stock Exchange are kept. OTC-only rows, rows with no exchange, and tickers for preferred shares, warrants, units and rights are dropped. Class shares like BRK-B stay. Reason: SPEC 8.3 covers US-listed stocks and ETFs, and nobody follows a warrant as a company. Result on 2026-12-08: 10,341 SEC rows become 6,425 securities.
- 38 popular ETFs are listed in `worker/tidings/universe/etfs.py`, because SEC's list leaves out funds that are a series inside a larger trust (QQQ, IWM, VOO, VTI). Other SEC rows count as ETFs when the name has the word ETF or ETN, or starts with SPDR, iShares or ProShares. Reason: SPEC 8.3 polls SPY and QQQ, and users should find the common funds.
- Names come first from the S&P 500 list ("Apple Inc."), then from the ADR and ETF lists, then from SEC's name tidied up ("BANK OF AMERICA CORP /DE/" becomes "Bank of America Corp"). Short names for the news filter follow SPEC 9.3 exactly, removing suffixes from the end of the name only.
- Only the six Indian ADRs are marked `adr` for now. Other foreign companies (TSM, for example) stay `stock` until the Phase 3 filings code sees them file 6-Ks. Reason: the SEC list does not say which listings are ADRs.
- The sync refuses to write if the S&P 500 list has fewer than 490 rows or the new list is under 80% of the active securities. Securities that leave the list are marked inactive, never deleted. All steps run in one transaction, and `job_runs` records the failure. Reason: a cut-off download must never empty the table or break old watchlists.
- Downloads are cached in `worker/data/cache/` for 20 hours. SEC requests name the app and the contact email, as SEC requires (SPEC 8.2). Wikipedia requests use a generic app name with no personal details. Analyst trends join the sync in Phase 3, when the Finnhub client exists.
- The sync's database tests run inside a transaction that is rolled back, so they never change the local data. They skip themselves when local Supabase is not running, as in CI's worker job.
- The app keeps the sign-in session in the phone's secure storage, split into 1,800-character pieces. On the web preview it uses the browser's localStorage. Reason: secure storage warns above 2 KB, and Supabase sessions are often bigger.
- The app has two modes. When `app/.env` has the Supabase URL and key, it uses the real account. Without them, or with `EXPO_PUBLIC_SAMPLE_DATA=1` (`make web-sample`), it uses Phase 1's sample data signed in as a sample user. Changes show at once and are saved in the background; a failed save is undone and an alert says so. Prices, charts and updates stay sample data until Phase 3. A stock with no sample data shows its name and "Prices and updates for this stock are not available yet."
- "I already have an account" never creates an account (`shouldCreateUser: false`), and an unknown email gets "No account uses that email." Reason: a typo on sign-in should not make a second, empty account.
- The email a code was sent to is kept in app state, not in the screen's address. Reason: on the web preview the address shows in the address bar and history.
- While `TEXTS_AVAILABLE` is false, onboarding skips the "How should we reach you?" step (4 steps instead of 5), and Settings shows Text and Both greyed out. Reason: SPEC 13 puts that step in Phase 5. Without a confirmed phone, the database refuses texts anyway.
- `delete-account` is an Edge Function. It checks the caller's session, then deletes the user with the service key. Every user table cascades from `auth.users`. `worker/tests/integration/test_delete_account.py` signs up a real local user with an emailed code, creates rows in every kind of table, deletes the account and checks that 0 rows are left.
- Settings' delete confirmation is a native alert, which the web preview does not draw. On the web preview the function was checked by calling it directly; on phones the alert works.
- Hosted sign-in email goes through Resend's SMTP server from `onboarding@resend.dev`, set up by the owner on 2026-12-08 (before gate H5). Reason: on Supabase's free plan the email template cannot be changed while the built-in email is used, and the default email has a link instead of the 6-digit code the app needs. Without a domain, Resend delivers only to the Resend account's own email, so only the owner can sign up until H5 adds the domain.
- Hosted email settings are pushed with `make hosted-email`, which uses `supabase/hosted-email/supabase/config.jsonc`. That file declares only the code length (6) and the two email templates. Reason: pushing the full local config would overwrite hosted settings that should differ from local (site address, email rate limit, connection pool, MFA). Hosted projects default to 8-digit codes; the app's code screen takes 6.
