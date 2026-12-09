# Methodology

How every number in Tidings is produced, in plain English. Where a number has a test with a
hand-checked value, the test file in `worker/tests/` is named.

## Schedules

All schedules are in New York time. GitHub Actions cron runs in UTC and can start several
minutes late under load; that is accepted for v1. The cron files wake the worker on wide
UTC windows and the worker checks New York time and the NYSE holiday calendar itself, so
daylight saving time and market holidays are handled in code. Every job is idempotent, so
a late or repeated run catches up without duplicates.

| Job | When | What it does |
|---|---|---|
| `tick` | Every 15 minutes, 6:00 to 22:00, weekdays | Prices (market hours), news for movers, new filings, Form 4s, risk factors, then sends tier 1 alerts |
| `earnings` | 7:00, 17:00 and 20:30 on weekdays | Earnings dates and results |
| `digest` | 7:00 on weekdays | Daily digest emails |
| `briefing` | Trading days, 9:00 | Each person's morning briefing and its notification |
| `catchup` | When someone adds a stock nobody watched, and in every tick | A new stock's history, ratings, earnings date, SEC numbers and recent filings |
| `weekly` | Saturday 9:00 | Weekly summary |
| `sync` | Sunday 3:00 | Securities, S&P 500 list, analyst trends, yearly company numbers, fund holdings and fees |
| `ideas` | First Monday of the month, 6:00 | Scores and publishes the month's ideas |
| `scoreboard` | Trading days, 17:30 | Updates pick returns |
| `checkup` | Trading days, 17:30 | Works out each person's check-up |
| `metrics` | Monday 8:00 | Writes `reports/metrics.md` |

GitHub turns off scheduled workflows in a public repo after 60 days with no commits. If
that happens GitHub emails the owner, who re-enables them from the Actions tab.

## Prices

- **Day change** = (latest price - previous close) / previous close, from Finnhub's quote,
  checked every 15 minutes from 9:30 to 16:15 on NYSE trading days. Closes are stored once a
  day after the close and are the prices charts and the check-up use.
- **Thresholds** by the Alert sensitivity setting: Fewer 5% for stocks and 2.5% for funds,
  Normal 3% and 1.5%, More 2% and 1%.
- **The ladder.** Level = the whole number of thresholds the move has crossed:
  floor(|change| / threshold). An alert goes out when the level is at least 1 and higher
  than the last level sent that day in that direction. At Normal: 2.99% sends nothing,
  3.00% sends level 1, 6.10% after level 1 sends level 2, 5.9% after level 1 sends nothing.
  A move that turns from down to up starts a new count. (`test_prices.py`)
- **The likely reason.** Headlines from the last 36 hours that name the company are given to
  the LLM, numbered. It may name the cause in one sentence under 25 words and cite the
  headlines, or say "No clear news explains this move yet."

## News filter

- The short name is the company name without Inc, Corp, Co, Ltd, plc, Holdings, Group,
  Class A or B, ADR and a leading "The".
- A headline is kept only if it contains the short name as whole words, or the ticker as a
  whole word for tickers of 3 or more letters, or `$TICKER` or `(TICKER)` for shorter ones,
  so "IT" or "ON" in a sentence does not match.
- Repeats are dropped: two headlines whose sets of words overlap 80% or more (Jaccard
  similarity: shared words over all words) count once, and the earliest is kept. At most 5
  headlines a stock a day. (`test_news_earnings.py`)

## Earnings

- **Surprise** = (actual EPS - estimate) / |estimate|. Above +1% is "beat", below -1% is
  "missed", in between "matched". Example: $1.52 against $1.41 is a beat by 8%.
  (`test_news_earnings.py`)
- "Earnings in 2 trading days" counts NYSE trading days, so a Monday report is announced on
  the Thursday before.

## SEC filings

- **8-K tiers.** A filing gets the most urgent tier among its items, from the table in SPEC
  9.1: bankruptcy, completed deals, layoffs, delisting and restatements are tier 1; an
  officer change is tier 1 when the text names the CEO, CFO or President, else tier 2.
  Exhibits (item 9.01) are ignored.
- **Insider trades (Form 4).** Only open-market purchases (code P) and sales (code S) count.
  Total = shares times price, added over all rows of the filing. Purchases of $100,000 or
  more are tier 2, and tier 1 at $1,000,000 or more or when the buyer is the CEO or CFO.
  Sales of $1,000,000 or more are tier 3 and say when they were under a 10b5-1 plan.
  (`test_sec.py`, `test_filing_events.py`)
