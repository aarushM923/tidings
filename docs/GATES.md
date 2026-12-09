# Human gates: what the owner does

Each gate is something only the owner can do (accounts, money, legal). The build stops at a
gate until it is done. Gates H1 to H4 belong to Phase 0. H3 and H4 take days or weeks to be
approved, so start them now; the build continues while they are pending.

Never paste a key into a chat, an issue or a commit. Keys go only in `.env` (on your Mac)
and in GitHub Actions secrets.

## H1. Accounts and keys (start of Phase 0)

1. **Docker Desktop** (needed to run Supabase on your Mac). Download from
   docker.com/products/docker-desktop, install, open it once and leave it running.
2. **Supabase.** Sign up at supabase.com, create a project named `tidings` (region: East
   US, free plan, save the database password in your password manager). Then from
   Project Settings > API copy the Project URL, the `anon` key and the `service_role` key,
   and from Project Settings > Database copy the connection string (URI).
3. **Finnhub.** Sign up at finnhub.io and copy the free API key from the dashboard.
4. **Anthropic.** Sign up at console.anthropic.com, add $5 of credit (the minimum; expected
   spend is about $1 a month), create an API key. Set a monthly spend limit of $20 under
   Limits so the SPEC 16 cap is enforced on their side too.
5. **FRED.** Sign up at fred.stlouisfed.org, then My Account > API Keys > request a key.
   Free.
6. **Expo.** Sign up at expo.dev. Install the Expo Go app on your phone and sign in.
7. **Put the keys in `.env`.** In the repo folder, run `cp .env.example .env` (makes your
   own copy of the template), open `.env` in a text editor and fill in each value.
8. **Put the same keys in GitHub.** On github.com open the repo > Settings > Secrets and
   variables > Actions > New repository secret, one per line of `.env` that has a value.
   Use the same names.

## H2. SEC contact (start of Phase 0)

The SEC asks every program that downloads filings to identify itself with a contact email
in the User-Agent header. Pick an address you check (it is sent to the SEC, not shown
publicly) and put it in `.env` as `SEC_CONTACT_EMAIL`, and in GitHub secrets.

## H3. Texting registration (Phase 0, approval can take a few business days to weeks)

US carriers only deliver texts from a toll-free number after it is verified.

1. Sign up at twilio.com. Upgrade from trial by adding a payment method (needed to buy a
   number; the number costs about $2.15 a month).
2. Phone Numbers > Buy a number > Toll-free, with SMS capability.
3. Messaging > Regulatory compliance > Toll-free verification > start a verification for
   that number. Paste the text below. If you have no registered business, choose sole
   proprietor (no business registration number needed).
4. Copy the Account SID and Auth Token into `.env` and GitHub secrets. Create a Verify
   service (Verify > Services > Create, name "Tidings") and copy its Service SID.
5. Say in the build chat when it is approved; texts stay console-only until then.

### When Twilio approves (Phase 5)

1. Verify > Services > Create, name "Tidings", 6-digit codes. Copy its Service SID.
2. In Supabase > Edge Functions > Secrets add TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN,
   TWILIO_VERIFY_SERVICE_SID, TWILIO_FROM_NUMBER (+18554634568), SUPPORT_EMAIL and
   SMS_LIVE=true. Then the build step deploys `verify-phone` and `twilio-inbound`.
3. Phone Numbers > the toll-free number > Messaging > "A message comes in": Webhook, POST,
   `https://<project>.supabase.co/functions/v1/twilio-inbound`.
4. Set the GitHub variable SMS_LIVE to true so the worker sends alert texts.

The opt-in screenshot is added once the consent screen exists (Phase 1). Twilio accepts a
hosted image URL; we will host it on the GitHub Pages site with the legal pages.

### Draft text for the toll-free verification form

