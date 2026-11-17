"""scan_ticker / pull_ticker_data against a fake yf.Ticker."""

import json
import sqlite3
from types import SimpleNamespace

import pandas as pd
import pytest

import scanner
from db import schema

GOOD_INFO = {
    "quoteType": "EQUITY", "marketCap": 5e9, "trailingPE": 15.0, "forwardPE": 14.0, "trailingEps": 3.0,
    "totalRevenue": 2e9, "revenueGrowth": 0.10, "debtToEquity": 50.0, "averageVolume": 1_000_000,
    "grossMargins": 0.4, "operatingMargins": 0.2, "returnOnEquity": 0.15, "returnOnAssets": 0.08,
    "netIncomeToCommon": 1e8, "totalDebt": 5e8, "totalCash": 3e8, "ebitda": 4e8,
    "currentPrice": 100.0, "fiftyTwoWeekHigh": 110.0, "sector": "Technology", "industry": "Software",
}
YEARS = pd.to_datetime(["2025-12-31", "2024-12-31", "2023-12-31", "2022-12-31"])


def eps_frame(values):
    return pd.DataFrame([values], index=["Diluted EPS"], columns=YEARS[: len(values)])


def install_fake(monkeypatch, info=None, eps=(1.5, 1.3, 1.1, 0.9), info_error=None, fin_error=None):
    """Replace scanner.yf with a module whose Ticker returns the given data (or raises)."""
    class FakeTicker:
        def __init__(self, symbol):
            self.symbol = symbol

        @property
        def info(self):
            if info_error:
                raise info_error
            return GOOD_INFO if info is None else info

        @property
        def financials(self):
            if fin_error:
                raise fin_error
            return eps_frame(list(eps))

        @property
        def cashflow(self):
            return pd.DataFrame([[2e8, 1.5e8]], index=["Free Cash Flow"], columns=YEARS[:2])

    monkeypatch.setattr(scanner, "yf", SimpleNamespace(Ticker=FakeTicker))


@pytest.fixture
def unscanned(seeded_db):
    return seeded_db, seeded_db.get_ticker_by_symbol("NEWA")["id"]       # a ticker with no data yet


def flag_of(db, tid):
    r = db.get_flag(tid)
    return (r["flag"], r["notes"]) if r else None


# ── OK ────────────────────────────────────────────────────────────────────────

def test_ok_pull_stores_financials_flag_and_eps_history(monkeypatch, unscanned):
    db, tid = unscanned
    install_fake(monkeypatch)
    assert scanner.scan_ticker("NEWA", tid, db) == "OK"
    fin = db.get_latest_financials(tid)
    assert fin["pe_ratio"] == 15.0 and fin["market_cap"] == 5e9
    assert json.loads(fin["eps_history"]) == [1.5, 1.3, 1.1, 0.9]
    assert flag_of(db, tid)[0] == schema.FLAG_BUY_CANDIDATE
    assert db.get_ticker_by_symbol("NEWA")["sector"] == "Technology"


def test_missing_eps_year_is_stored_as_null(monkeypatch, unscanned):
    db, tid = unscanned
    install_fake(monkeypatch, eps=(1.5, float("nan"), 1.1, 0.9))
    scanner.scan_ticker("NEWA", tid, db)
    assert json.loads(db.get_latest_financials(tid)["eps_history"]) == [1.5, None, 1.1, 0.9]


# ── UNUSABLE ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("info, eps, expect", [
    ({**GOOD_INFO, "quoteType": "ETF"},        (1.5, 1.3, 1.1), "quoteType=ETF"),
    ({**GOOD_INFO, "marketCap": None},         (1.5, 1.3, 1.1), "No market cap"),
    (GOOD_INFO,                                (1.0, None, None), "Insufficient EPS history"),
    (GOOD_INFO,                                (1.0, -2.0, -1.0), "Insufficient EPS history"),
])
def test_unusable_is_flagged_error_with_a_reason(monkeypatch, unscanned, info, eps, expect):
    db, tid = unscanned
    install_fake(monkeypatch, info=info, eps=eps)
    assert scanner.scan_ticker("NEWA", tid, db) == "SKIP"
    flag, notes = flag_of(db, tid)
    assert flag == schema.FLAG_ERROR and expect in notes
    assert db.get_latest_financials(tid) is None


