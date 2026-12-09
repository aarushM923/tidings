"""Command line entry point for the worker.

Run a job with:  python -m tidings <job>
For example:     python -m tidings tick

Each job is idempotent: running it twice creates no duplicate events or sends.
"""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Callable, Sequence
from datetime import datetime, time
from typing import TYPE_CHECKING, Any

from tidings.config import APP_NAME, get_settings
from tidings.privacy import setup_logging

if TYPE_CHECKING:
    import psycopg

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
    "checkup": ("work out each user's portfolio check-up after the close", 10),
    "briefing": ("write each user's morning briefing and send the 9:00 notification", 10),
    "backtest": ("run the Ideas backtest and write reports/backtest.md", 7),
    "metrics": ("write reports/metrics.md", 6),
    "backfill": ("fill a year of daily closes for watched stocks (needs TIINGO_API_KEY)", 3),
    "catchup": ("fill history, ratings, earnings and filings for newly watched stocks", 10),
}


def _not_built(job: str) -> Callable[[argparse.Namespace], int]:
    def run(_args: argparse.Namespace) -> int:
        what, phase = JOBS[job]
        log.info("%s %s: %s. Not built yet (Phase %d).", APP_NAME, job, what, phase)
        return 0

    return run


def _run_sync(args: argparse.Namespace) -> int:
    """Download the SEC and S&P 500 lists and refresh the securities table."""
    # Imported here so jobs that do not need the database start without loading psycopg.
    import httpx

    from tidings import db
    from tidings.clock import SUNDAY, SYNC_SLOTS, utc_now
    from tidings.funds.figi import OpenFigi
    from tidings.funds.figi import make_client as make_figi_client
    from tidings.sec.edgar import Edgar, make_client
    from tidings.sync import WIKI_USER_AGENT, LiveSources, run_sync

    settings = get_settings()
    database_url = settings.require("database_url")
    contact = settings.require("sec_contact_email")
    now = utc_now()
    with (
        make_client(contact) as sec_http,
        httpx.Client(headers={"User-Agent": WIKI_USER_AGENT}, timeout=30.0) as wiki_http,
        make_figi_client() as figi_http,
        db.connect(database_url) as conn,
    ):
        if not _due(conn, "sync", SYNC_SLOTS, SUNDAY, now, args.force):
            return 0
        # Analyst trends need Finnhub; without a key the securities refresh still runs.
        market = _market() if settings.finnhub_api_key else None
        edgar = Edgar(sec_http)
        # The check-up's fund data: SEC filings, and OpenFIGI to turn CUSIPs into tickers.
        run_sync(
            conn,
            LiveSources(edgar, wiki_http),
            now,
            market,
            facts=edgar,
            funds=edgar,
            figi=OpenFigi(figi_http),
        )
    return 0


def _due(
    conn: psycopg.Connection[Any],
    job: str,
    slots: tuple[time, ...],
    days: frozenset[int],
    now: datetime,
    force: bool,
) -> bool:
    """Whether a job with set New York times should run now (SPEC 9.5).

    The cron files wake the worker several times around each slot. The job runs at the first
    wake-up inside the slot's window and skips the rest. --force (used by manual runs from
    the Actions tab and by make) runs it anyway.
    """
    from tidings import db
    from tidings.clock import due_slot

    if force:
        return True
    slot = due_slot(now, slots, days)
    if slot is None:
        log.info("%s: not due at this time", job)
        return False
    if db.ran_ok_since(conn, job, slot):
        log.info("%s: already done for this slot", job)
        return False
    return True


def _market() -> Any:
    """The live Finnhub client. Imported here so jobs that do not need it load faster."""
    from tidings.market.finnhub import Finnhub, make_client

    return Finnhub(make_client(get_settings().require("finnhub_api_key")))


def _history() -> Any:
    """Tiingo for past daily closes, or None when there is no key (charts then grow a
    day at a time)."""
    from tidings.market.tiingo import Tiingo, make_client

    key = get_settings().tiingo_api_key
    return Tiingo(make_client(key)) if key else None


def _llm() -> Any:
    """The LLM, or None when there is no key (the template fallbacks are used then)."""
    from tidings.llm.client import AnthropicLLM

    settings = get_settings()
    if not settings.anthropic_api_key:
        log.warning("No ANTHROPIC_API_KEY: summaries use the plain templates")
        return None
    return AnthropicLLM(settings.anthropic_api_key, settings.llm_model)