**Business or brand name:** Tidings (an individual's project, sole proprietor)

**Website:** the GitHub Pages site for the project (privacy policy and terms), filled in
once published.

**Use case category:** Account notifications

**Use case description:**
Tidings is a free mobile app for a small invited group of individual investors (about 500
people). Users add the stocks they follow to a watchlist. When something important happens
to one of those companies (a large price move, an earnings result, or a major SEC filing
such as an executive change), Tidings can send the user a short text alert. Texts are only
sent to users who opt in inside the app, are limited to at most 2 per user per day, are
not sent during the user's quiet hours, and contain no marketing, promotions or links.

**Estimated monthly volume:** 1,000 to 3,000 messages

**Opt-in type:** Via a mobile app (in-app consent)

**Opt-in workflow description:**
During sign-up, or later in Settings, the user chooses how to receive updates: Email,
Text, or Both. Choosing Text or Both shows a phone number field and a separate, unchecked
checkbox with this exact text: "Text me alerts about stocks on my watchlist. Up to 2 texts
a day. Msg and data rates may apply. Reply STOP to cancel, HELP for help." The box is not
bundled with any other terms. The user must check it, then confirm the phone number with a
one-time code sent by Twilio Verify. The app stores the consent text, its version and the
time. The first message confirms the opt-in and repeats the STOP and HELP instructions.
Users can turn texts off in Settings or by replying STOP at any time.

**Sample message 1:**
Tidings: AAPL down 6.2% today. Likely cause: iPhone forecast cut. Open the app for details.

**Sample message 2:**
Tidings: MSFT filed an 8-K today: CFO change. Open the app for details. Reply STOP to opt out.

**Sample message 3 (first message after opt-in):**
Tidings: You are signed up for stock alerts, up to 2 texts a day. Msg and data rates may
apply. Reply STOP to cancel, HELP for help.

**Help message (reply to HELP):**
Tidings stock alerts. Up to 2 texts a day. Reply STOP to cancel. Help: <support email>

**Opt-out message (reply to STOP):**
Tidings: You will not get more texts. Reply START to turn them back on.

## H4. App store accounts (Phase 0, approval takes days)

1. **Apple Developer Program**, $99 a year: developer.apple.com/programs/enroll. Enroll as
   an individual with your Apple ID. Apple may ask for ID verification in the Apple
   Developer app. Approval usually takes 1 to 2 days.
2. **Google Play Console**, $25 once: play.google.com/console/signup. Choose a personal
   account. Google verifies your identity, which can take a few days.
   Note: new personal accounts must run a closed test with at least 12 testers who stay
   opted in for 14 days before the app can go to production. Our launch (Phase 9) is a
   closed test anyway, so start recruiting 12 or more testers from the first users early.
3. Say in the build chat when both are approved. Nothing is submitted to either store without
   asking you first.

## H5. Domain and email (start of Phase 4)

Until this is done, every email is only printed in the worker's log. About $12 a year.

1. Buy a domain for sending, for example `tidings-updates.com`, at any registrar
   (Cloudflare, Namecheap or Porkbun all work).
2. In Resend (resend.com), Domains, Add domain. Resend shows 3 or 4 DNS records (SPF, DKIM
   and an MX for bounces). Add each one at the registrar exactly as shown, then press
   Verify in Resend. It can take up to an hour.
3. In Resend, API keys, create a key with "Sending access" for that domain.
4. In Resend, Webhooks, add an endpoint:
   `https://aalsmdqibcaeimsmqjaf.supabase.co/functions/v1/resend-webhook`, with the events
   delivered, opened, clicked, bounced and complained. Copy its signing secret (it starts
   with `whsec_`).
5. Put these in `.env`: `RESEND_API_KEY`, `EMAIL_DOMAIN` (the domain only),
   `RESEND_WEBHOOK_SECRET`, and `UNSUBSCRIBE_SIGNING_SECRET` (any long random text, for
   example from `openssl rand -hex 32`). Then run `make github-secrets`.
6. Say in the build chat that it is done. The next step sets the same two secrets on the Edge Functions,
   deploys them, and turns on live mode for your account only
   (`DELIVERY_MODE=live`, `DELIVERY_ALLOWLIST=<your user id>`).
7. Move to Resend Pro once sends pass 100 a day (the free plan stops there).

