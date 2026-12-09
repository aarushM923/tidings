# Interview notes

Short answers to the questions in SPEC 18.3, in my own words, with where to look in the code.
Each one should take about a minute to say.

## 1. What happens between an 8-K hitting EDGAR and a phone buzzing?

Every 15 minutes on weekdays, GitHub Actions starts the worker's `tick` job. It downloads
each watched company's filing list from SEC (`sec/submissions.py`), with a User-Agent that
has a contact email as SEC requires, and a cache so the same list is not fetched twice. A
filing it has not seen becomes an event. For an 8-K, the item numbers set the tier: a
bankruptcy or a CEO change is tier 1 (`events/tiers.py`). The filing text is split into
numbered paragraphs and the LLM writes a two-sentence summary citing them, which has to pass
the grounding check (question 3). The event is saved with a dedupe key, so a second run
cannot make it twice. Then dispatch finds everyone watching that stock and, for each person,
applies their channels, the daily caps and quiet hours (`delivery/rules.py`), and sends by
Expo push, Resend email or Twilio text. Each send is a row in `deliveries`, and a unique
index stops the same event going twice on one channel. Worst case it is about 15 minutes
plus however late GitHub starts the job.

## 2. How do you decide what deserves a notification? Why tiers, caps and quiet hours?

The product promise is calm: few notifications, each worth opening. A person who gets
spammed turns notifications off or deletes the app, and then even the important alert never
reaches them. So every event gets one of three tiers from fixed rules: tier 1 is something
you would want to know today (a big move, earnings, a CEO leaving, a large insider buy),
tier 2 waits for the 7:00 digest, tier 3 is only in the app and the weekly email. Caps (4
notifications, 4 emails, 2 texts a day) protect against a bad news day, and anything past a
cap goes to the digest instead of being lost. Quiet hours hold notifications and texts
overnight and send one merged message in the morning. Three or more alerts in one run also
become one message. Every rule has a test with hand-picked edge cases, like 20:59 sends and
21:00 holds.

## 3. How do you stop the LLM from making things up? What happens when it fails the check?

The LLM never gets to be the source. It gets numbered sources (headlines or filing
paragraphs) and must return JSON with its text and the ids it used. `llm/grounding.py`
then checks that it cited at least one source, every id exists, every number in its text
appears in a cited source or in the facts I passed in, it is within the word limit, and it
uses no banned words. Rounding counts as making something up: "6%" does not match "6.2%".
If it fails, it gets one retry with the reason. If it fails again, the app shows a template
built only from stored numbers, like "AAPL is down 6.2% today", and the failure is logged.
Every summary stores the model, prompt version, cited ids and a hash of the input, so any
sentence can be traced back. Tests use a fake LLM that returns a missing id, an invented
number and broken JSON to prove each path. It also has a $20 a month spending cap.

## 4. Why row-level security instead of an API server? What would change at 50,000 users?

The app mostly reads its own rows: profile, watchlist, deliveries. With row-level security,
Postgres itself enforces "you can only see rows where user_id is you", so the app can query
Supabase directly with the public anon key and I do not run or secure a server. The few
actions that need a secret (deleting an account, verifying a phone, answering a question
with the LLM) are small Edge Functions. Every user table has a test where user A tries to
read and change user B's rows. At 50,000 users the database model still works, but the
worker would not: it runs on GitHub Actions cron, which can start late and has job time
limits, and dispatch loops over people in one process. I would move the worker to a real
scheduler with a queue, batch the sends (Expo takes 100 messages a request), move to paid
data feeds with real-time prices, and add indexes and read replicas for the hot queries.

## 5. Why is the alert ladder (3%, 6%, 9%) better than one alert per move?

One alert at 3% tells you nothing about a stock that keeps falling to 12%. Alerting on every
check would send a notification every 15 minutes. The ladder sends one alert per threshold
crossed: 3%, then 6%, then 9%, and never twice at the same level, so the number of alerts
grows with how serious the day is. Level = floor(|change| / threshold), and it only sends
when the level is higher than the last one sent that day in that direction. A reversal starts
a new count, because a stock that fell 4% and is now up 3% is a new story. Funds use half the
threshold because they move less. The idea came from Eshita's alert app.

## 6. Explain quality, value and momentum, and why each might predict returns.