def _llm_within_budget(conn: psycopg.Connection[Any], now: datetime) -> Any:
    """The LLM, or None when there is no key or this month's spending reached the $20 cap
    (SPEC 16). With None every summary uses its plain template."""
    from tidings.llm import budget

    llm = _llm()
    if llm is None:
        return None
    spent = budget.spent_this_month(conn, now)
    if spent >= budget.MONTHLY_CAP_USD:
        log.warning("LLM spending this month is $%.2f, at the cap: templates only", spent)
        return None
    return llm


def _tokens(llm: Any) -> dict[str, int]:
    """The job's tokens so far, for job_runs.stats."""
    if llm is None:
        return {}
    return {"llm_input_tokens": llm.input_tokens, "llm_output_tokens": llm.output_tokens}


def _record_llm(conn: psycopg.Connection[Any], llm: Any) -> None:
    """Writes the job's tokens and cost to llm_usage. Called after the job's own transaction,
    even when it failed, so the spending count never misses a call."""
    from tidings.llm import budget

    if llm is not None:
        budget.record(conn, llm.model, llm.input_tokens, llm.output_tokens)


def _run_tick(_args: argparse.Namespace) -> int:
    """Prices, news and filings for watched companies, then tier 1 dispatch."""
    from tidings import db
    from tidings.catchup import run_catchup
    from tidings.clock import in_tick_window, utc_now
    from tidings.sec.edgar import Edgar, make_client
    from tidings.store import PgStore
    from tidings.tick import run_tick

    now = utc_now()
    if not in_tick_window(now):
        # The cron wakes the worker in a wide window; most wake-ups outside 6:00 to 22:00
        # New York time end here without touching the database.
        log.info("tick: outside 6:00 to 22:00 New York time on a weekday, nothing to do")
        return 0
    settings = get_settings()
    market, history = _market(), _history()
    with (
        make_client(settings.require("sec_contact_email")) as sec_http,
        db.connect(settings.require("database_url")) as conn,
    ):
        llm = _llm_within_budget(conn, now)

        def work() -> dict[str, Any]:
            store, edgar = PgStore(conn), Edgar(sec_http)
            result = run_tick(store, market, edgar, llm, now, history)
            # Stocks watched for the first time get their ratings, earnings date and yearly
            # numbers now instead of on Sunday (tidings/catchup.py).
            # A savepoint: if the catch-up fails, only its changes are undone, never the tick's.
            try:
                with conn.transaction():
                    caught = run_catchup(
                        store, market, edgar, now, history=history, llm=llm, facts=edgar,
                        conn=conn,
                    )  # fmt: skip
            except Exception as exc:
                log.exception("tick: the catch-up failed")
                caught = {"error": str(exc)[:200]}
            return {**result, "catchup": caught, **_tokens(llm)}

        try:
            stats = db.run_job(conn, "tick", now, work)
        finally:
            _record_llm(conn, llm)
        log.info("tick finished: %s", stats)
        # Tier 1 dispatch runs after the tick's events are saved, as its own job, so a
        # problem sending never undoes the events (SPEC 9.5).
        _dispatch(conn, now)
    return 0


def _run_catchup(args: argparse.Namespace) -> int:
    """Catch up newly watched stocks now (tidings/catchup.py). Started by the `catchup`
    workflow, which the stock-added Edge Function starts right after someone adds a stock.
    Runs at any hour: it only fetches data and sends nothing."""
    from tidings import db
    from tidings.catchup import run_catchup
    from tidings.clock import utc_now
    from tidings.sec.edgar import Edgar, make_client
    from tidings.store import PgStore

    symbols = [s for s in (args.symbols or "").replace(" ", "").split(",") if s] or None
    now = utc_now()
    settings = get_settings()
    market, history = _market(), _history()
    with (
        make_client(settings.require("sec_contact_email")) as sec_http,
        db.connect(settings.require("database_url")) as conn,
    ):
        llm = _llm_within_budget(conn, now)
        edgar = Edgar(sec_http)

        def work() -> dict[str, Any]:
            result = run_catchup(
                PgStore(conn), market, edgar, now, symbols,
                history=history, llm=llm, facts=edgar, conn=conn,
            )  # fmt: skip
            return {**result, **_tokens(llm)}

        try:
            stats = db.run_job(conn, "catchup", now, work)
        finally:
            _record_llm(conn, llm)
        log.info("catchup finished: %s", stats)
    return 0