- **Risk factors.** Item 1A of each new 10-K or 10-Q is split into paragraphs (lines under 40
  characters are headings and are skipped). Each paragraph is cut into overlapping 5-word
  pieces. A paragraph is new when less than half of its pieces appear anywhere in the
  earlier filing's Item 1A. A 10-K is compared with the previous 10-K (new and removed
  paragraphs); a 10-Q with the latest earlier 10-K or 10-Q (new only, because many 10-Qs
  list only changed risks). Apple's 2026 10-K against 2025: 24 new, 2 removed.
  (`test_risk_factors.py`)

## Summaries and the grounding check

Every LLM call gets numbered sources and must answer in JSON with the text and the ids of
the sources it used. The answer is used only if:

1. It cites at least one source, and every id exists. (The no-news sentence may cite none.)
2. Every number in it, whether plain, a percent or a dollar amount, appears in a cited
   source or in the facts passed in. "$13 billion" matches "$13,000,000,000", but rounding
   does not: "6%" does not match "6.2%".
3. It is within its word limit and has no banned word, exclamation mark or em dash.

On a failure it is retried once with the reason; on a second failure a template sentence
built only from stored numbers is used. The model, prompt version, cited ids and a hash of
the input are stored with each event. (`test_llm.py`)

**LLM spending cap.** Every call, from the worker or from Ask, records its tokens and cost in
`llm_usage`. Cost = input tokens times the input price plus output tokens times the output
price. Before each call the month's total (New York calendar month) is checked against $20;
past it, the worker uses templates and Ask pauses until the 1st.

## Delivery

- **Caps.** Per person per day: 4 notifications, 4 instant emails, 2 texts. The 5th
  notification is marked capped and goes in the next digest.
- **Quiet hours.** Default 21:00 to 7:00 in the person's time zone. 20:59 sends, 21:00 and
  6:59 are held, 7:00 sends. Held notifications and texts go out as one message when quiet
  hours end. Email is not held.
- **Merging.** Three or more tier 1 alerts for one person in one run become one message:
  "3 updates: AAPL down 6.2%, MSFT 8-K, NVDA earnings beat".
- **No repeats.** The database refuses a second send of the same event on the same channel.
  (`test_delivery_rules.py`, `test_delivery_db.py`)
- **Digest.** Weekdays at 7:00, only when there is at least one tier 1 or 2 item since the
  last one.

## Morning briefing

- Covers from 16:00 on the previous trading day to 9:00 today: on a Monday, from Friday's
  close. Events for your stocks stored in that time are listed, tier 1 first; price moves
  are left out because they are in the closes.
- Day change for each stock = (last close - the close before it) / the close before it,
  listed biggest move first, whichever direction.
- The headline counts the updates and names the stocks reporting earnings today, or, with
  none, the biggest move: "2 updates since the close. Biggest move yesterday: AAPL -6.2%."
  (`test_briefing.py`)

## Ask a question

- Answers use only what is stored for that company: events from the last 90 days (at most
  25), the 3 newest filings with an excerpt, 3 fiscal years of revenue, gross profit, net
  income, assets and liabilities, and a year of closes. The answer must cite them and pass
  the grounding check, in at most 80 words.
- Questions about buying, selling or where a price is going are not sent to the model; they
  get the 5 most recent updates instead.
- 20 questions per person per New York day. The question text is not stored.

## Ideas

Pre-registered on 2026-12-05, before any data was pulled. Not changed since.

- **Universe:** today's S&P 500, without Financials and Real Estate, where gross profit
  means something different.
- **Quality** = trailing 12-month gross profit / total assets (Novy-Marx, 2013). Gross profit
  is the reported figure, or revenue minus cost of revenue.
- **Value** = trailing 12-month net income / market cap. Market cap = close times the latest
  reported shares outstanding.
- **Momentum** = total return from 12 months before the month-end to 1 month before it
  (Jegadeesh and Titman, 1993). The last month is skipped because one-month returns tend
  to reverse.
- **Point in time.** Only SEC facts filed on or before the month-end are used, so the model
  never sees a number before the market did. Trailing 12 months = the last 4 quarters, with
  the fourth quarter worked out as the year minus the first three. A fact more than 15
  months old counts as missing.
- **Scores.** Each factor is clipped at its 1st and 99th percentile across the universe
  (winsorizing, so one extreme company does not set the scale), then turned into a z-score:
  (value - average) / standard deviation. The composite is the average of the three
  z-scores, for stocks with all three.
- **Portfolio.** The 10 highest composites, at most 2 per GICS sector, equal weight, formed
  at the close of the month's last trading day and held one month. Trading cost is 10 basis
  points (0.10%) on each side of every trade, charged on the share of the portfolio that
  changes. (`test_ideas_model.py`)
