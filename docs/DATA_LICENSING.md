# Market data licensing

## Why this matters

Tidings shows stock prices, charts and news headlines to about 500 invited people who are not the account holder. In vendor and exchange terms that is external display (redistribution), even though the app is free and invite-only. Nearly every low-cost data plan is licensed for personal or internal use only, so using one of those plans to feed the app would breach the vendor's terms and could get the API key cut off, with data deletion obligations on top. The owner needs a plan that explicitly allows display to external users, confirmed in writing, before the app opens to invitees.

## What the app displays

- Latest price for each followed US-listed stock or ETF, refreshed every 15 minutes during market hours (15-minute delayed or end-of-day is acceptable, real-time is not needed).
- Previous close and daily change (amount and percent).
- A 1-month and a 1-year line chart of daily closes.
- Company news headlines: headline text, source name and a link out to the publisher. Article text is never stored or shown.
- Aggregate portfolio returns from an internal backtest. The backtest uses a one-time 15-year backfill of daily adjusted prices, which is never displayed as raw prices.
- Facts derived only from SEC EDGAR filings.

## Rules that hold whatever is chosen

- Headlines are shown with the source name and a link to the original article. Article text, summaries and images are never copied, stored or shown.
- Every price carries an "as of" time. Delayed prices carry a delay notice such as "Prices delayed at least 15 minutes", shown prominently on the screen. Both the CTA (NYSE-listed) and UTP (Nasdaq-listed) delayed data policies require a conspicuous delay statement.
- If the chosen vendor requires attribution (for example Tiingo's developer rules require that Tiingo be clearly attributed as the data source), the attribution line appears on every screen that shows its data.
- Data derived only from SEC EDGAR filings needs no license. Keep the EDGAR fair-access rules (declared User-Agent, rate limits).
- Nothing from a personal or internal-use plan is shown to anyone other than the account holder.
- Stored vendor data is deleted if the license ends and the terms require it (Finnhub's terms do).

## Options table

Prices are list prices as shown on the vendor sites on 2026-12-05. "Not confirmed" means I could not find it stated on an official page.

| Provider | Plan | Price/month | Display to others | Delayed/EOD ok | News headlines | Attribution | Notes |
|---|---|---|---|---|---|---|---|
| Tiingo | Base Equities Redistribution (business, display redistribution) | $250 for start-ups, $500 for enterprise. Contact sales to start | Yes, the plan is labelled "Display Redistribution" | Yes. Includes EOD prices, corporate actions, security master and IEX-derived intraday prices | Not in this plan. News display redistribution is a separate plan, "quoted for start-ups and enterprise" (price not published) | Yes. Developer rules say Tiingo must be clearly attributed as the data source | Free, Power ($30) and Commercial ($50) plans are internal use only. 50+ years of adjusted EOD history suits the backtest. Intraday "latest" is IEX-derived, not the consolidated tape. Start-up eligibility and user limits not published |
| Twelve Data | Venture (business) | $149 monthly or $124 billed annually (lowest tier, 610 credits/min). Higher tiers $299 and $499 | Yes, "external display data access", "subject to exchange licensing" | EOD global equities listed. US equities shown as real-time | None listed on the pricing pages | Terms say external display must follow attribution requirements in additional terms. Wording not confirmed | Unclear whether Venture alone covers US stock display or whether the "US Equities, external distribution" add-on (from $2,400/year, about $200/month) is also needed. "Redistribution needs a separate agreement." Individual plans are personal or internal only |
| Massive (formerly Polygon.io) | Stocks Business | $2,499 (billed monthly). Enterprise is custom | Labelled "Business use". External display not stated explicitly on the pricing page, confirm | Business plan prices are Massive's Fair Market Value, with "no exchange fees or approvals". Full Market Delayed add-on $499 | Benzinga news is a business add-on, "contact for pricing". Whether the basic ticker news endpoint may be displayed under business terms is not confirmed | Not confirmed | Individual plans ($0 to $199) are "Individual use only". Start-ups can get 25% or more off the first year (apply by email). Far above budget for this app |
| Finnhub | Enterprise ("Commercial use. Redistribution right.") | Contact sales ("Flexible") | Yes, per the enterprise page | Not stated for enterprise. Coverage "all exchanges" | Company news, 20 years plus real-time updates, listed on the enterprise plan | Terms contain no attribution clause | Free and All-In-One ($3,500/month, billed annually) are "Personal Use". Terms forbid sharing data or derived results without written approval and require deleting data when the subscription ends |
| Financial Modeling Prep | Enterprise with a Data Display and Licensing Agreement | Contact sales | Only with the separate display agreement | Enterprise lists EOD and real-time | Personal plans include news. Enterprise news display not confirmed | Not confirmed | Personal plans (free to $139) are personal licence only. Pricing pages state that displaying or redistributing FMP data requires a specific Data Display and Licensing Agreement |
| Alpaca | Trading API plans (Basic free, Algo Trader Plus $99) do not allow it. Broker API is the platform route | Broker API equities data from included to $2,000 depending on rate limit | Trading API: no. Alpaca support says API data cannot be redistributed. Broker API: built for brokerage apps that show data to their own customers | Broker plans: real-time IEX or 15-minute delayed SIP | Benzinga news via API. Broker API partners may build in-app news widgets | Not confirmed | Broker API appears to require Tidings to be a brokerage partner whose users hold Alpaca accounts, which does not fit this app. Not confirmed with Alpaca |
| Nasdaq Data Link | Commercial licence for a dataset (for example Sharadar Equity Prices or QuoteMedia EOD) | Contact sales. Dataset pricing is shown only after login | Only for "select use-cases" after contacting Nasdaq | EOD datasets | Not offered as a headline feed in the datasets checked | Sharadar attribution "Data from Sharadar" is reported by a reseller, not confirmed with Nasdaq | Not checked in depth because pricing is behind a login. Reseller terms forbid commercial redistribution |
| Intrinio | Startup | $333 for the first 6 months, $666 after 6 months, $999 after 12 months, billed quarterly | Yes, "Commercial Use and Display Rights", business-wide licence | Yes. EOD and 15-minute delayed (Cboe One) | Not in Startup. News (NewsEdge, press releases) is Enterprise only, from $1,250/month | Not stated | "No exchange fees or paperwork" on Startup. Delayed price is Cboe One, not the consolidated SIP. Price triples within a year |
| EODHD | Commercial "Custom" (bespoke) | From $499, request a quote. Internal use plan $499 and Enterprise $2,499 are listed | Internal use plan: no, display outside the company is not permitted. Enterprise: display not stated. Custom: by agreement | Yes, EOD and delayed | News is included in the data set. Display rights for news not confirmed | Not confirmed | Enterprise includes 5 seats and a data services agreement. Confirm in writing which commercial plan covers public display |
| Alpha Vantage | Commercial use via sales | Contact sales. Premium plans ($49.99 to $249.99) are tied to personal use | Only after commercial onboarding | 15-minute delayed and realtime US data are Nasdaq-licensed, commercial use needs onboarding | A news and sentiment endpoint exists. Display rights not confirmed | Not confirmed | Terms grant a personal, non-commercial licence unless agreed otherwise in writing |
| IEX Exchange (direct) | Delayed TOPS | Free for delayed access per the IEX fee schedule (no external distribution fee listed) | Not confirmed; vendor and attribution terms apply | Delayed only | No | IEX runs an attribution process. Wording not confirmed | Single venue only (a small share of US volume), so IEX last price and close are not the consolidated price. Would need its own vendor agreement. Not a full solution |

### Exchange fees for delayed and end-of-day data

- CTA (NYSE, NYSE American, NYSE Arca listed): the delayed data policy says display unit fees do not apply to delayed data services, and subscribers of a delayed service do not need to sign exchange subscriber agreements. The vendor that redistributes must hold the CTA vendor agreement, and every delayed display needs a conspicuous delay statement. The policy document on the CTA site is dated February 2016, so current fees should be confirmed.
- UTP (Nasdaq listed), data policies published October 2026: delayed subscriber usage and end-of-day usage are "not currently fee liable". There is no charge for delayed data on controlled products (display apps where the vendor controls access). An external delayed redistributor fee of $250 per month per firm applies when delayed data is redistributed to external recipients as a feed. Derived data based on multiple securities, such as total portfolio valuations, is not fee liable.
- In practice the data vendor normally holds these exchange agreements and absorbs any fees. Tiingo's redistribution page, Intrinio Startup ("no exchange fees or paperwork") and Massive Business ("no exchange fees or approvals") all point that way. Twelve Data says display is "subject to exchange licensing" and sells exchange add-ons, so ask them directly.

## Options that avoid a license

- Each user brings their own key. Tiingo's developer rules allow software where every end user registers for their own Tiingo account and supplies their own API token. Trade-offs: friction for 500 invitees, per-user rate limits on the free plan (50 requests per hour, 1,000 per day, 500 unique symbols per month), user tokens must be stored securely, and the server-side worker would need to fetch per user instead of once for everyone. Attribution is still required.
- Embed a provider-hosted widget. Charting sites such as TradingView offer embeddable widgets that stream delayed data the widget provider is licensed to show, with the provider's logo and link kept in place. Trade-offs: data never reaches Postgres, so portfolio returns and custom charts cannot use it; styling is limited; branding stays; mobile app and webview use and commercial terms were not confirmed on the widget FAQ.
- Show only end-of-day closes. This removes exchange fees (UTP end-of-day usage is not fee liable, CTA delayed display has no unit fees) but does not remove the vendor licence. It lowers cost, it does not avoid a licence.
- Link out for headlines without storing them. Instead of a news feed, show a "News" button per ticker that opens a public news search or the company's investor relations page. Trade-off: no headlines inside the app. Building headlines from publishers' own RSS feeds is possible, but each feed has its own terms, which I did not check.
- Use SEC EDGAR as the news source. Show recent 8-K filings (form type, filing date, link to sec.gov) instead of press headlines. No licence needed. Trade-off: filings are not news, and many market-moving stories never appear as an 8-K.
- Show SEC-derived facts only. Shares outstanding, revenue, earnings and similar XBRL facts need no licence. Trade-off: no prices, no charts, so it does not meet the core use case.
- The internal backtest. A one-time backfill used only internally fits an internal-use plan (for example Tiingo Commercial at $50/month for one month), and UTP treats multi-security derived values such as portfolio valuations as not fee liable. The vendor's own terms on derived data still apply, so include this in the written confirmation.

## Recommendation

Primary: Tiingo Base Equities Redistribution at the start-up rate of $250 per month. It is the lowest published price found for a plan explicitly labelled for display redistribution, it covers EOD prices, previous close, daily change and both charts, and the same vendor provides adjusted history back decades for the backtest. The intraday latest price is IEX-derived, which is acceptable because real-time consolidated data is not required. Headlines need Tiingo's separately quoted news redistribution plan; ask for a bundled quote. If the news quote is too high, use the SEC 8-K approach or a link-out news button until it can be afforded. Expected cost: $250 per month plus the news quote (unknown), so budget $250 to $500 per month until Tiingo quotes.

Fallback: Twelve Data Venture at $149 per month ($124 per month billed annually), self-serve with a published price and "external display data access". Twelve Data has no news feed, so headlines would come from SEC 8-K filings or a link-out button. Expected cost: $149 per month, or about $349 per month if Twelve Data confirms the US Equities external distribution add-on (from $2,400 per year) is also required for US stock display.

Intrinio Startup ($333 rising to $999 per month) is a reasonable third choice if both of the above decline, but the price escalation makes it poor value for a free app. Massive, Finnhub, FMP, EODHD, Nasdaq Data Link and Alpha Vantage either cost far more or have no published display price.

## Decision for the owner (gate H7)

- [ ] Choose the primary vendor and the fallback, and the monthly budget ceiling, including news.
- [ ] Decide who holds the licence (the owner as an individual or a company). Several vendors quote business plans only to businesses.
- [ ] Get written confirmation from the vendor that the plan covers display of 15-minute delayed and EOD US stock and ETF prices to about 500 invited non-paying external users in a mobile app, with any user or seat cap stated.
- [ ] Confirm that Tidings qualifies for the start-up rate (Tiingo) or which add-ons are needed (Twelve Data US equities external distribution).
- [ ] Confirm whether news headlines (headline, source name, link) may be displayed, and the price for that right.
- [ ] Confirm the exact attribution wording and where it must appear.
- [ ] Confirm the vendor holds the CTA and UTP agreements and that Tidings owes no exchange fees, reports or subscriber agreements, and the exact delay notice to display.
- [ ] Confirm that storing the data in Postgres is allowed and what must be deleted if the licence ends.
- [ ] Confirm that the one-time 15-year adjusted backfill for the internal backtest, and display of aggregate portfolio returns derived from it, are covered.
- [ ] Confirm contract length, notice period and any price increases.
- [ ] Keep the vendor's written confirmation in docs/legal before the app is opened to invitees.

## Sources

All checked on 2026-12-05.

- https://www.tiingo.com/about/pricing
- https://www.tiingo.com/products/end-of-day-stock-price-data
- https://www.tiingo.com/products/news-api
- https://www.tiingo.com/documentation/appendix/developers
- https://twelvedata.com/pricing
- https://twelvedata.com/pricing-business.md
- https://twelvedata.com/terms
- https://massive.com/pricing
- https://massive.com/business
- https://massive.com/terms
- https://massive.com/docs/rest/stocks/news
- https://finnhub.io/pricing
- https://finnhub.io/pricing-startups-and-enterprise
- https://finnhub.io/terms-of-service
- https://site.financialmodelingprep.com/api/pricing-md
- https://site.financialmodelingprep.com/pricing-plans?planType=commercial
- https://alpaca.markets/data
- https://docs.alpaca.markets/docs/about-market-data-api
- https://alpaca.markets/support/redistribute-alpaca-api
- https://alpaca.markets/blog/alpaca-partners-with-benzinga-to-deliver-real-time-embedded-financial-news
- https://data.nasdaq.com/databases/SEP
- https://www.quantrocket.com/pricing/data/sharadar
- https://intrinio.com/pricing
- https://eodhd.com/commercial-pricing
- https://eodhd.com/financial-apis/commercial-vs-personal-license-use
- https://www.alphavantage.co/premium/
- https://www.alphavantage.co/realtime_data_policy/
- https://alphavantage.co/terms_of_service
- https://ctaplan.com/publicdocs/ctaplan/Policy_Delayed_Market_Data.pdf
- https://www.utpplan.com/DOC/Datapolicies.pdf
- https://datashop.cboe.com/sip-fees
- https://www.iex.io/resources/trading/fee-schedule
- https://www.tradingview.com/widget-docs/faq/general/
- https://www.tradingview.com/widget-docs/faq/data/

Checked on 2026-12-05. Prices and terms change; confirm with the vendor before paying.
