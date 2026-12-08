# Design review (gate H6)

Every screen from SPEC 12, built with sample data, in light and dark mode. The pictures
are in `docs/img/` and are regenerated with `make web` and then `make screenshots`.

They are taken from the web build of the same React Native code at iPhone size (390 by
844 points). Fonts, colors, spacing and copy are the same as on the phone. The system
switch, status bar and back arrow look slightly different on a real iPhone or Android
phone. To see the real thing, open the app in Expo Go (`make dev`, then scan the code).

No iPhone simulator or Android emulator is installed on this Mac. Xcode needs a macOS
update and about 10 GB, and Android Studio is a similar download. SPEC 13 asks for
simulator screenshots, so this is logged in `docs/DECISIONS.md` as a difference. The
owner's own phone covers one real device.

## Screens

| # | Screen | SPEC | Light | Dark |
|---|---|---|---|---|
| 1 | Welcome | 12.1 step 1 | [light](img/01-welcome-light.png) | [dark](img/01-welcome-dark.png) |
| 2 | Name and email | 12.1 step 2 | [light](img/02-name-email-light.png) | [dark](img/02-name-email-dark.png) |
| 3 | Code | 12.1 step 3 | [light](img/03-code-light.png) | [dark](img/03-code-dark.png) |
| 4 | Add stocks | 12.1 step 4 | [light](img/04-add-stocks-light.png) | [dark](img/04-add-stocks-dark.png) |
| 5 | How should we reach you | 12.1 step 5 | [light](img/05-reach-light.png) | [dark](img/05-reach-dark.png) |
| 6 | Reach, with phone and text consent | 10.4 | [light](img/06-reach-text-consent-light.png) | [dark](img/06-reach-text-consent-dark.png) |
| 7 | Notifications | 12.1 step 6 | [light](img/07-notifications-light.png) | [dark](img/07-notifications-dark.png) |
| 8 | Watchlist | 12.2 | [light](img/08-watchlist-light.png) | [dark](img/08-watchlist-dark.png) |
| 9 | Updates | 12.2 | [light](img/09-updates-light.png) | [dark](img/09-updates-dark.png) |
| 10 | Company | 12.2 | [light](img/10-company-light.png) | [dark](img/10-company-dark.png) |
| 11 | Event | 12.2 | [light](img/11-event-light.png) | [dark](img/11-event-dark.png) |
| 12 | Ideas, before legal review | 11.6 | [light](img/12-ideas-locked-light.png) | [dark](img/12-ideas-locked-dark.png) |
| 13 | Ideas list (sample, development only) | 12.2 | [light](img/13-ideas-preview-light.png) | [dark](img/13-ideas-preview-dark.png) |
| 14 | Idea detail | 11.5 | [light](img/14-idea-detail-light.png) | [dark](img/14-idea-detail-dark.png) |
| 15 | Scoreboard | 11.5 | [light](img/15-scoreboard-light.png) | [dark](img/15-scoreboard-dark.png) |
| 16 | How these are picked | 11.1 | [light](img/16-methodology-light.png) | [dark](img/16-methodology-dark.png) |
| 17 | Settings | 12.2 | [light](img/17-settings-light.png) | [dark](img/17-settings-dark.png) |
| 18 | Add stocks (from Watchlist) | 12.2 | [light](img/18-add-light.png) | [dark](img/18-add-dark.png) |

Step 7 of onboarding ("Done") lands on the Watchlist, so it has no screen of its own.

## SPEC 12.5 checklist (things that make an app look generated)

- [x] No purple, blue or rainbow gradients, and no glass blur. There are no gradients at all.
- [x] No sparkle, robot or brain icons, and no emoji. Icons appear only in the tab bar
      (Phosphor, regular weight). A test scans every source file for emoji.
- [x] No rounded cards with drop shadows. Rows are full width with 1-point rules. Corner
      radius 6 is used only on buttons, inputs and the checkbox.
- [x] No centered hero headline over a gradient blob. The welcome screen is left-aligned
      and shows three sample updates instead of a picture.
- [x] No pill-shaped badges. Filters and sort use text with an underline; "Important"
      is plain muted text in the time line.
- [x] No "Welcome back" or greeting that is not information.

## SPEC 12.3 checks

- [x] Source Serif 4 for titles, section headings and company names; IBM Plex Sans for
      everything else. Both are bundled with the app.
- [x] Tabular figures on every price, percent and count.
- [x] Sizes: body 17, secondary 15, smallest 13, headings 20 serif, titles 28 serif.
- [x] Every text and background pair passes WCAG AA, 4.5 to 1 (`__tests__/design.test.ts`).
- [x] Green and red only on price changes, always next to a + or minus sign.
- [x] The accent color only on links and the one primary button per screen.
- [x] Charts: one 1.5-point ink line, no fill, three faint rules with muted labels, the
      latest value labeled at the end. The small one-month lines on Watchlist rows are ink
      only, with no labels (logged in DECISIONS).
- [x] Newspaper structure: each tab has a masthead (date, serif title, heavy rule), sections
      open with a short heavy rule, and Updates leads with the day's top story.
- [x] 44-point minimum touch targets; 16-point side margins.
- [x] No text has a fixed height, so layouts grow at 130% system text size. To be checked
      on the owner's phone (Settings, Accessibility, Larger Text).

## SPEC 12.4 copy checks

- [x] Sentence case, plain words, numbers with units and signs.
- [x] A test scans every visible string for the banned words, em dashes and exclamation
      marks.
- [x] Ideas screens never say buy, sell, "you should", guaranteed or a price target
      (tested). Analyst counts on Ideas screens read "positive, neutral, negative".
- [x] The disclaimer is on every Ideas screen, word for word (tested).