- **Percentiles on the evidence card.** "More than 84% of companies in the list" is the share
  of stocks in the month's universe with a lower value of that factor.
- **Risks on the card,** by rule: 1-year volatility in the top fifth, price 25% or more below
  its 52-week high, earnings within 14 days, liabilities over 70% of assets.

## Backtest statistics

From January 2012 to the latest month-end. 2012 to 2019 is the design period, 2020 onward
the holdout; nothing was tuned on either. Benchmark SPY total return; risk-free rate the
3-month Treasury bill (FRED DTB3).

- **Annual return** = the monthly returns compounded, raised to the power 12 / months, minus
  1. **Annual volatility** = the standard deviation of monthly returns times the square root
  of 12.
- **Sharpe ratio** = average monthly return above the bill rate, divided by its standard
  deviation, times the square root of 12.
- **Maximum drawdown** = the largest fall from a peak of the growth of $1 to a later low.
- **Months beating SPY** with a binomial test: the chance of beating SPY at least that often
  if each month were a coin flip.
- **Annual turnover** = the average monthly share of the portfolio traded, times 12.
- **Alpha and beta** from the regression (portfolio return - bill) = alpha + beta times
  (SPY return - bill) + error, by ordinary least squares written in numpy.
- **Newey-West standard error for alpha.** Monthly returns are not independent (one month's
  error tells you a little about the next), which makes the usual standard error too small.
  Newey-West adds the products of errors a few months apart, with weights that fall off
  linearly (Bartlett kernel), using L = floor(4 (n/100)^(2/9)) lags. Checked against
  statsmodels in a test. (`test_ideas_model.py`)
- Two robustness checks reported the same way: a top 20, and the top 10 without the sector
  cap.

## Scoreboard

- Entry price = the close on the publication day. A pick's return = price now / entry - 1;
  SPY's return is measured over the same days. Price returns only, no dividends.
- The portfolio index and the SPY index both start at 100 on the first publication day. The
  portfolio holds equal amounts of the month's picks and carries on from where the last
  month ended.
- A pick that drops out keeps its final return, to the close of the next publication day.
  (`test_ideas_publish.py`)

## Check-up

- **Value** of a holding = shares entered times the latest stored close. **Share of your
  money** = its value / the value of everything entered.
- **Looking through funds.** Funds report holdings to the SEC every quarter (Form N-PORT),
  2 to 3 months late; the newest report is used. If a fund is 30% of your money and 10% of
  it is NVIDIA, that is 3% of your money in NVIDIA, added to NVIDIA shares you own. Cash,
  bonds and positions that cannot be matched to a listed company count as Other.
- **Matching a fund's positions to tickers:** CUSIPs matched in earlier filings, then
  OpenFIGI by CUSIP or ISIN, then an exact company-name match ignoring words like Inc.
- **The four checks.** One company at 20% or more (shares you own plus your funds' shares).
  One sector at 40% or more, shown next to that sector's weight in the S&P 500, worked out
  from SPY's holdings. Fund overlap: for two funds, the sum over every company both hold of
  the smaller of its two weights; shown at 50% or more. Fund cost = value times the expense
  ratio from the fund's prospectus; shown at 0.50% a year or more.
- **Order.** Findings are ordered by how far past their line they are,
  (value - line) / line, and at most 5 are shown. Percentages in one sentence are rounded
  so their parts add up to the total (largest remainder: round down, then give the leftover
  points to the largest fractions).
- Worked example in `test_checkup.py`: $10,000 in NVDA, AAPL, QQQ and ARKK gives NVIDIA 27%
  (15% owned, 12% through funds), Information Technology 55% against 33% for the S&P 500,
  and ARKK's 0.75% costing about $23 a year on $3,000.

## Usage metrics

Written to `reports/metrics.md` every Monday; the definitions are also printed in the
report.

- **Active**: opened the app or clicked a link in an email. **Weekly active users**: active
  in the last 7 days.
- **4-week retention by signup week**: of the people who signed up in a week (Monday to
  Sunday), the share active in the 7 days starting 28 days after that Monday.
- **Push open rate**: of notifications sent in the last 28 days, the share opened from the
  notification. A merged message, or one sent to two phones, counts once.
- **Email open and click rates**: of emails sent in the last 28 days, the share opened and
  the share with a link clicked. Apple Mail loads images on its own, which overstates opens,
  so the click rate is the safer number.
- **Unsubscribe rate**: people who used an unsubscribe link in the last 28 days, over the
  people sent at least one email. (`test_metrics.py`)
