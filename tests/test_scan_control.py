import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

import config
from core import scan_control


def _sql(db, sql, params=()):
    conn = sqlite3.connect(db.db_path)
    try:
        cur = conn.execute(sql, params)
        conn.commit()
        return cur.fetchall()
    finally:
        conn.close()


def age_heartbeat(db, seconds=config.SCAN_HEARTBEAT_TIMEOUT_S + 60):
    old = (datetime.now(timezone.utc) - timedelta(seconds=seconds)).isoformat()
    _sql(db, "UPDATE scan_state SET heartbeat_at = ?", (old,))


def claim(db, scan_id="scan-1"):
    return db.claim_scan(scan_id, config.SCAN_HEARTBEAT_TIMEOUT_S)


def scan_rows(db):
    return _sql(db, "SELECT scan_id, status, stop_requested, heartbeat_at, last_ticker_id, processed_tickers FROM scan_state")


@pytest.fixture
def spawned(monkeypatch):
    calls = []
    monkeypatch.setattr(scan_control, "_spawn_runner", lambda *a: calls.append(a))
    return calls


# ── _spawn_runner (Popen faked; BASE_DIR moved so data/scan.log is never the real one) ──

@pytest.fixture
def popen(monkeypatch, tmp_path):
    (tmp_path / "data").mkdir()
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    calls = []
    monkeypatch.setattr(scan_control.subprocess, "Popen", lambda cmd, **kw: calls.append((cmd, kw)))
    return calls


def test_spawn_on_linux_detaches_without_windows_flags(popen, monkeypatch):
    monkeypatch.setattr(scan_control.sys, "platform", "linux")
    monkeypatch.delattr(scan_control.subprocess, "CREATE_NEW_CONSOLE", raising=False)
    scan_control._spawn_runner("--holdings")
    ((cmd, kw),) = popen
    assert cmd[1].endswith("batch_runner.py") and cmd[2:] == ["--holdings"]
    assert kw["start_new_session"] is True and "creationflags" not in kw
    assert kw["stdout"] is scan_control.subprocess.DEVNULL


def test_spawn_on_windows_opens_a_new_console(popen, monkeypatch):
    monkeypatch.setattr(scan_control.sys, "platform", "win32")
    monkeypatch.setattr(scan_control.subprocess, "CREATE_NEW_CONSOLE", 16, raising=False)
    scan_control._spawn_runner()
    ((cmd, kw),) = popen
    assert kw["creationflags"] == 16 and "start_new_session" not in kw


# ── claim_scan ────────────────────────────────────────────────────────────────

def test_fresh_claim_creates_a_running_live_scan(seeded_db):
    r = claim(seeded_db)
    assert r["outcome"] == "started" and r["scan_id"] == "scan-1" and r["resume_from"] == 0
    (row,) = scan_rows(seeded_db)
    assert row[1] == "running" and row[3] is not None
    assert scan_control.is_live()
    assert scan_control.status()["total"] == seeded_db.get_ticker_count()


def test_second_claim_while_live_is_refused_and_changes_nothing(seeded_db):
    claim(seeded_db, "first")
    before = scan_rows(seeded_db)
    r = claim(seeded_db, "second")
    assert r == {"outcome": "live", "scan_id": "first"}
    assert scan_rows(seeded_db) == before            # same single row, untouched


def test_stale_running_scan_is_reclaimed_and_resumes_from_saved_id(seeded_db):
    claim(seeded_db, "first")
    seeded_db.update_scan_progress("first", 5, 7)
    age_heartbeat(seeded_db)
    assert not scan_control.is_live()

    r = claim(seeded_db, "second")
    assert r == {"outcome": "resumed", "scan_id": "first", "resume_from": 7, "already_done": 5}
    assert len(scan_rows(seeded_db)) == 1
    assert scan_control.is_live()


def test_running_row_with_no_heartbeat_is_a_ghost(seeded_db):
    """Rows written before migration 005 have heartbeat_at NULL."""
    _sql(seeded_db, "INSERT INTO scan_state (scan_id, status, total_tickers, started_at) "
                    "VALUES ('old', 'running', 10, '2026-06-01T00:00:00+00:00')")
    assert not scan_control.is_live()
    assert claim(seeded_db)["outcome"] == "resumed"


def test_resumed_scan_reads_as_running_b1(seeded_db):
    claim(seeded_db, "first")
    seeded_db.pause_scan("first")
    assert scan_control.status()["status"] == "paused" and not scan_control.status()["live"]

    assert claim(seeded_db, "x")["outcome"] == "resumed"
    s = scan_control.status()
    assert s["status"] == "running" and s["live"] is True and s["stop_requested"] is False


def test_resume_clears_a_leftover_stop_flag_b3(seeded_db):
    claim(seeded_db, "first")
    seeded_db.request_stop("first")
    _sql(seeded_db, "UPDATE scan_state SET status = 'paused'")      # runner died with the flag set
    claim(seeded_db, "x")
    assert scan_rows(seeded_db)[0][2] == 0


