import sqlite3

import batch_runner
import config
from core import scan_control


def _status_rows(db):
    conn = sqlite3.connect(db.db_path)
    try:
        return conn.execute(
            "SELECT scan_id, status, processed_tickers, last_ticker_id, heartbeat_at FROM scan_state"
        ).fetchall()
    finally:
        conn.close()


def _no_sleep(monkeypatch):
    monkeypatch.setattr(batch_runner.time, "sleep", lambda s: None)


def test_run_scan_completes_and_beats(seeded_db, monkeypatch):
    _no_sleep(monkeypatch)
    seen = []
    monkeypatch.setattr(batch_runner, "scan_ticker", lambda sym, tid, db: seen.append(sym) or "OK")
    batch_runner.run_scan(seeded_db)
    assert len(seen) == seeded_db.get_ticker_count()
    (row,) = _status_rows(seeded_db)
    assert row[1] == "complete" and row[2] == len(seen) and row[4] is not None


def test_run_scan_exits_without_scanning_when_another_is_live(seeded_db, monkeypatch):
    _no_sleep(monkeypatch)
    seeded_db.claim_scan("other", config.SCAN_HEARTBEAT_TIMEOUT_S)
    monkeypatch.setattr(batch_runner, "scan_ticker", lambda *a: (_ for _ in ()).throw(AssertionError("scanned")))
    batch_runner.run_scan(seeded_db)
    assert [r[:2] for r in _status_rows(seeded_db)] == [("other", "running")]


def test_stop_pauses_after_the_batch_then_resume_continues(seeded_db, monkeypatch):
    _no_sleep(monkeypatch)
    calls = []

    def fake_scan(sym, tid, db):
        calls.append(sym)
        if len(calls) == 2:
            assert scan_control.stop()["ok"]          # stop requested mid-batch
        return "OK"

    monkeypatch.setattr(batch_runner, "scan_ticker", fake_scan)
    batch_runner.run_scan(seeded_db)
    (row,) = _status_rows(seeded_db)
    assert row[1] == "paused" and row[2] == config.BATCH_SIZE          # finished its batch of 5

    batch_runner.run_scan(seeded_db)                                   # resume
    (row,) = _status_rows(seeded_db)
    assert row[1] == "complete"
    assert len(calls) == seeded_db.get_ticker_count()                  # nothing scanned twice or skipped
    assert len(set(calls)) == len(calls)
