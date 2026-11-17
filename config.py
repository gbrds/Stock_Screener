import os
from pathlib import Path

BASE_DIR = Path(__file__).parent

# --- Database ---
# SCREENER_DB_PATH lets tests and tools/seed_demo.py use a throwaway DB.
DB_PATH = Path(os.environ.get("SCREENER_DB_PATH") or BASE_DIR / "data" / "screener.db")

# --- Scanner ---
BATCH_SIZE = 5
BATCH_SLEEP_MIN = 12.0  # seconds between batches
BATCH_SLEEP_MAX = 18.0
# A 'running' scan whose heartbeat is older than this is treated as dead (killed window,
# crash, reboot). The runner beats after every ticker; one ticker takes seconds.
SCAN_HEARTBEAT_TIMEOUT_S = 180

# --- Flagging thresholds ---
PEG_MIN = 0.6
PEG_MAX = 1.0
REVENUE_GROWTH_MIN = 0.0      # > 0% YoY
MARKET_CAP_MIN = 300_000_000  # $300M
AVG_VOLUME_MIN = 100_000      # shares
DEBT_EQUITY_MAX = 2.0         # ratio (yfinance debtToEquity / 100)
MIN_FISCAL_YEARS = 2          # skip tickers with fewer years of EPS history

# --- Schedule ---
FULL_SCAN_DAY = 1        # day of month for monthly full scan
HOLDINGS_SCAN_DAY = "monday"  # weekday for weekly holdings scan

# --- Autonomy ---
# Resume a paused/ghost scan automatically when dashboard.py starts.
AUTO_RESUME_ON_BOOT = True
# Auto-start a full scan on boot if the last one is older than the cadence.
# Kept OFF until the server is proven stable 24/7 — flip to True to enable
# fully unattended scheduling.
AUTO_SCAN_IF_OVERDUE = False
FULL_SCAN_INTERVAL_DAYS = 30
