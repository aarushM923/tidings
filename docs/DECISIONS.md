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
- `DELIVERY_MODE=console` by default plus `DELIVERY_ALLOWLIST`. Reason: the working rules say ask before messaging anyone but the owner; real sends need both switches.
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

## Phase 3 (2026-12-08)

- The LLM is called with no temperature setting. SPEC 9.4 asks for temperature 0, but the current Anthropic SDK and model accept only the default and return an error otherwise. Consistency comes from the fixed prompts, a JSON schema the answer must match (structured output), low effort, and the grounding check. Default model `claude-haiku-5-5`; `LLM_MODEL` in `.env` overrides it.
- When an answer is over its word limit, the retry asks for three quarters of the limit (18 words for a price reason, 33 for a filing). Reason: in a live test the model came back 2 or 3 words over twice in a row when the retry only repeated the limit; with the margin, four of four real 8-Ks passed.
- The grounding check treats numbers glued to letters as names, not amounts ("Q1", "8-K", "10b5-1"), and understands "$4.5M" and "$13 billion" as 4,500,000 and 13,000,000,000. Rounding is not allowed: "6%" does not match "6.2%".
- The copy rule's banned words (SPEC 12.4) are checked on every LLM sentence, with the dramatic verbs from 9.4. A subject named in a headline or filing (for example "AI policy" in a news story) is reported as written. Reason: it is the news, not the app's own voice. The owner can overrule this.
- 8-K items not in the SPEC 9.1 table get tier 2 (daily digest), so they are never lost and never alert. Item 9.01 is ignored. Amendments (8-K/A, 6-K/A, 4/A) are skipped.
- An `earnings_upcoming` event fires when the report is 1 or 2 trading days away (SPEC says 2). Reason: a stock added the day before its report still gets the heads-up. The dedupe key keeps it to one per quarter.
- The news filter matches the short name case-sensitively as whole words. The 5-a-day cap keeps the 5 most recent headlines; the duplicate check still keeps the earliest of two near-identical headlines.
- Form 4: only open-market purchases (code P) and sales (code S) count; option exercises, gifts and tax withholding do not. Each filing's buys and sales are added up separately. A Form 4 in a company's filing list where the company is the owner of another company's shares is ignored.
- Filings older than 7 days are not turned into events. A stock added today shows its last week of filings, not its whole history.
- A price move's reason is asked for again only when a new headline arrives, the move reverses, or it reaches the next 2% level (the most sensitive setting). With no headlines the event says "No clear news explains this move yet." without calling the LLM. Reason: cost, and the reason stays stable while the price wiggles.
- Every event stores `payload = {sources: [{name, url}], numbers: [{label, value}], ...}`, the shapes the app shows directly, plus kind-specific fields (insider role and value, analyst counts, price details).
- New table `earnings_calendar` (one row per company per fiscal quarter) for the Company screen's next report date. The morning earnings run also asks Finnhub for watched companies with no future date saved, once a day.
- During market hours the tick writes each watched symbol's latest price to `quotes_daily`, so the last tick after 16:00 leaves the day's close. Charts fill in from these rows. Finnhub's price history is a paid feature; a free Tiingo key would fill the past year at once (asked of the owner).
- Earnings and sync run once per time slot: a slot is open for 75 minutes after its New York time, and a job that already succeeded in the slot (per `job_runs`) is skipped. `--force` runs a job at any time; manual runs from the Actions tab and `make sync-local` use it. Reason: the cron files wake the worker several times around each slot to cover daylight saving and late starts.
- Scheduled workflows skip their steps with a warning while the `DATABASE_URL` secret is missing, instead of failing every 15 minutes. `make github-secrets` copies the four keys the jobs need from `.env` into GitHub without showing them.
- The worker's database tests now run in CI's Supabase job against a freshly migrated database, so the plain SQL is tested on every push. The Supabase CLI version in CI is pinned (a "latest" lookup was rate-limited once).
- A database test once used `db.run_job`, which commits, so its setup was saved to the local development database and removed the local test accounts' watchlist rows. Those rows were local only and could not be restored; the hosted database was not touched. Database tests now never call anything that commits.
- A price move keeps its earlier checked reason when a later answer finds no clear cause, as long as the move is still in the same direction. Reason: in the first GitHub run, more Microsoft headlines made the model answer "No clear news explains this move yet." and a good, grounded reason disappeared. After a reversal the new answer is used.

## Design change after H6 (2026-12-09)

