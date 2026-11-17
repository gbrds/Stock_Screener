import sqlite3

import pytest

from db import schema

OLD_DATE = "2020-01-01"
OLD_PE = 999.0


@pytest.fixture
def two_dates(seeded_db):
    """Every ticker that has financials also gets a much older, clearly different row."""
    conn = sqlite3.connect(seeded_db.db_path)
    try:
        conn.execute(
            """
            INSERT INTO financials (ticker_id, scan_date, pe_ratio, peg_ratio, market_cap)
            SELECT DISTINCT ticker_id, ?, ?, 0.01, 1 FROM financials
            """,
            (OLD_DATE, OLD_PE),
        )
        conn.commit()
        n = conn.execute("SELECT COUNT(DISTINCT ticker_id) FROM financials").fetchone()[0]
    finally:
        conn.close()
    return seeded_db, n


def test_view_returns_one_newest_row_per_ticker(two_dates):
    db, n = two_dates
    conn = sqlite3.connect(db.db_path)
    try:
        rows = conn.execute("SELECT ticker_id, scan_date, pe_ratio FROM latest_financials").fetchall()
    finally:
        conn.close()
    assert len(rows) == n
    assert all(r[1] != OLD_DATE and r[2] != OLD_PE for r in rows)


def test_view_includes_columns_added_by_migration_005(db):
    conn = sqlite3.connect(db.db_path)
    try:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(latest_financials)")}
    finally:
        conn.close()
    assert {"eps_history", "trap_flag", "pct_from_52w_high"} <= cols


def test_tickers_with_latest_financials(two_dates):
    db, n = two_dates
    rows = db.get_tickers_with_latest_financials()
    assert len(rows) == n
    assert all(r["pe_ratio"] != OLD_PE for r in rows)


def test_flagged_tickers(two_dates):
    db, _ = two_dates
    for flag in (schema.FLAG_BUY_CANDIDATE, schema.FLAG_TRAP_DEMOTED, schema.FLAG_WATCHLIST):
        rows = db.get_flagged_tickers(flag)
        assert rows
        assert all(r["pe_ratio"] != OLD_PE and r["scan_date"] != OLD_DATE for r in rows)


def test_ticker_detail(two_dates):
    db, _ = two_dates
    r = db.get_ticker_detail("AAAA")
    assert r["pe_ratio"] != OLD_PE and r["scan_date"] != OLD_DATE
    assert r["eps_history"] is not None


def test_watchlist_with_financials(two_dates):
    db, _ = two_dates
    rows = db.get_watchlist_with_financials()
    assert len(rows) == 1 and rows[0]["pe_ratio"] != OLD_PE


def test_holdings_with_financials(two_dates):
    db, _ = two_dates
    rows = db.get_holdings_with_financials()
    assert len(rows) == 1 and rows[0]["pe_ratio"] != OLD_PE


def test_browse_and_count(two_dates):
    db, n = two_dates
    assert db.browse_ticker_count() == n
    rows = db.browse_tickers(limit=200)
    assert len(rows) == n
    assert all(r["pe_ratio"] != OLD_PE for r in rows)
