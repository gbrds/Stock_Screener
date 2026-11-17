import sqlite3
from pathlib import Path

from db import DatabaseService

MIGRATIONS = sorted(p.name for p in (Path(__file__).parent.parent / "db" / "migrations").glob("*.sql"))


def _tables(path):
    conn = sqlite3.connect(path)
    try:
        return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        conn.close()


def test_all_migrations_apply_cleanly(db):
    conn = sqlite3.connect(db.db_path)
    try:
        applied = sorted(r[0] for r in conn.execute("SELECT name FROM schema_migrations"))
    finally:
        conn.close()
    assert applied == MIGRATIONS
    assert {"tickers", "financials", "flags", "holdings", "scan_state", "watchlist"} <= _tables(db.db_path)


def test_initialize_is_idempotent(db):
    db.initialize()
    conn = sqlite3.connect(db.db_path)
    try:
        assert conn.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] == len(MIGRATIONS)
    finally:
        conn.close()
