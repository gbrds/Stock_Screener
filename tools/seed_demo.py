"""
Fill a throwaway DB with fake scan data for tests and local UI work.

    SCREENER_DB_PATH=<some tmp file> python tools/seed_demo.py

Refuses to run when SCREENER_DB_PATH is unset (so it can never touch data/screener.db),
or when the target DB already has tickers. tests/conftest.py reuses seed() for `seeded_db`.
"""

import json
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import config
from db import DatabaseService
from db import schema
from screener import compute_trap, evaluate

TODAY = date.today().isoformat()

# Passes every screening criterion; individual tickers override what they need.
_BASE = {
    "pe_ratio": 15.0, "eps_ttm": 3.2,
    "eps_growth_yoy": 0.20, "eps_growth_cagr": 0.22, "eps_growth_avg": 0.21,
    "peg_ratio": 0.68, "peg_ratio_forward": 0.70,
    "revenue_ttm": 2.0e9, "revenue_growth_yoy": 0.12,
    "debt_equity": 0.5, "free_cash_flow": 2.0e8,
    "market_cap": 5.0e9, "avg_volume": 1_500_000,
    "gross_margins": 0.45, "operating_margins": 0.20, "return_on_equity": 0.18,
    "fcf_conversion": 1.1, "net_debt_ebitda": 1.0, "return_on_assets": 0.09,
    "pct_from_52w_high": -0.08,
    "eps_history": json.dumps([3.2, 2.62, 2.15, 1.76]),
}

# (ticker, company, exchange, sector, industry, financial overrides or None)
# Expected flag is noted for readers; seed() computes it with evaluate().
_TICKERS = [
    ("AAAA", "Alpha Analytics",   "NASDAQ", "Technology",       "Software",          {}),                                        # BUY_CANDIDATE
    ("BBBB", "Bravo Brands",      "NYSE",   "Consumer Defensive", "Packaged Foods",  {"pe_ratio": 17.0, "peg_ratio": 0.85,
                                                                                       "peg_ratio_forward": 0.9}),               # BUY_CANDIDATE
    ("TRPA", "Trap Alpha",        "NASDAQ", "Industrials",      "Machinery",         {"eps_growth_yoy": -0.05}),                 # TRAP_DEMOTED (yoy<0)
    ("TRPB", "Trap Bravo",        "NYSE",   "Energy",           "Oil & Gas",         {"peg_ratio_forward": 1.4}),                # TRAP_DEMOTED (fwd decel)
    ("WCHA", "Watch Alpha",       "NASDAQ", "Healthcare",       "Devices",           {"market_cap": 1.0e8}),                     # WATCHLIST (mcap)
    ("WCHB", "Watch Bravo",       "NYSE",   "Financial Services", "Banks",           {"revenue_growth_yoy": -0.02}),             # WATCHLIST (revenue)
    ("WCHC", "Watch Charlie",     "NYSE",   "Utilities",        "Electric",          {"debt_equity": 3.0}),                      # WATCHLIST (D/E)
    ("PASA", "Pass Alpha",        "NASDAQ", "Technology",       "Semiconductors",    {"pe_ratio": 30.0, "peg_ratio": 2.4,
                                                                                       "peg_ratio_forward": 2.2}),               # PASS (peg high)
    ("PASB", "Pass Bravo",        "NYSE",   "Real Estate",      "REIT",              {"eps_growth_yoy": None, "eps_growth_cagr": None,
                                                                                       "eps_growth_avg": None, "peg_ratio": None,
                                                                                       "peg_ratio_forward": None}),              # PASS (no peg)
    ("PASC", "Pass Charlie",      "NASDAQ", "Communication Services", "Telecom",     {"pe_ratio": 9.0, "peg_ratio": 0.3,
                                                                                       "peg_ratio_forward": 0.3}),               # PASS (peg low)
    ("ERRA", "Error Alpha",       "NYSE",   None,               None,                None),                                      # ERROR, no financials
    ("NEWA", "Never Scanned",     "NASDAQ", None,               None,                None),                                      # no flag, no financials
]


def seed(db: DatabaseService) -> None:
    """Insert fake tickers, financials, flags, one holding and one watchlist entry."""
    db.upsert_tickers([
        {"ticker": t, "company_name": name, "exchange": ex, "sector": sec,
         "industry": ind, "last_updated": TODAY}
        for t, name, ex, sec, ind, _ in _TICKERS
    ])
    for t, _, _, _, _, over in _TICKERS:
        tid = db.get_ticker_by_symbol(t)["id"]
        if over is None:
            if t == "ERRA":
                db.upsert_flag(tid, schema.FLAG_ERROR, notes="No usable data from yfinance")
            continue
        fin = {**_BASE, **over, "scan_date": TODAY}
        trapped, reason = compute_trap(fin)
        fin["trap_flag"] = 1 if trapped else 0
        fin["trap_reason"] = reason
        db.insert_financials(tid, dict(fin))
        flag, notes = evaluate(fin)
        db.upsert_flag(tid, flag, notes=notes)

    db.insert_holding("AAAA", 10.0, 50.0)
    db.add_to_watchlist("WCHA", "waiting for a bigger market cap")


def main() -> int:
    if not os.environ.get("SCREENER_DB_PATH"):
        print("Refusing to run: SCREENER_DB_PATH is not set (would seed data/screener.db).")
        return 1
    if config.DB_PATH.resolve() == (config.BASE_DIR / "data" / "screener.db").resolve():
        print("Refusing to run: SCREENER_DB_PATH points at the real data/screener.db.")
        return 1
    db = DatabaseService(config.DB_PATH)
    db.initialize()
    if db.get_ticker_count():
        print(f"Refusing to run: {config.DB_PATH} already has tickers. Use a fresh path.")
        return 1
    seed(db)
    print(f"Seeded {db.get_ticker_count()} tickers into {config.DB_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
