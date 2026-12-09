# Store listing (Phase 9, SPEC 17)

Text to paste into App Store Connect and Google Play Console. Category Finance. No claims
about returns. The copy follows SPEC 12.4.

## Both stores

**App name:** Tidings

**Subtitle (Apple, 30 characters max):** What happened to your stocks

**Short description (Google, 80 characters max):**
Plain-English updates when something important happens to the stocks you follow.

**Category:** Finance

**Description:**

Tidings tells you, in plain English, what just happened to the companies you follow.

Add the stocks and funds you own or watch. When something important happens, Tidings tells
you once, briefly, with a link to the source:

- Large price moves, with the news that likely caused them
- Earnings results against what analysts expected, and the next earnings date
- SEC filings that matter: executive changes, deals, restated results, insider purchases
- Changes to a company's risk factors in its annual and quarterly reports

You choose how you hear about it: notifications, email, texts, or a mix. Only the most
important updates go out right away. Everything else waits for one daily digest. Quiet hours
hold notifications and texts until the morning, and you choose how big a price move has to
be before you are told.

Every summary is checked against its source filing or article before it is sent, and links
to it.

Ideas to research: each month, Tidings publishes 10 stocks picked by a published,
rules-based model that looks at quality, value and momentum. The ideas are the same for
every reader, and a public scoreboard tracks how they did against the S&P 500. They are not
personalized advice or a recommendation to buy or sell. Past results, including backtests,
do not predict future returns.

Tidings is free and has no ads. It does not ask for brokerage logins, account balances or
what you paid.

**Keywords (Apple, 100 characters max):**
stocks,watchlist,SEC filings,earnings,8-K,stock alerts,investing,market news,portfolio

**Support URL:** https://github.com/aarushM923/tidings
**Privacy policy URL:** https://github.com/aarushM923/tidings/blob/main/docs/legal/privacy.md

## Review notes (Apple "App Review Information", Google "App access")

Sign-in uses a one-time code sent by email. For review, please use this demo account, which
signs in without an email:

- Email: app-review@example.com
- Code: [the 6 digits chosen with worker/scripts/create_review_account.py]

Enter the email on "I already have an account", then the 6 digits on the code screen. The
account has five stocks on its watchlist. Delete account is in Settings and removes the
account and all of its data at once.

The Ideas tab shows "Ideas start after review" until a securities lawyer has read it. Texts
are marked "coming soon" until the toll-free number is approved.

## Privacy answers

Apple "App Privacy" (data linked to the user, not used for tracking):

| Data | Used for |
|---|---|
| Name | App functionality |
| Email address | App functionality (sign-in, emails the user chose) |
| Phone number | App functionality (texts the user chose), optional |
| Other financial info: share counts | App functionality (check-up), optional |
| Product interaction | Analytics (weekly active users, open rates) |
| Device ID: push token | App functionality (notifications), optional |

Tracking: no. Third-party advertising: no. Data sold: no.

Google "Data safety": the same list. Data is encrypted in transit. Users can delete their
account and data in the app (Settings, Delete account).

## Screenshots

Store sizes: iPhone 6.9 inch (1320 x 2868) and Android phone. Take them from a production
build signed in to the review account: Watchlist, Updates, Company, an update with its
source, Settings. The design review screenshots in `docs/img/` show the screens but are not
store sized.

## Build and submit (owner, gate H4 and H11)

From `app/`:

1. `npx eas-cli build --platform all --profile production` builds both apps on Expo's
   servers (free plan; a build can wait in a queue).
2. `npx eas-cli submit --platform ios --latest` uploads the iPhone build to TestFlight.
3. `npx eas-cli submit --platform android --latest` uploads the Android build to the Play
   internal testing track. Google requires the first Android upload to be done by hand in
   Play Console.
4. In TestFlight, add external testers; Apple reviews the first external build. In Play
   Console, move the build to closed testing and add testers.

Submitting to Apple or Google is the owner's step.