def _links() -> Any:
    from tidings.delivery.messages import Links

    settings = get_settings()
    return Links(settings.supabase_url, settings.unsubscribe_signing_secret)


def _dispatch(conn: psycopg.Connection[Any], now: datetime) -> None:
    """Send, hold or cap tier 1 alerts, then check earlier push receipts."""
    import httpx

    from tidings import db
    from tidings.delivery.dispatch import check_receipts, run_dispatch
    from tidings.delivery.senders import make_senders
    from tidings.delivery.store import PgDeliveryStore

    with httpx.Client(timeout=30.0) as http:
        senders = make_senders(get_settings(), http)
        store = PgDeliveryStore(conn)

        def work() -> dict[str, Any]:
            sent = run_dispatch(store, senders, _links(), now, commit=conn.commit)
            return {**sent, **check_receipts(store, senders.push, now)}

        stats = db.run_job(conn, "dispatch", now, work)
    log.info("dispatch finished: %s", stats)


def _run_earnings(args: argparse.Namespace) -> int:
    """Earnings calendar: upcoming reports and results for watched companies."""
    from tidings import db
    from tidings.clock import EARNINGS_SLOTS, WEEKDAYS, utc_now
    from tidings.earnings_job import run_earnings
    from tidings.store import PgStore

    now = utc_now()
    settings = get_settings()
    with db.connect(settings.require("database_url")) as conn:
        if not _due(conn, "earnings", EARNINGS_SLOTS, WEEKDAYS, now, args.force):
            return 0
        market = _market()
        stats = db.run_job(conn, "earnings", now, lambda: run_earnings(PgStore(conn), market, now))
    log.info("earnings finished: %s", stats)
    return 0


def _run_backfill(_args: argparse.Namespace) -> int:
    """A year of daily closes for every watched stock without one, all at once. The tick
    does the same a few stocks at a time; this is for right after adding the key."""
    from tidings import db
    from tidings.backfill import backfill_closes
    from tidings.clock import to_ny, utc_now
    from tidings.store import PgStore

    history = _history()
    if history is None:
        log.error("backfill: fill in TIINGO_API_KEY in .env first (free at tiingo.com)")
        return 1
    with db.connect(get_settings().require("database_url")) as conn:
        store = PgStore(conn)
        symbols = [w.symbol for w in store.watched()]
        saved = backfill_closes(store, history, symbols, to_ny(utc_now()).date(), len(symbols))
        conn.commit()
    log.info("backfill finished: %s", saved)
    return 0


def _run_bundle(job: str, args: argparse.Namespace) -> int:
    """The daily digest (weekdays 7:00) or the weekly summary (Saturday 9:00)."""
    import httpx

    from tidings import db
    from tidings.clock import DIGEST_SLOTS, SATURDAY, WEEKDAYS, WEEKLY_SLOTS, utc_now
    from tidings.delivery.bundles import run_digest, run_weekly
    from tidings.delivery.senders import make_senders
    from tidings.delivery.store import PgDeliveryStore

    now = utc_now()
    slots, days = (DIGEST_SLOTS, WEEKDAYS) if job == "digest" else (WEEKLY_SLOTS, SATURDAY)
    run = run_digest if job == "digest" else run_weekly
    with db.connect(get_settings().require("database_url")) as conn:
        if not _due(conn, job, slots, days, now, args.force):
            return 0
        with httpx.Client(timeout=30.0) as http:
            senders = make_senders(get_settings(), http)
            store = PgDeliveryStore(conn)
            stats = db.run_job(
                conn, job, now, lambda: run(store, senders, _links(), now, commit=conn.commit)
            )
    log.info("%s finished: %s", job, stats)
    return 0


def _run_digest(args: argparse.Namespace) -> int:
    return _run_bundle("digest", args)


def _run_weekly(args: argparse.Namespace) -> int:
    return _run_bundle("weekly", args)


def _run_metrics(args: argparse.Namespace) -> int:
    """Monday 8:00: write reports/metrics.md (SPEC 9.5). In GitHub Actions the report also
    goes on the run's summary page, since the runner's copy of the repo is thrown away."""
    import os
    from pathlib import Path

    from tidings import db, metrics
    from tidings.clock import METRICS_SLOTS, MONDAY, utc_now

    now = utc_now()
    with db.connect(get_settings().require("database_url")) as conn:
        if not _due(conn, "metrics", METRICS_SLOTS, MONDAY, now, args.force):
            return 0
        report: list[str] = []

        def work() -> dict[str, Any]:
            m = metrics.compute(metrics.load(conn), now)
            report.append(metrics.render(m))
            return {"signups": m.signups, "weekly_active": m.weekly_active}

        stats = db.run_job(conn, "metrics", now, work)
    out = Path(__file__).resolve().parents[2] / "reports" / "metrics.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(report[0])
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write(report[0])
    log.info("metrics written to %s: %s", out, stats)
    return 0


