"""
Phase 1 verification — spin up DB, insert a dummy ticker, read it back.
"""

import sys
import config
from db import DatabaseService

db = DatabaseService(config.DB_PATH)

print(f"DB path: {config.DB_PATH}")

db.initialize()
print("OK  DB initialized, all tables created")

# Insert dummy ticker
db.upsert_tickers([{
    "ticker":       "TEST",
    "company_name": "Test Corp",
    "exchange":     "NYSE",
    "sector":       "Technology",
    "industry":     "Software",
    "last_updated": "2026-06-05",
}])
print("OK  Dummy ticker inserted")

# Read it back
row = db.get_ticker_by_symbol("TEST")
if row is None:
    print("FAIL  Could not read ticker back")
    sys.exit(1)

print(f"OK  Read back: id={row['id']}  ticker={row['ticker']}  "
      f"exchange={row['exchange']}  sector={row['sector']}")

# Upsert (update existing)
db.upsert_tickers([{
    "ticker":       "TEST",
    "company_name": "Test Corp Updated",
    "exchange":     "NYSE",
    "sector":       "Technology",
    "industry":     "Software",
    "last_updated": "2026-06-05",
}])
row = db.get_ticker_by_symbol("TEST")
assert row["company_name"] == "Test Corp Updated", "Upsert did not update"
print("OK  Upsert updated existing row correctly")

# Count
count = db.get_ticker_count()
print(f"OK  Ticker count: {count}")

# Financials
db.insert_financials(row["id"], {
    "scan_date":          "2026-06-05",
    "pe_ratio":           31.5,
    "eps_ttm":            6.54,
    "eps_growth_yoy":     2.145,
    "peg_ratio":          0.69,
    "peg_ratio_forward":  0.66,
    "revenue_ttm":        253_000_000_000,
    "revenue_growth_yoy": 0.852,
    "debt_equity":        0.066,
    "free_cash_flow":     96_700_000_000,
    "market_cap":         4_992_000_000_000,
    "avg_volume":         166_389_520,
    "gross_margins":      0.741,
    "operating_margins":  0.656,
    "return_on_equity":   1.143,
})
fin = db.get_latest_financials(row["id"])
assert fin is not None
print(f"OK  Financials inserted and read back: peg={fin['peg_ratio']}  market_cap={fin['market_cap']:.2e}")

# Flag
from db.schema import FLAG_BUY_CANDIDATE
db.upsert_flag(row["id"], FLAG_BUY_CANDIDATE, notes="test flag")
flags = db.get_flags_by_type(FLAG_BUY_CANDIDATE)
assert len(flags) == 1
print(f"OK  Flag inserted: {flags[0]['flag']}")

# Scan state
scan_id = "test-scan-001"
db.create_scan(scan_id, total_tickers=100)
active = db.get_active_scan()
assert active is not None and active["scan_id"] == scan_id
print(f"OK  Scan created: {active['scan_id']}  status={active['status']}")

db.update_scan_progress(scan_id, processed=50, last_ticker_id=row["id"])
db.request_stop(scan_id)
assert db.is_stop_requested(scan_id)
print("OK  Stop flag set and detected")

db.pause_scan(scan_id)
active = db.get_active_scan()
assert active["status"] == "paused"
print(f"OK  Scan paused at ticker id={active['last_ticker_id']}")

db.complete_scan(scan_id)
print("OK  Scan marked complete")

# Holdings
db.insert_holding("TEST", shares=100, avg_buy_price=150.0)
holdings = db.get_all_holdings()
assert len(holdings) == 1
print(f"OK  Holding inserted: {holdings[0]['ticker']}  shares={holdings[0]['shares']}")

print("\nPhase 1 complete — all checks passed.")