The owner tried the app on real data and asked for a more attractive, more interactive look.
Shown two directions (a calmer one inside SPEC 12.3, and a bolder one with cards), the owner
chose the bold one with the chart range buttons from the calm one. This replaces parts of
SPEC 12.3 and one line of 12.5. Both versions are kept: the spec text is unchanged, and
this entry is what the app follows.

- Cards are allowed: rounded blocks (radius 14) on a slightly darker background, no shadows
  and no gradients. Lists of stocks and events are cards. Replaces "No cards" in 12.3 and
  "Everything in rounded cards with drop shadows" in 12.5 (still no shadows).
- Green and red now also tint a card or a chart when the whole card is about a rise or a
  fall: the Company header card and its chart, the lead story on Updates, the Event header,
  and the watchlist line for the month. A signed number is always printed next to the color,
  so color is still never the only signal. Percent changes sit on solid green or red badges.
- The Company chart is interactive: 1D, 1W, 1M and 1Y buttons, drag to read the price at any
  point, a dot on each point with an event (tap it to show the event), a shaded area under
  the line, and a dashed line for the previous close on 1D. Replaces "one 1.5-point line in
  ink, no fill" in 12.3.
- The analyst counts show as one bar split into buy, hold and sell, with the counts printed.
- New colors (card, up tint, down tint, badge text) are checked by the contrast test against
  every text color, in light and dark: all at least 4.5 to 1.
- 1D and 1W need prices from during the day, which Finnhub's free plan only gives as the
  latest quote. The tick now records each quote it reads (every 15 minutes) in a new table,
  `quotes_intraday`, and deletes rows older than 10 days. Until a stock has prices from more
  than one day, 1W uses daily closes. 1Y says "since <date>" until a year of closes exists.
- `EventRow` was replaced by `EventCard` everywhere and deleted (the owner left file
  clean-up to judgment on 2026-12-09).
- The Phase 1 screenshots in `docs/img/` show the old design.

## Watchlist ratings, chart history and repo clean-up (2026-12-09)

- The owner asked for a recommendation on each stock. The app does not give its own buy or
  sell calls: that would be personal investment advice (SPEC 11.6 and the risk table in 15).
  Each watchlist card instead shows the published analyst ratings for that stock (buy,
  hold and sell counts with a small bar), the same for every reader, from Finnhub's monthly
  counts that the Sunday sync already stores. The Company page shows the same with last
  month's counts. The rules-based monthly Ideas (SPEC 11) stay the app's own research output.
- Charts were empty on real data because only one daily close existed. The tick now fills a
  year of daily closes from Tiingo for any watched stock with fewer than 200 closes, three
  stocks per tick, never overwriting a stored close. `make backfill-prices` does all of them
  at once. Tiingo's free plan is personal use only, which fits while the owner is the only
  user; docs/DATA_LICENSING.md still decides the plan before invitees join.
- The Company page opens on the first range that has at least two points (1D, 1M, 1Y, 1W)
  instead of a blank chart.
- SPEC 4 lists "No intraday charts. Daily closes only." as a non-goal. The owner's request
  for 1D and 1W ranges (2026-12-09) replaces that line: 1D and 1W draw the 15-minute prices
  the tick records; 1M and 1Y still use daily closes. No new data source is involved (the
  prices are the same Finnhub quotes the tick already reads).
- The local working-rules file for the coding assistant is no longer in the repository; it
  stays on the owner's machine and is ignored by git. Older commits still contain it.

## Portfolio check-up added to the spec (2026-12-08)

- SPEC section 19 adds a portfolio check-up: optional share counts, look-through exposure to one company or sector, fund overlap and fund costs, built in Phase 10. Reason: the owner wants recommendations users can rely on; no model reliably predicts returns, but these facts about a user's own holdings hold whatever the market does.
- SPEC 4 and 17 now allow optional share counts, used only by the check-up. Cost basis stays out. Reason: concentration and cost checks need amounts; cost basis is not needed and is more sensitive.
- New gate H12: a securities lawyer reviews the check-up before `CHECKUP_ENABLED` turns on. Reason: unlike Ideas, the check-up uses a user's own holdings, so it sits closer to personalized advice.
- The Ideas rules (11.3, 11.4, 11.6) are unchanged. Not a post-registration change.

## Phase 4 (started 2026-12-09)

