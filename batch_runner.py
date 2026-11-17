"""
Phase 4 — Batch runner with safe stop / resume.

Runs the full market scan in batches of BATCH_SIZE tickers, sleeping
BATCH_SLEEP_MIN–MAX seconds between batches. Checks the stop_requested
flag after every batch and saves position before exiting.

Usage:
    python batch_runner.py            # start or resume full scan
    python batch_runner.py --stop     # request safe stop on running scan
    python batch_runner.py --status   # show current scan state
    python batch_runner.py --holdings # refresh financials/flags for holdings only
"""

import argparse
import logging
import random
import sys
import time
from datetime import datetime, timezone

import config
from core import scan_control
from db import DatabaseService
from scanner import scan_ticker
from screener import run_screener

log = logging.getLogger(__name__)


def _scan_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _setup_logging():
    log_file = config.BASE_DIR / "data" / "scan.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-7s  %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def run_scan(db: DatabaseService):
    """Start a new scan or resume a paused one."""

    # ── Claim: atomically resume, start, or discover another live runner ─────
    claim = db.claim_scan(_scan_id(), config.SCAN_HEARTBEAT_TIMEOUT_S)

    if claim["outcome"] == "live":
        log.warning("Scan %s is already running (live heartbeat) — exiting.", claim["scan_id"])
        return

    scan_id      = claim["scan_id"]
    resume_from  = claim["resume_from"]
    already_done = claim["already_done"]
    if claim["outcome"] == "resumed":
        log.info(
            "Resuming scan %s from ticker id=%d (%d already processed)",
            scan_id, resume_from, already_done,
        )
    else:
        log.info("Starting new scan %s — %d tickers", scan_id, db.get_ticker_count())

    tickers = db.get_tickers_from_position(resume_from)

    if not tickers:
        log.info("No tickers to scan — nothing to do.")
        db.complete_scan(scan_id)
        return

    total     = (already_done + len(tickers))
    processed = already_done
    counts    = {"OK": 0, "SKIP": 0, "FAIL": 0, "ERROR": 0}

    # ── Batch loop ────────────────────────────────────────────────────────────
    batch_size = config.BATCH_SIZE
    failed     = []        # tickers whose fetch failed (maybe transient) — retried once below
    i = 0

    while i < len(tickers):
        batch = tickers[i : i + batch_size]

        for row in batch:
            status = scan_ticker(row["ticker"], row["id"], db)
            counts[status] += 1
            processed += 1
            db.heartbeat(scan_id)
            if status == "FAIL":
                failed.append(row)
            log.info(
                "[%d/%d]  %-10s  %s",
                processed, total, row["ticker"], status,
            )

        last_id = batch[-1]["id"]
        db.update_scan_progress(scan_id, processed, last_id)

        # ── Stop check ───────────────────────────────────────────────────────
        if db.is_stop_requested(scan_id):
            db.pause_scan(scan_id)
            log.info(
                "Safe stop completed — saved at ticker %d of %d  (scan_id=%s)",
                processed, total, scan_id,
            )
            _log_counts(counts)
            return

        i += batch_size

        if i < len(tickers):
            sleep = random.uniform(config.BATCH_SLEEP_MIN, config.BATCH_SLEEP_MAX)
            time.sleep(sleep)

    # ── Retry pass for failed fetches ─────────────────────────────────────────
    if failed:
        _retry_failed(db, scan_id, failed, counts)

    # ── Finished ──────────────────────────────────────────────────────────────
    db.complete_scan(scan_id)
    log.info(
        "Scan complete — %d tickers processed  (scan_id=%s)",
        processed, scan_id,
    )
    _log_counts(counts)
    log.info("Running screener to assign flags…")
    try:
        run_screener(db)
    except Exception as e:
        log.error("Screener failed: %s", e)