def test_unusable_does_overwrite_an_existing_flag(monkeypatch, seeded_db):
    """A ticker that became a non-equity really is no longer screenable."""
    tid = seeded_db.get_ticker_by_symbol("AAAA")["id"]
    install_fake(monkeypatch, info={**GOOD_INFO, "quoteType": "ETF"})
    scanner.scan_ticker("AAAA", tid, seeded_db)
    assert flag_of(seeded_db, tid)[0] == schema.FLAG_ERROR


# ── FAILED (B4) ───────────────────────────────────────────────────────────────

FAILURES = {
    "exception":      dict(info_error=RuntimeError("429 Too Many Requests")),
    "empty info":     dict(info={}),
    "degraded info":  dict(info={"trailingPegRatio": None}),
    "financials err": dict(fin_error=ConnectionError("reset by peer")),
}


@pytest.mark.parametrize("kwargs", FAILURES.values(), ids=FAILURES.keys())
def test_failed_pull_leaves_an_existing_flag_intact_b4(monkeypatch, seeded_db, kwargs):
    tid = seeded_db.get_ticker_by_symbol("AAAA")["id"]
    before_flag, before_notes = flag_of(seeded_db, tid)
    before_fin = dict(seeded_db.get_latest_financials(tid))
    assert before_flag == schema.FLAG_BUY_CANDIDATE

    install_fake(monkeypatch, **kwargs)
    assert scanner.scan_ticker("AAAA", tid, seeded_db) == "FAIL"

    assert flag_of(seeded_db, tid) == (before_flag, before_notes)
    assert dict(seeded_db.get_latest_financials(tid)) == before_fin


@pytest.mark.parametrize("kwargs", FAILURES.values(), ids=FAILURES.keys())
def test_failed_pull_with_no_flag_writes_fetch_failed(monkeypatch, unscanned, kwargs):
    db, tid = unscanned
    install_fake(monkeypatch, **kwargs)
    assert scanner.scan_ticker("NEWA", tid, db) == "FAIL"
    assert flag_of(db, tid) == (schema.FLAG_ERROR, "fetch failed")


def test_failed_then_ok_recovers(monkeypatch, unscanned):
    db, tid = unscanned
    install_fake(monkeypatch, info_error=RuntimeError("boom"))
    assert scanner.scan_ticker("NEWA", tid, db) == "FAIL"
    install_fake(monkeypatch)
    assert scanner.scan_ticker("NEWA", tid, db) == "OK"
    assert flag_of(db, tid)[0] == schema.FLAG_BUY_CANDIDATE


# ── same-day rescan (B6) ──────────────────────────────────────────────────────

def test_same_day_rescan_refreshes_the_stored_numbers_b6(monkeypatch, unscanned):
    db, tid = unscanned
    install_fake(monkeypatch)
    scanner.scan_ticker("NEWA", tid, db)
    first = db.get_latest_financials(tid)

    install_fake(monkeypatch, info={**GOOD_INFO, "trailingPE": 20.0, "marketCap": 6e9})
    assert scanner.scan_ticker("NEWA", tid, db) == "OK"
    second = db.get_latest_financials(tid)

    assert second["id"] == first["id"]
    assert second["pe_ratio"] == 20.0 and second["market_cap"] == 6e9
    conn = sqlite3.connect(db.db_path)
    try:
        assert conn.execute("SELECT COUNT(*) FROM financials WHERE ticker_id = ?", (tid,)).fetchone()[0] == 1
    finally:
        conn.close()


def test_insert_financials_always_returns_the_row_id(seeded_db):
    tid = seeded_db.get_ticker_by_symbol("NEWA")["id"]
    a = seeded_db.insert_financials(tid, {"scan_date": "2026-01-01", "pe_ratio": 1.0})
    b = seeded_db.insert_financials(tid, {"scan_date": "2026-01-01", "pe_ratio": 2.0})
    assert a and a == b
    assert seeded_db.get_latest_financials(tid)["pe_ratio"] == 2.0
    c = seeded_db.insert_financials(tid, {"scan_date": "2026-01-02", "pe_ratio": 3.0})
    assert c != a


def test_insert_financials_does_not_mutate_the_callers_dict(seeded_db):
    tid = seeded_db.get_ticker_by_symbol("NEWA")["id"]
    data = {"scan_date": "2026-01-01", "pe_ratio": 1.0}
    seeded_db.insert_financials(tid, data)
    assert data == {"scan_date": "2026-01-01", "pe_ratio": 1.0}