- Phase 4 is built while Phase 3's acceptance week runs, at the owner's request ("ok now
  go"). The week of review and the duplicate check still have to pass before Phase 4 is
  accepted. Nothing is sent to anyone while building: `DELIVERY_MODE=console` prints
  messages, and live sends go only to user ids in `DELIVERY_ALLOWLIST` (the owner).
- A price move alerts again at each new multiple of the threshold, so "never twice on the
  same channel" is checked per level: `deliveries.alert_level`, stored negative for a fall.
  Reason: SPEC 9.2 wants 3%, 6% and 9% alerts from one event, and a move that reverses
  during the day must count afresh.
- Each message has a `message_id`; rows sent together share it, so a merged message counts
  once against the daily cap. Digests and weekly summaries use a `bundle_key` such as
  `digest:2026-12-09` with its own unique index. Reason: SPEC 9.5, every job idempotent.
- A run writes its rows as `queued` before sending and only sends what it inserted. Sends
  are never retried; a failure is stored as `failed`. Reason: a retry after a timeout could
  deliver the same message twice.
- Only tier 1 events from the last 12 hours are dispatched, and a price move only on its
  own trading day. Reason: covers a few missed ticks without pushing old news to someone
  who adds a stock in the evening.
- Merged messages: the push title is "3 updates" and the body lists them ("AAPL down 6.2%,
  MSFT 8-K, NVDA earnings beat"); the email subject is "AAPL down 6.2%, MSFT 8-K and NVDA
  earnings beat". Reason: the spec's single line split into title and body, without the
  colon the owner asked to avoid.
- When held alerts include the same move at two levels, it is told once with the latest
  numbers.
- A user's first digest looks back 24 hours. "Earnings this week" lists the upcoming
  reports the earnings job has found (1 or 2 trading days ahead).
- The weekly push goes to users with both the weekly summary and notifications on.
- Email links go through the `open` Edge Function, which redirects to `tidings://...`,
  because mail apps do not open app links. It only allows the app's own screens.
- The unsubscribe link acts when opened and answers in plain text. Reason: Supabase serves
  pages on its own domain as plain text, so a confirm page with a button is not possible
  there. Risk: a mail scanner that opens links could unsubscribe someone; revisit once the
  domain from H5 can host a confirm page. One-click unsubscribe from Gmail uses POST.
- A spam complaint turns email off, like a hard bounce. Reason: emailing someone who marked
  the mail as spam hurts delivery for everyone.
- Texts need `SMS_LIVE=true` on top of live mode. Reason: the toll-free number is not
  verified yet (H3), and unverified sends are blocked by carriers.
- Created the Expo project `@aarushm923/tidings` on the owner's Expo account (`eas init`),
  so phones can get push tokens. Its id is in `app/app.json` (it is not a secret).
- The app registers its token through a database function, `register_push_token`, which
  moves a token to the signed-in account. Reason: a phone that changes account must stop
  getting the old account's alerts.
- Local Supabase: the CLI copies the hosted project's image versions into
  `supabase/.temp/` (gitignored) and then stalls downloading them. The pins for Postgres and
  PostgREST were set aside (`*.hosted`) so the local stack uses the images on this Mac.

## Phase 5: texts (2026-12-09)

- Phone codes use Twilio Verify, not codes we generate and store. Reason: Verify handles
  expiry, retries and fraud limits, and costs about 5 cents a check.
- The phone check lives in the `verify-phone` Edge Function, which writes the profile and
  the consent with the service role. Reason: the app may not set `phone`,
  `phone_verified_at` or consents itself, so a confirmed number can only come from a right
  code.
- The function refuses the check unless the consent text sent by the app is the stored
  wording, word for word. Reason: the record must match what the person saw.
- Keyword matching is on the whole message ("Stop." counts, "please stop sending" does not),
  following the carrier list (STOP, STOPALL, UNSUBSCRIBE, CANCEL, END, QUIT; START, UNSTOP,
  YES; HELP, INFO). Twilio also blocks texts to a number after STOP on its own, so the
  function sends no second reply to STOP.
- START only turns texts back on for a number confirmed with a code.
- The monthly text budget counts 2 cents a text (the price plus carrier fees with a margin),
  so $50 is 2,500 texts. Past it, texts are capped for everyone until the 1st of next month
  (New York time) and the dispatch job logs an error the owner sees in GitHub.

## Phase 6: analytics (2026-12-09)

- "Active" counts any logged app event or an email link click. Email clicks come from the
  `deliveries.clicked_at` that Resend's webhook fills, so the `email_click` app event is not
  needed (the click opens a browser first, and the app cannot tell where it came from).
- app_open is logged at most once per half hour per phone. Reason: weekly active users only
  needs one a week, and this keeps the table small.
- Rates use the last 28 days and count messages, not rows: a merged push or one sent to two
  phones counts once.
- The scheduled metrics run shows the report on the GitHub Actions run page rather than
  committing it. Reason: every commit in the repo is authored by the owner, so a bot must
  not commit. The owner runs `make metrics` and commits `reports/metrics.md` when the
  numbers are needed (for the resume lines in SPEC 3).

## Phase 7: Ideas model and backtest (2026-12-09)

These are readings of the pre-registered rules (SPEC 11.3, 11.4), all made before any price
or backtest result was seen. None changes a rule; each fills in a detail the rules leave
open.

- Revenue: `Revenues`, and its ASC 606 name `RevenueFromContractWithCustomerExcludingAssessedTax`
  for the same number, since most companies switched names in 2018. Cost of revenue:
  `CostOfRevenue`, then `CostOfGoodsAndServicesSold`, as the spec lists.
- A restated number (a later filing reporting the same period) replaces the earlier one from
  its own filing date on.
- A quarter is a period of 75 to 105 days, a fiscal year 340 to 390 days (52 and 53-week
  years). Q4 is derived only when exactly three quarters of that year are known. The last 4
  quarters must be consecutive (75 to 105 days apart), or TTM is missing.
- "More than 15 months old" is measured from the period end: 457 days.
- Shares outstanding: `dei:EntityCommonStockSharesOutstanding`, the latest known at t.
  Market cap uses the raw close at t (not split-adjusted), which matches the share count.
- Momentum uses adjusted closes at month-ends: the price at t minus 1 month over the price at
  t minus 12 months, minus 1.
- Z-scores use the sample standard deviation (n - 1).
- Top-20 robustness check: 20 stocks at 2 per sector is impossible with 9 sectors, so it uses
  at most 4 per sector, the same share of the portfolio as 2 of 10.
- Trading cost: 0.1% times the sum of absolute weight changes, taken from the money invested
  at each rebalance. Starting from cash costs 0.1%. Weights drift with returns during the
  month, so even unchanged holdings trade a little to get back to equal weight.
- Turnover in the report is one-way (half the sum of absolute weight changes), times 12.
- Risk-free: the DTB3 rate known at each month-end divided by 12, earned over the next month.
- A pick with no price at the next month-end (a merger) is dropped for that month and the
  rest are reweighted equally.
- Monthly returns run from January 2012 (the first portfolio forms at the end of December
  2011), so prices start in January 2010 for the first 12-month momentum.
- 15 years of prices live in Parquet files under `worker/data/backtest/` (gitignored), not in
  Postgres, to stay inside Supabase's free storage (SPEC 7).

## 2026-12-09: Ideas publishing details (Phase 8)

- Entry price is the close on publication day (SPEC 11.5). The job runs at 6:00, before that
  close exists, so it stores the latest close and the 17:30 scoreboard job replaces it with
  the publication-day close. Exits use the close on the next publication day.
- The scoreboard index chains between publications: equal weights at each publication,
  drifting with prices during the month, so it matches holding the ideas with no trading.
  The backtest charges trading costs; the scoreboard shows plain price changes and says so.
- Evidence percentiles are the share of the scored list below the stock, rounded down, so
  the text never overstates.
- The summary is written by the language model only from the evidence card, at most 45
  words, and is checked for advice words (buy, sell, should, target, guaranteed). If the
  check fails, or no model is set, a fixed template from the card is used instead.
- Dry runs live in the same `picks` table with `dry_run = true`. A real publication for the
  month replaces the dry run, and a real publication is never overwritten.
- The live ideas job reads prices from the same Parquet files as the backtest and adds the
  missing days each month, because Supabase holds only one year of prices.
- The app's Ideas hooks live in `src/lib/ideasHooks.ts`, not `src/state/`, so Ideas code
  cannot import the store that holds the watchlist (SPEC 11.6).

## 2026-12-09: Risk factor changes (Phase 10)

- Item 1A is the longest stretch between an "Item 1A" heading and the next Item heading, so
  the line in the table of contents is never taken for the section.
- Paragraphs are compared by their five-word phrases against the whole other section, not
  paragraph against paragraph. A paragraph is new when fewer than half of its phrases appear
  anywhere in the previous section. Tried first: matching paragraph pairs with difflib at
  0.8 similarity. On Apple's and Microsoft's real filings it took 5.6 seconds a pair and
  reported paragraphs split by a page break, or lightly edited, as added and removed.
- A 10-K is compared with the previous 10-K and reports new and removed paragraphs. A 10-Q
  is compared with the latest earlier 10-K or 10-Q and reports new paragraphs only: many
  10-Qs (Apple's, for one) list only the risks that changed and refer back to earlier
  filings for the rest, so a paragraph missing from a 10-Q has not been dropped.
- The event is tier 2 (SPEC 9.1): it goes in the daily digest, not an instant alert.
- The summary prompt (RISK_FACTORS_V1) is new; SPEC 9.4 has no wording for it. It follows the
  filing summary's rules and adds "no judgment of how serious a risk is". The fallback states
  only counts and dates.

## 2026-12-09: The ask function and the LLM cap (Phase 10)

- One ledger, `llm_usage`, holds the tokens and cost of every LLM call from the worker jobs
  and from ask. Both add up the New York month before calling the model and stop at $20
  (SPEC 16); the worker then uses its templates and ask says questions are paused until the
  1st. The worker writes its row after the job's own transaction, even when the job failed,
  so a failed run's spending still counts. Until now the cap was only an estimate; nothing
  enforced it.
- ask uses only stored data: events from the last 90 days (at most 25), the 3 newest filings
  with a stored excerpt (4,000 characters each), the last 3 fiscal years of revenue, gross
  profit, net income, assets and liabilities, and a year of closes. The Sunday sync now
  stores those yearly numbers for watched companies in `fundamentals`.
- The answer must cite numbered sources and pass the worker's grounding rules, ported to
  TypeScript: every number in it appears in a cited source, at most 80 words, no advice
  words. One retry, then "Tidings has nothing stored that answers this question."
- Questions about buying, selling or where the price is going are recognised by a pattern
  and get the 5 most recent updates instead, without calling the model. A question about
  what insiders bought or sold is a fact and is answered.
- 20 questions a user per New York day, counted in `ask_log`. The question text is never
  stored or logged.
- The prompt version is ASK_V1. Same model as the worker (`claude-haiku-5-5`, or LLM_MODEL).

## 2026-12-09: The portfolio check-up (Phase 10, SPEC 19)

- Hidden behind `CHECKUP_ENABLED = false` (app) and `settings.checkup_enabled` (database)
  until gate H12. While off, the database refuses shares from anyone not in
  `settings.checkup_preview_users`, and the app shows no share fields or Check-up link to
  them. Sample mode shows it in development builds only, for review.
- Entering shares adds the stock to the watchlist; removing it from the watchlist deletes
  the shares. Both are database triggers, so the app cannot get them out of step.
- Thresholds as SPEC 19.2: one company 20%, one sector 40%, fund overlap 50%, expense ratio
  0.50%. Findings are ordered by how far past the line they are, (value - line) / line, and
  at most 5 show. Numbers are rounded with the largest-remainder method, so the parts of a
  sentence add up to its total.
- Added a table SPEC 19.4 does not list: `fund_other`, the part of each fund that is not
  common stock Tidings can match (cash, bonds, derivatives, shorts). Without it the check-up
  could not say how much of the money it could not see into. A fund that borrows to hold
  more than 100% in stock is stored with 0, not a negative number.
- Fund positions get tickers in three steps: CUSIPs matched in earlier filings, then OpenFIGI
  (free, no key: 25 requests a minute, 10 ids each; the client stays at 20), then an exact
  company-name match against securities, ignoring legal words like Inc and Corp. A name
  shared by two securities is never matched. Anything left counts as Other.
- Holdings come from the newest NPORT-P (not amendments). Fees come from the newest 485BPOS
  with XBRL, the prospectus in force; the net ratio wins over the gross one when a fund has a
  waiver. Unit trusts such as SPY tag no fees in XBRL, so their cost shows "Cost not found".
  The S&P 500 sector weights come from SPY's matched positions.
- The check-up job runs on trading days at 17:30 New York time after the closes, and the fund
  data refresh is part of the Sunday sync. Logs carry only counts and fund tickers. Nothing
  under `tidings/ideas` or the app's Ideas code reads holdings or check-up results; tests
  check both.

## 2026-12-09: Launch prep (Phase 9)

- The legal pages are Markdown in `docs/legal/`, shown by GitHub from the public repo, so they
  work now without turning on GitHub Pages. Settings links all three; the text consent step
  links the text terms and privacy policy. The contact email and the governing state are
  left for the owner to fill in.
- Store reviewers cannot read an emailed code, so one fixed email, `app-review@example.com`,
  signs in with a 6-digit password instead. The owner creates it with
  `worker/scripts/create_review_account.py`, which turns every email off for it (example.com
  receives no mail) and gives it five stocks. The code lives only in the review notes.
- EAS profiles: development (development build, internal), preview (internal), production
  (store, build number counted by EAS). The app declares no non-exempt encryption, so Apple
  does not ask about export rules on each upload.

## 2026-12-09: Morning briefing tab (the owner's request)

- New Briefing tab, second after Watchlist. At 9:00 New York time on trading days the
  `briefing` job writes each person's briefing and stores it in `briefings`; the tab shows the
  latest one. A stored briefing, written by the worker, means the tab and the notification
  always say the same thing, and the numbers are tested in one place.
- Contents: every event for their stocks stored since 16:00 on the previous trading day
  (price moves left out, since they happened in yesterday's session), earnings today and in
  the next 7 days, each stock's last close and day change (biggest move first), and SPY and
  QQQ. No LLM: every line is a stored summary or a stored number.
- One notification, "Your morning briefing", with the headline as its text. On by default
  with a switch in Settings, skipped when 9:00 falls in the person's quiet hours, and not
  counted against the 4-a-day alert cap. No email: the 7:00 digest already covers email.
- Briefings are deleted after 30 days by the Sunday sync.
- Known gap: on half days (the day before Christmas, for example) the market closes at
  13:00, but the briefing still counts from 16:00, so events between 13:00 and 16:00 that day
  are only in Updates.

## 2026-12-09: Fill a newly watched stock at once (the owner's request)

- Found when the owner added AMZN and NOW: a stock nobody watched before showed no chart until
  the next tick, no analyst ratings until Sunday, and no earnings date until the 7:00 run.
- `worker/tidings/catchup.py` does it all at once with the same code those jobs use: a year of
  closes, analyst ratings, the next earnings date, yearly SEC numbers and filings from the last
  7 days. `securities.caught_up_at` records it, so each stock is filled once.
- Two triggers: every tick catches up any watched stock that needs it (in a savepoint, so a
  failure there never undoes the tick), and the app calls the `stock-added` Edge Function after
  an add, which starts the `catchup` GitHub workflow so the stock fills in a couple of minutes.
  The function only acts for a stock on the caller's own watchlist that was never filled.
- The workflow ignores which stock was added and catches up every one that needs it, so two
  quick adds are both covered even if GitHub drops one of the two queued runs.
- A stock whose step failed (a timeout, for example) is left for the next run; funds get only
  the closes.
- Lesson: code on main had started to read columns the hosted database does not have yet
  (`briefing_on`, `llm_usage`). Schema pushes have to go out with the code that needs them.

## 2026-12-09: Fill a new stock in seconds, inside the stock-added function (the owner's request)

- The owner asked for an added stock to show its data at once; a GitHub workflow takes one to
  two minutes to start, and scheduled runs start late or not at all.
- The stock-added function now fills the screen data itself before it answers: a year of
  closes (Tiingo), the latest price, analyst ratings and the next earnings date (Finnhub).
  Tested end to end on the local stack: 0.7 seconds. The app waits for it and the screens
  load again when it answers (`dataVersion` in the store).
- The rows are built by `supabase/functions/_shared/catchup.ts` exactly as the worker builds
  them (same dedupe keys, same text, closes never overwritten), with tests that pin the worker's
  values, so whichever writes first, the other changes nothing.
- The yearly SEC numbers and the filings stay in the worker (XBRL and filing parsing are not
  duplicated in TypeScript); they come from the `catchup` workflow when the GitHub token is
  set, or the next tick.
- Limits: Tiingo's free plan allows 50 requests an hour, and one new stock is one request, so
  this is fine at this size; the worker's backfill fills any stock the function could not.
- Fix: an earlier commit ran prettier with its default settings over five app files and
  rewrote their formatting; the hand formatting is restored.
- Follow-up the same night: FATE was added 17 minutes before the new function went live and
  stayed empty, because the app asked only once, at the add. Now the Watchlist also sends any
  stock with no stored price to stock-added when it loads (once per app session per stock),
  so a missed or failed fill repairs itself the next time the app is opened.