def _run_backtest(args: argparse.Namespace) -> int:
    """Fetch what is missing (unless --offline), run the backtest, write reports/backtest.md.
    Run by hand (make backtest), not on a schedule. See tidings/ideas/job.py."""
    import httpx

    from tidings import db
    from tidings.clock import utc_now
    from tidings.ideas import data, job
    from tidings.sec.edgar import Edgar
    from tidings.sec.edgar import make_client as sec_client

    settings = get_settings()
    now = utc_now()
    directory = data.BACKTEST_DIR
    universe_file = directory / "universe.csv"
    if not universe_file.exists():
        with db.connect(settings.require("database_url")) as conn:
            rows = conn.execute(
                "select symbol, cik, sector from public.securities where in_sp500 and active"
            ).fetchall()
        data.save_universe(data.model_universe(rows), universe_file)
    members = data.read_universe(universe_file)
    log.info("universe: %d stocks", len(members))

    dtb3_file = directory / "dtb3.csv"
    if not args.offline:
        from tidings.market.tiingo import Tiingo
        from tidings.market.tiingo import make_client as tiingo_client

        tiingo = Tiingo(tiingo_client(settings.require("tiingo_api_key")))
        symbols = [data.BENCHMARK, *(m.symbol for m in members)]
        fetched = data.fetch_prices(tiingo, symbols, directory, now.date())
        log.info("prices: fetched %d new symbols", fetched)
        with httpx.Client(timeout=30.0) as http:
            data.fetch_dtb3(http, dtb3_file)
    with sec_client(settings.require("sec_contact_email")) as sec_http:
        facts = data.load_facts(Edgar(sec_http), members, now)
    inputs = job.build_inputs(members, directory, facts, dtb3_file.read_text())
    outcome = job.run_all(inputs)
    path = job.write_reports(outcome)
    log.info("wrote %s", path)
    if settings.database_url:
        with db.connect(settings.database_url) as conn:
            job.save_run(conn, outcome, now)
            conn.commit()
    return 0


def _run_ideas(args: argparse.Namespace) -> int:
    """First Monday 6:00: publish the month's ideas (tidings/ideas/live.py). Needs the price
    history on disk from `make backtest`; --dry-run stores a preview for the owner only."""
    from tidings import db
    from tidings.clock import to_ny, utc_now
    from tidings.ideas import data, live
    from tidings.ideas.store import PgIdeasStore
    from tidings.sec.edgar import Edgar
    from tidings.sec.edgar import make_client as sec_client

    settings = get_settings()
    now = utc_now()
    if not (args.force or args.dry_run or live.ideas_due(now)):
        log.info("ideas: not due at this time")
        return 0
    directory = data.BACKTEST_DIR
    universe_file = directory / "universe.csv"
    if not universe_file.exists():
        log.warning("ideas: no price history here (gate H8; run make backtest first). Skipped.")
        return 0
    members = data.read_universe(universe_file)
    if not args.offline:
        from tidings.market.tiingo import Tiingo
        from tidings.market.tiingo import make_client as tiingo_client

        tiingo = Tiingo(tiingo_client(settings.require("tiingo_api_key")))
        symbols = [m.symbol for m in members]
        data.update_prices(tiingo, symbols, directory, to_ny(now).date())
    with (
        sec_client(settings.require("sec_contact_email")) as sec_http,
        db.connect(settings.require("database_url")) as conn,
    ):
        sec = Edgar(sec_http)
        facts = data.load_facts(sec, members, now)
        store = PgIdeasStore(conn)
        llm = _llm_within_budget(conn, now)

        def work() -> dict[str, Any]:
            run = live.run_ideas(store, members, directory, facts, _market(), sec, llm, now,
                                 dry_run=args.dry_run)  # fmt: skip
            return {"picks": run.picks, "stored": run.stored, "as_of": str(run.as_of),
                    "dry_run": args.dry_run, **_tokens(llm)}  # fmt: skip

        try:
            stats = db.run_job(conn, "ideas", now, work)
        finally:
            _record_llm(conn, llm)
    log.info("ideas: %s", stats)
    return 0


