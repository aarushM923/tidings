# Progress

## Done

### Phase 0: scaffold and slow gates (in progress)

- Repo layout from SPEC 6, `CLAUDE.md` with the working rules, `SPEC.md` transcribed from the PDF.
- `.env.example` with every variable name, `.gitignore` covering `.env` and worker data.
- Worker package (`worker/`): Python 3.11 venv, CLI with every scheduled job
  (`python -m tidings <job>`), settings loader, log masking for emails and phones, NYSE
  market clock with daylight saving and holidays. 36 unit tests, ruff and mypy strict clean.
- Expo app (`app/`): SDK 58, Expo Router, strict TypeScript, opens to a blank screen.
  Jest and React Native Testing Library, ESLint, expo-doctor 20/20.
- Supabase CLI (pinned in root `package.json`), local config, starting migration, pgTAP
  smoke test.
- GitHub Actions: `ci.yml` (worker, app, Supabase tests, gitleaks), and `tick`, `daily`,
  `weekly`, `monthly` with schedules commented out.
- Pre-commit secret scan hook in `.githooks/`.
- Checked every external service's current price and terms; differences logged in
  `docs/DECISIONS.md`. No free endpoint has become paid.
- `docs/DATA_LICENSING.md` with the options table and a recommendation (gate H7).
- `docs/GATES.md` with steps for H1 to H4 and the drafted Twilio toll-free verification text.

## Next

1. Owner: gates H1 and H2 (accounts, keys, Docker, SEC contact email).
2. Owner: start H3 (Twilio toll-free verification) and H4 (Apple and Google accounts).
3. Done: pushed to github.com/aarushM923/tidings; CI is green (worker, app, Supabase, secret scan).
4. Run `make dev` and open the app on the owner's phone with Expo Go.
5. Then Phase 1: design system and static screens.

## Open questions

- Phase 0 acceptance needs `make dev` working on the owner's phone (needs Docker and H1)
  and H3 and H4 submitted. Not yet done.
- Supabase's built-in email only reaches project team members, so the Resend domain from
  gate H5 is needed before anyone other than the owner can sign up (see DECISIONS).
- Push notifications cannot be tested in Expo Go; Phase 4 needs an EAS development build.
- Data license (H7): recommended option costs about $250 to $500 a month, well above the
  SPEC 16 running cost. The owner decides before launch.
