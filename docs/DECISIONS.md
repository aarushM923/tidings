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