def _retry_failed(db: DatabaseService, scan_id: str, failed: list, counts: dict):
    """One more attempt, with the same batching and sleep, for tickers whose fetch failed.
    A stop request ends the retry pass early (the main pass is already fully processed)."""
    log.info("Retrying %d ticker(s) whose fetch failed…", len(failed))
    recovered = 0
    batch_size = config.BATCH_SIZE

    for i in range(0, len(failed), batch_size):
        # Sleep before every retry batch, the first included: the failures are often rate limits.
        time.sleep(random.uniform(config.BATCH_SLEEP_MIN, config.BATCH_SLEEP_MAX))
        if db.is_stop_requested(scan_id):
            log.info("Stop requested — skipping the remaining retries.")
            break
        for row in failed[i : i + batch_size]:
            status = scan_ticker(row["ticker"], row["id"], db)
            db.heartbeat(scan_id)
            if status != "FAIL":
                recovered += 1
                counts["FAIL"] -= 1
                counts[status] += 1
            log.info("[retry]  %-10s  %s", row["ticker"], status)

    log.info("Retry pass: recovered %d of %d.", recovered, len(failed))


def run_holdings_scan(db: DatabaseService):
    """
    Refresh financials + flags for personal holdings only — the weekly cadence
    from the spec. Short and sequential; no scan_state tracking needed. Flagging
    happens per ticker inside scan_ticker.
    """
    holdings = db.get_all_holdings()
    if not holdings:
        log.info("Holdings scan — no holdings to refresh.")
        return

    log.info("Holdings scan — refreshing %d positions", len(holdings))
    counts = {"OK": 0, "SKIP": 0, "FAIL": 0, "ERROR": 0}

    for idx, h in enumerate(holdings, 1):
        ticker_row = db.get_ticker_by_symbol(h["ticker"])
        if not ticker_row:
            log.warning("[%d/%d]  %-10s  not in ticker universe — skipped",
                        idx, len(holdings), h["ticker"])
            counts["SKIP"] += 1
            continue

        status = scan_ticker(h["ticker"], ticker_row["id"], db)
        counts[status] += 1
        log.info("[%d/%d]  %-10s  %s", idx, len(holdings), h["ticker"], status)

        if idx < len(holdings):
            time.sleep(random.uniform(config.BATCH_SLEEP_MIN, config.BATCH_SLEEP_MAX))

    log.info("Holdings scan complete.")
    _log_counts(counts)


def _log_counts(counts: dict):
    log.info(
        "Results: OK=%d  SKIP=%d  FAIL=%d  ERROR=%d",
        counts["OK"], counts["SKIP"], counts["FAIL"], counts["ERROR"],
    )


def request_stop():
    result = scan_control.stop()
    if result["ok"]:
        print(f"Stop requested for scan {result['scan_id']}. Will stop after current batch."
              + (f" ({result['note']})" if result.get("note") else ""))
    else:
        print(f"Not stopping: {result['reason']}.")


def show_status(db: DatabaseService):
    active = db.get_active_scan()
    if not active:
        print("No active scan.")
    else:
        pct = (
            100 * active["processed_tickers"] / active["total_tickers"]
            if active["total_tickers"] else 0
        )
        print(
            f"Scan:       {active['scan_id']}\n"
            f"Status:     {active['status']}\n"
            f"Progress:   {active['processed_tickers']} / {active['total_tickers']}  ({pct:.1f}%)\n"
            f"Started:    {active['started_at']}\n"
            f"Stop flag:  {'YES' if active['stop_requested'] else 'no'}"
        )

    print("\nRecent scans:")
    for row in db.get_scan_history()[:5]:
        print(
            f"  {row['scan_id']}  {row['status']:<10}  "
            f"{row['processed_tickers']}/{row['total_tickers']} tickers"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Stock screener batch runner")
    group  = parser.add_mutually_exclusive_group()
    group.add_argument("--stop",     action="store_true", help="Request safe stop")
    group.add_argument("--status",   action="store_true", help="Show scan status")
    group.add_argument("--holdings", action="store_true", help="Refresh holdings only")
    args = parser.parse_args()

    _setup_logging()

    db = DatabaseService(config.DB_PATH)
    db.initialize()

    if args.stop:
        request_stop()
    elif args.status:
        show_status(db)
    elif args.holdings:
        run_holdings_scan(db)
    else:
        run_scan(db)
