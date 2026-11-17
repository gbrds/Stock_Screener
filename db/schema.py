# Table name constants
TICKERS    = "tickers"
FINANCIALS = "financials"
FLAGS      = "flags"
HOLDINGS   = "holdings"
SCAN_STATE = "scan_state"

# Flag values
FLAG_BUY_CANDIDATE = "BUY_CANDIDATE"
FLAG_TRAP_DEMOTED  = "TRAP_DEMOTED"   # would be BUY but failed the trap veto
FLAG_WATCHLIST     = "WATCHLIST"
FLAG_PASS          = "PASS"
FLAG_ERROR         = "ERROR"
FLAGS = (FLAG_BUY_CANDIDATE, FLAG_TRAP_DEMOTED, FLAG_WATCHLIST, FLAG_PASS, FLAG_ERROR)

# Scan status values
SCAN_RUNNING  = "running"
SCAN_PAUSED   = "paused"
SCAN_COMPLETE = "complete"
