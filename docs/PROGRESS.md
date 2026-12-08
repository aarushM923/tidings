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

1. Done: gates H1 and H2. Every key passes `worker/scripts/check_keys.py`.
2. Done: pushed to github.com/aarushM923/tidings; CI is green (worker, app, Supabase, secret scan).
3. Done: the app opens on the owner's iPhone in Expo Go (`npx expo start --go --tunnel` from `app/`).
4. Owner decided to keep the current Supabase secret key and Anthropic key. Copy the keys
   into GitHub Actions secrets before the scheduled jobs are turned on (Phase 3).
5. H3: toll-free number +1 855 463 4568 bought on 2026-12-08. The verification form still
   needs a website with the privacy policy and a screenshot of the text consent screen;
   both get made, then the owner submits the form. H4 (Apple and Google accounts) is next
   for the owner. Neither blocks Phase 1.
6. Phase 1: design system and static screens with fake data, ending at gate H6.

## Open questions

- Phase 0 acceptance still needs H3 and H4 submitted by the owner.
- Supabase's built-in email only reaches project team members, so the Resend domain from
  gate H5 is needed before anyone other than the owner can sign up (see DECISIONS).
- Push notifications cannot be tested in Expo Go; Phase 4 needs an EAS development build.
- Data license (H7): recommended option costs about $250 to $500 a month, well above the
  SPEC 16 running cost. The owner decides before launch.