- **Quality**: gross profit divided by total assets. Novy-Marx (2013) showed companies that
  make more gross profit per dollar of assets earn higher returns. Gross profit is high in
  the income statement, so accounting choices distort it less than net income.
- **Value**: net income divided by market cap, an earnings yield. Cheap stocks have earned
  more over long periods, either because they carry risk people want paying for, or because
  investors get too pessimistic about them.
- **Momentum**: the return from 12 months ago to 1 month ago. Stocks that went up tend to keep
  going up for a while (Jegadeesh and Titman, 1993), probably because investors react slowly
  to news. The last month is skipped because very short-term returns tend to reverse.

They are combined because they work at different times. Value and momentum in particular are
often negatively correlated, so the average is steadier than either alone.

## 7. What is look-ahead bias, and how does using the `filed` date prevent it?

Look-ahead bias is using information in a backtest before anyone could have had it. A
company's December quarter is reported in February. If the backtest's December portfolio
used it, it would be trading on numbers nobody had yet, and the results would look better
than they could have been. Every SEC fact has a `filed` date. At each month-end the model
only uses facts filed on or before that date, so it sees exactly what an investor could have
seen. There is a test where a fact filed one day after the month-end must not be used.

## 8. What is survivorship bias, and how much could it flatter your backtest?

I use today's S&P 500 list for every year back to 2012. Today's members are the survivors:
companies that went bankrupt, were bought cheaply or dropped out of the index after doing
badly are missing. So the backtest's universe is quietly tilted toward winners. Studies of
this kind of bias usually find it adds somewhere around 1 to 4 percentage points a year to
returns, more for strategies that buy beaten-down or cheap stocks, which value does. I did
not have a free point-in-time membership list. The README, the report and the methodology
screen all say so, and it is one reason the live scoreboard matters more than the backtest.

## 9. What does pre-registration mean, and why does it matter?

Pre-registration means writing down the exact rules and tests before looking at any data,
and not changing them afterwards. I fixed the factors, portfolio rules, sample periods and
statistics on 2026-12-05, before pulling a single price. Without that, it is easy to try many
versions, keep the one that looked best and report it as if it was the only one tried. That
result would be partly luck and would likely not hold up. Pre-registration plus a holdout
period (2020 onward) that nothing was tuned on makes the reported result an honest test. If
I ever have to change a rule, it is logged as a post-registration change and both versions
are reported.

## 10. What is a Newey-West standard error, and why use one for monthly alpha?

Alpha is the average monthly return the portfolio earns beyond what its exposure to the
market explains, from the regression (portfolio - bill) = alpha + beta (market - bill) +
error. To say whether alpha is real I need its standard error. The usual formula assumes the
monthly errors are independent. Portfolio returns are often autocorrelated and their
volatility changes over time, which makes the usual standard error too small and the alpha
look more significant than it is. Newey-West fixes that by adding in the covariances of
errors a few months apart, with weights that shrink linearly with distance so the result
stays positive. I wrote it by hand in numpy with L = floor(4 (n/100)^(2/9)) lags and checked
it against statsmodels in a test.

## 11. Why keep the Ideas tab identical for every user?

Legally, the line between publishing research and giving investment advice is
personalization. The same ideas for every reader, on a fixed schedule, from published rules,
is research. Picking or ordering ideas based on what someone owns or watches starts to look
like a personal recommendation, which needs a license. It also keeps the track record
honest: one public list, one scoreboard, no way to show different people different
winners. So the Ideas code never reads users, watchlists or holdings, and tests check the
source code for it. Ideas are published the first Monday of the month and never triggered by
a user, the copy says "ideas to research" and never "buy", every screen has the disclaimer,
and a securities lawyer reads it before it is switched on.

## 12. What did the usage numbers teach you, and what would you change?

To fill in after launch from `reports/metrics.md`: signups, weekly active users, 4-week
retention and the push and email open rates. What I will look at first:

- Push open rate by event kind. If price moves are opened far more than filings, the tier
  rules for filings may be too loud.
- Whether people who turn on texts or the check-up keep using the app longer.
- The unsubscribe rate after the first weekly email, which shows whether the email is too
  long.
- Email clicks rather than opens, because Apple Mail opens every email on its own.
