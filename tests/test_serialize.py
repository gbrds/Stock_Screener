import sqlite3

from core import serialize, services
from core.serialize import STOCK_KEYS, stock_dict


def test_stock_dict_has_exactly_the_documented_keys(seeded_db):
    d = services.stock_detail("AAAA")
    assert set(d) == set(STOCK_KEYS)


def test_signal_map_is_the_only_source(seeded_db):
    by_sym = {r["sym"]: r["signal"] for r in services.browse(limit=200)["rows"]}
    assert by_sym["AAAA"] == "buy"
    assert by_sym["TRPA"] == "trap"
    assert by_sym["WCHA"] == "watch"
    assert by_sym["PASA"] == "none"


def test_missing_columns_come_back_as_none(seeded_db):
    # browse() does not select eps_avg, industry-less rows etc.
    row = services.browse(limit=1)["rows"][0]
    assert row["eps_avg"] is None and row["trap_reason"] is None and row["eps_history"] is None
    assert "sym" in row and "peg" in row


def test_eps_history_is_parsed_from_json(seeded_db):
    assert services.stock_detail("AAAA")["eps_history"] == [3.2, 2.62, 2.15, 1.76]


def test_eps_history_garbage_is_none():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT 'X' AS ticker, 'not json' AS eps_history").fetchone()
    assert stock_dict(row)["eps_history"] is None
    row = conn.execute("SELECT 'X' AS ticker, '{\"a\": 1}' AS eps_history").fetchone()
    assert stock_dict(row)["eps_history"] is None


def test_holding_rows_keep_status_equal_to_signal_including_trap(seeded_db):
    """B7: a trap-demoted holding used to show no signal."""
    services.holding_add("TRPA", 5, 20)
    by_sym = {h["sym"]: h for h in services.holdings()}
    assert by_sym["TRPA"]["status"] == "trap" == by_sym["TRPA"]["signal"]
    assert by_sym["AAAA"]["status"] == "buy"
    assert by_sym["AAAA"]["shares"] == 10.0 and by_sym["AAAA"]["cost"] == 50.0 and by_sym["AAAA"]["id"]


def test_watchlist_rows_fall_back_to_unscanned(seeded_db):
    services.watchlist_add("NEWA", "no data yet")
    by_sym = {w["sym"]: w for w in services.watchlist()}
    assert by_sym["NEWA"]["flag"] == "UNSCANNED" and by_sym["NEWA"]["signal"] == "none"
    assert by_sym["NEWA"]["note"] == "no data yet" and by_sym["NEWA"]["added_date"]
    assert by_sym["WCHA"]["flag"] == "WATCHLIST"
