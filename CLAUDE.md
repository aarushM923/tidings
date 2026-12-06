# Tidings: rules for working in this repo

Tidings is an iPhone and Android app that tells investors, in plain English, what just
happened to the companies they follow, and publishes monthly research ideas from a
rules-based model with a public track record. The full brief is `SPEC.md` (transcribed
from `Tidings build specification.pdf`; the PDF wins if they differ).

Status, next steps and open questions: `docs/PROGRESS.md`. Every decision and its
reason: `docs/DECISIONS.md`. Read both before starting work.

## How to work

- Work through the phases in SPEC.md section 13 in order. Do not start a phase until the
  previous phase's acceptance checks pass.
- Stop at the human gates (SPEC.md section 2) and tell the owner exactly what to do.
  Otherwise keep going. When something is ambiguous, pick the option that keeps the
  acceptance targets (section 3) true and the Ideas rules (11.6) intact, log it in
  `docs/DECISIONS.md`, and continue.
- If a step fails three times in a row, stop, write what was tried in `docs/PROGRESS.md`,
  and ask.
- End of every phase: run the full test suite, lint and type checks, update
  `docs/PROGRESS.md`, commit, push, and write the owner a short summary of what was built
  and how to see it on his phone.
- Extra ideas go in `docs/IDEAS.md`, not into code.

## Stack

- Mobile app (`app/`): TypeScript in strict mode, Expo (current SDK), Expo Router.
- Worker (`worker/`): Python 3.11 with type hints everywhere. httpx, pydantic v2,
  psycopg 3 with plain SQL, pandas, numpy, scipy. ruff and mypy (strict).
- Edge functions (`supabase/functions/`): TypeScript on Supabase.
- Schema changes only through files in `supabase/migrations/`.
- `APP_NAME` lives in one constant in the app (`app/src/config.ts`) and one in the worker
  (`worker/tidings/config.py`).

## Testing

- Every calculation (percent moves, thresholds, caps, factor math, backtest statistics,
  scoreboard returns, metrics) has a unit test with a hand-checked expected value.
- Tests never call a real outside service: Finnhub, SEC, Tiingo, FRED, the LLM, Resend,
  Twilio or Expo push. Use saved fixtures and fakes. Live calls happen only in scripts the
  owner runs on purpose.
- CI has no network access to outside services and must finish in under 10 minutes.

## Secrets and privacy

- Secrets live only in `.env` files (gitignored) and in GitHub Actions secrets. Commit
  `.env.example` with every variable name and no values.
- The Supabase service-role key never goes in the mobile app. The app holds only the
  anon key.
- Logs never print a user's name, email or phone. Mask them (`aa***@gmail.com`). The repo
  is public.
- gitleaks runs locally and in CI.

## Commits

- Small commits with plain English messages, for example "Add Form 4 parser with fixture
  tests". No emoji.
- Never add Co-Authored-By lines, "Generated with ..." lines, or any mention of Claude in
  commits, pull requests, code comments or the README.

## Ask before

- Spending money beyond SPEC.md section 16.
- Deleting files.
- Sending any email, text or push to anyone other than the owner.
- Submitting anything to Apple, Google, Twilio or a carrier.

## The owner

The owner is new to Python and the terminal. Before running a command, say in one line
what it does. Comment any code that is not obvious. He must be able to explain every part
of this project in an interview.

## Copy and design

- All text a user sees follows SPEC.md 12.4: sentence case, plain words, numbers with
  units and signs. Never: AI, smart, insights, unlock, supercharge, seamless,
  game-changer, crucial, delve, enhance, foster, leverage, empower, vibrant, robust,
  exclamation marks, em dashes. No emoji anywhere in the app, emails or texts.
- Design system is SPEC.md 12.3. The banned looks are in 12.5.

## Ideas rules (hard constraints, SPEC.md 11.6)

- Never pick, rank, filter or reorder ideas using a user's watchlist, activity or any
  other personal data. Ideas are identical for every reader.
- Published on a fixed schedule (first Monday of the month), never triggered by a user.
- Copy says "ideas to research". Never "buy", "sell", "you should", "guaranteed" or a
  price target.
- Every Ideas screen and the Ideas part of the weekly email shows the disclaimer.
- `IDEAS_ENABLED` stays false until gate H10.
- Factors and portfolio rules (11.3, 11.4) were pre-registered on 2026-12-05. Do not
  change them after seeing results. An unavoidable change is logged in
  `docs/DECISIONS.md` as a post-registration change and both versions are reported.

## Common commands

```
make dev        # start local Supabase and the Expo dev server
make test       # worker tests, app tests, Supabase tests
make lint       # ruff, mypy, TypeScript type check
make tick       # run one worker tick locally (uses fakes unless .env has keys)
make backtest   # run the Ideas backtest
```