def test_completed_scan_is_not_resumed(seeded_db):
    claim(seeded_db, "first")
    seeded_db.complete_scan("first")
    assert claim(seeded_db, "second")["outcome"] == "started"
    assert len(scan_rows(seeded_db)) == 2


# ── status ────────────────────────────────────────────────────────────────────

def test_status_idle_and_old_keys(seeded_db):
    assert scan_control.status() == {"active": False, "live": False, "last": None}
    claim(seeded_db)
    s = scan_control.status()
    assert {"active", "scan_id", "status", "processed", "total", "pct", "stop_requested",
            "started_at", "paused_at", "cur", "live"} <= set(s)


def test_stale_running_reports_as_paused(seeded_db):
    claim(seeded_db)
    age_heartbeat(seeded_db)
    s = scan_control.status()
    assert s["active"] and s["status"] == "paused" and s["live"] is False


# ── stop ──────────────────────────────────────────────────────────────────────

def test_stop_with_no_scan(seeded_db):
    assert scan_control.stop() == {"ok": False, "reason": "no scan to stop"}


def test_stop_on_live_scan_sets_the_flag(seeded_db):
    claim(seeded_db)
    assert scan_control.stop()["ok"] is True
    assert scan_rows(seeded_db)[0][2] == 1


def test_stop_on_paused_scan_does_not_set_the_flag_b3(seeded_db):
    claim(seeded_db)
    seeded_db.pause_scan("scan-1")
    r = scan_control.stop()
    assert r["ok"] is False and "paused" in r["reason"]
    assert scan_rows(seeded_db)[0][2] == 0


def test_stop_on_stale_running_marks_paused(seeded_db):
    claim(seeded_db)
    age_heartbeat(seeded_db)
    r = scan_control.stop()
    assert r["ok"] is True and "marked paused" in r["note"]
    row = scan_rows(seeded_db)[0]
    assert row[1] == "paused" and row[2] == 0


# ── start / guards ────────────────────────────────────────────────────────────

def test_start_spawns_when_idle_or_paused_or_stale(seeded_db, spawned):
    assert scan_control.start() == {"ok": True}
    claim(seeded_db)
    seeded_db.pause_scan("scan-1")
    assert scan_control.start()["ok"]
    claim(seeded_db)
    age_heartbeat(seeded_db)
    assert scan_control.start()["ok"]
    assert len(spawned) == 3


def test_start_while_live_is_refused_and_does_not_spawn_b2(seeded_db, spawned):
    claim(seeded_db)
    assert scan_control.start() == {"ok": False, "reason": "already running"}
    assert spawned == []
    assert scan_rows(seeded_db)[0][1] == "running"          # the live row was not paused


def test_holdings_scan_wipe_reset_are_refused_while_live(seeded_db, spawned):
    claim(seeded_db)
    for fn in (scan_control.start_holdings, scan_control.wipe, scan_control.reset):
        assert fn()["ok"] is False
    assert spawned == []
    assert seeded_db.get_scan_stats()["buy"] == 2           # nothing wiped


def test_holdings_scan_wipe_reset_allowed_when_stale(seeded_db, spawned):
    claim(seeded_db)
    age_heartbeat(seeded_db)
    assert scan_control.start_holdings()["ok"] and spawned == [("--holdings",)]
    assert scan_control.reset()["ok"]
    claim(seeded_db, "again")
    age_heartbeat(seeded_db)
    assert scan_control.wipe()["ok"]
    assert seeded_db.get_scan_stats()["buy"] == 0


# ── routes ────────────────────────────────────────────────────────────────────

def test_control_routes_return_409_with_reason_and_error(client, seeded_db, spawned):
    assert client.post("/api/start").get_json() == {"ok": True}
    claim(seeded_db)
    r = client.post("/api/start")
    assert r.status_code == 409 and r.get_json()["reason"] == "already running" == r.get_json()["error"]
    assert client.post("/api/wipe").status_code == 409
    assert client.get("/api/status").get_json()["live"] is True
    assert client.post("/api/stop").status_code == 200
    seeded_db.pause_scan("scan-1")
    assert client.post("/api/stop").status_code == 409


# ── boot recovery ─────────────────────────────────────────────────────────────

def test_boot_recovery_pauses_ghost_and_resumes_it(seeded_db, spawned, monkeypatch):
    import dashboard
    monkeypatch.delenv("WERKZEUG_RUN_MAIN", raising=False)
    claim(seeded_db)
    age_heartbeat(seeded_db)
    dashboard._boot_recovery()
    assert spawned == [()]
    assert scan_rows(seeded_db)[0][1] == "paused"


def test_boot_recovery_leaves_a_live_runner_alone(seeded_db, spawned):
    import dashboard
    claim(seeded_db)
    dashboard._boot_recovery()
    assert spawned == [] and scan_rows(seeded_db)[0][1] == "running"
