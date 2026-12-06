# Methodology

How every number in Tidings is produced, in plain English. Filled in as each part is built.

## Schedules

All schedules are in New York time. GitHub Actions cron runs in UTC and can start several
minutes late under load; that is accepted for v1. The cron files wake the worker on wide
UTC windows and the worker checks New York time and the NYSE holiday calendar itself, so
daylight saving time and market holidays are handled in code. Every job is idempotent, so
a late or repeated run catches up without duplicates.

GitHub turns off scheduled workflows in a public repo after 60 days with no commits. If
that happens GitHub emails the owner, who re-enables them from the Actions tab.
