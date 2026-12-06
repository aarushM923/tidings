"""Command line entry point for the worker.

Run a job with:  python -m tidings <job>
For example:     python -m tidings tick

Each job is idempotent: running it twice creates no duplicate events or sends. Jobs that are
not built yet say which phase builds them and exit successfully, so scheduled workflows stay
green while the project is under construction.
"""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Callable, Sequence

from tidings.config import APP_NAME
from tidings.privacy import setup_logging

log = logging.getLogger("tidings")

# Job name -> (what it does, the phase that builds it). Mirrors the schedule in SPEC 9.5.
JOBS: dict[str, tuple[str, int]] = {
    "tick": ("prices, news, filings and Form 4s, then tier 1 dispatch", 3),
    "earnings": ("earnings calendar: upcoming and results", 3),
    "digest": ("daily digest emails", 4),
    "weekly": ("weekly summary emails and push", 4),
    "sync": ("refresh securities, S&P 500 list and analyst trends", 2),
    "ideas": ("score and publish the monthly ideas", 8),
    "scoreboard": ("update pick returns", 8),
    "backtest": ("run the Ideas backtest and write reports/backtest.md", 7),
    "metrics": ("write reports/metrics.md", 6),
}


def _not_built(job: str) -> Callable[[argparse.Namespace], int]:
    def run(_args: argparse.Namespace) -> int:
        what, phase = JOBS[job]
        log.info("%s %s: %s. Not built yet (Phase %d).", APP_NAME, job, what, phase)
        return 0

    return run


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tidings", description=f"{APP_NAME} worker")
    sub = parser.add_subparsers(dest="job", required=True, metavar="job")
    for name, (what, _phase) in JOBS.items():
        p = sub.add_parser(name, help=what)
        p.set_defaults(run=_not_built(name))
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    setup_logging()
    args = build_parser().parse_args(argv)
    run: Callable[[argparse.Namespace], int] = args.run
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