def _run_scoreboard(args: argparse.Namespace) -> int:
    """Trading days 17:30: entry prices, retired picks and the index against SPY."""
    from tidings import db
    from tidings.clock import WEEKDAYS, is_trading_day, to_ny, utc_now
    from tidings.ideas import live
    from tidings.ideas.store import PgIdeasStore

    now = utc_now()
    with db.connect(get_settings().require("database_url")) as conn:
        if not args.force and not is_trading_day(to_ny(now).date()):
            log.info("scoreboard: not a trading day")
            return 0
        if not _due(conn, "scoreboard", live.SCOREBOARD_SLOTS, WEEKDAYS, now, args.force):
            return 0
        stats = db.run_job(conn, "scoreboard", now, lambda: live.run_scoreboard(PgIdeasStore(conn)))
    log.info("scoreboard: %s", stats)
    return 0


def _run_checkup(args: argparse.Namespace) -> int:
    """Trading days 17:30: each user's portfolio check-up (SPEC 19), from stored data only."""
    from tidings import db
    from tidings.checkup.job import run_checkup
    from tidings.clock import WEEKDAYS, is_trading_day, to_ny, utc_now
    from tidings.ideas.live import SCOREBOARD_SLOTS

    now = utc_now()
    with db.connect(get_settings().require("database_url")) as conn:
        if not args.force and not is_trading_day(to_ny(now).date()):
            log.info("checkup: not a trading day")
            return 0
        # Same 17:30 slot as the scoreboard: both need the day's closes.
        if not _due(conn, "checkup", SCOREBOARD_SLOTS, WEEKDAYS, now, args.force):
            return 0
        stats = db.run_job(conn, "checkup", now, lambda: run_checkup(conn, now))
    log.info("checkup: %s", stats)
    return 0


def _run_briefing(args: argparse.Namespace) -> int:
    """Trading days 9:00: each user's morning briefing, saved for the Briefing tab, and one
    notification that it is ready (tidings/briefing.py)."""
    import httpx

    from tidings import db
    from tidings.briefing import run_briefing
    from tidings.clock import BRIEFING_SLOTS, WEEKDAYS, is_trading_day, to_ny, utc_now
    from tidings.delivery.senders import make_senders
    from tidings.delivery.store import PgDeliveryStore

    now = utc_now()
    with db.connect(get_settings().require("database_url")) as conn:
        if not args.force and not is_trading_day(to_ny(now).date()):
            log.info("briefing: not a trading day")
            return 0
        if not _due(conn, "briefing", BRIEFING_SLOTS, WEEKDAYS, now, args.force):
            return 0
        with httpx.Client(timeout=30.0) as http:
            senders = make_senders(get_settings(), http)
            store = PgDeliveryStore(conn)
            stats = db.run_job(
                conn, "briefing", now,
                lambda: run_briefing(store, senders, _links(), now, commit=conn.commit),
            )  # fmt: skip
    log.info("briefing finished: %s", stats)
    return 0


# Jobs that are built. The rest print which phase builds them.
BUILT: dict[str, Callable[[argparse.Namespace], int]] = {
    "sync": _run_sync,
    "tick": _run_tick,
    "earnings": _run_earnings,
    "backfill": _run_backfill,
    "digest": _run_digest,
    "briefing": _run_briefing,
    "weekly": _run_weekly,
    "metrics": _run_metrics,
    "backtest": _run_backtest,
    "ideas": _run_ideas,
    "scoreboard": _run_scoreboard,
    "checkup": _run_checkup,
    "catchup": _run_catchup,
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tidings", description=f"{APP_NAME} worker")
    sub = parser.add_subparsers(dest="job", required=True, metavar="job")
    for name, (what, _phase) in JOBS.items():
        p = sub.add_parser(name, help=what)
        p.add_argument("--force", action="store_true", help="run now even if the job is not due")
        if name in ("backtest", "ideas"):
            p.add_argument("--offline", action="store_true", help="use only data already on disk")
        if name == "catchup":
            p.add_argument("--symbols", help="comma-separated symbols, for example AMZN,NOW")
        if name == "ideas":
            p.add_argument(
                "--dry-run", action="store_true", help="store a preview only the owner can see"
            )
        p.set_defaults(run=BUILT.get(name, _not_built(name)))
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    setup_logging()
    args = build_parser().parse_args(argv)
    run: Callable[[argparse.Namespace], int] = args.run
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
