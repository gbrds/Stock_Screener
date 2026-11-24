"""
Start / stop / status for scans, built on a real liveness check.

A scan is *live* when its row says 'running' AND its heartbeat is fresh
(config.SCAN_HEARTBEAT_TIMEOUT_S). A 'running' row with a stale heartbeat is a ghost
left by a dead runner: it is reported and treated as paused, and the next runner
reclaims it. Returns plain dicts; failures are {"ok": False, "reason": ...}.
"""

import subprocess
import sys

import config
from db import schema
from db.database_service import scan_is_live

from .runtime import get_db


def _is_live(scan) -> bool:
    return scan_is_live(scan, config.SCAN_HEARTBEAT_TIMEOUT_S)


def is_live() -> bool:
    """True when a scan is currently running (its runner is alive)."""
    return _is_live(get_db().get_active_scan())


def _spawn_runner(*extra_args) -> None:
    cmd = [sys.executable, str(config.BASE_DIR / "batch_runner.py"), *extra_args]
    if sys.platform == "win32":
        subprocess.Popen(cmd, creationflags=subprocess.CREATE_NEW_CONSOLE, cwd=str(config.BASE_DIR))
        return
    # No console windows on Linux: run in its own session so Ctrl+C or a closed SSH session
    # does not reach it. The runner logs to data/scan.log itself; stderr goes there too so a
    # crash before logging starts is not lost. Stop it with the Stop button / --stop.
    with open(config.BASE_DIR / "data" / "scan.log", "a", encoding="utf-8") as err:
        subprocess.Popen(
            cmd,
            start_new_session=True,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=err,
            cwd=str(config.BASE_DIR),
        )


def status() -> dict:
    """The /api/status payload plus `live`. A stale 'running' row reports status 'paused'."""
    db = get_db()
    active = db.get_active_scan()
    if not active:
        history = db.get_scan_history()
        last = dict(history[0]) if history else None
        return {"active": False, "live": False, "last": last}

    live = _is_live(active)
    state = active["status"]
    if state == schema.SCAN_RUNNING and not live:
        state = schema.SCAN_PAUSED

    total     = active["total_tickers"] or 0
    processed = active["processed_tickers"] or 0
    pct       = round(100 * processed / total, 1) if total else 0

    cur = None
    if active["last_ticker_id"]:
        row = db.get_ticker_by_id(active["last_ticker_id"])
        cur = row["ticker"] if row else None

    return {
        "active":         True,
        "live":           live,
        "scan_id":        active["scan_id"],
        "status":         state,
        "processed":      processed,
        "total":          total,
        "pct":            pct,
        "stop_requested": bool(active["stop_requested"]),
        "started_at":     active["started_at"],
        "paused_at":      active["paused_at"],
        "cur":            cur,
    }


def start() -> dict:
    """Spawn a runner unless a scan is live. If two starts race, the runner's atomic
    claim_scan() lets exactly one proceed and the other exits."""
    if is_live():
        return {"ok": False, "reason": "already running"}
    _spawn_runner()
    return {"ok": True}


def stop() -> dict:
    db = get_db()
    active = db.get_active_scan()
    if not active:
        return {"ok": False, "reason": "no scan to stop"}
    if active["status"] == schema.SCAN_PAUSED:
        return {"ok": False, "reason": "scan is already paused"}
    if _is_live(active):
        db.request_stop(active["scan_id"])
        return {"ok": True, "scan_id": active["scan_id"]}
    # 'running' but the runner is gone: mark it paused so it can be resumed.
    db.pause_scan(active["scan_id"])
    return {"ok": True, "scan_id": active["scan_id"], "note": "runner was not alive; marked paused"}


def start_holdings() -> dict:
    if is_live():
        return {"ok": False, "reason": "A full scan is running — try again after it finishes"}
    _spawn_runner("--holdings")
    return {"ok": True}


def reset() -> dict:
    """Mark a stuck scan complete without touching scan data. Refused while live."""
    if is_live():
        return {"ok": False, "reason": "A scan is running — stop it first"}
    get_db().force_complete_active_scan()
    return {"ok": True}


def wipe() -> dict:
    if is_live():
        return {"ok": False, "reason": "Cannot wipe while a scan is running"}
    get_db().wipe_scan_data()
    return {"ok": True}
