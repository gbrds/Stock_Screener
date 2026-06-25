-- Migration 004 — trap-detection veto + Stage-1 earnings-quality columns
--
-- trap_flag / trap_reason record the value-trap veto (see screener.compute_trap)
-- so demoted names stay queryable for the BUY_CANDIDATE vs TRAP_DEMOTED backtest.
-- The four quality metrics are all cheap info-dict reads captured in the same pass.

ALTER TABLE financials ADD COLUMN trap_flag         INTEGER;
ALTER TABLE financials ADD COLUMN trap_reason       TEXT;
ALTER TABLE financials ADD COLUMN fcf_conversion    REAL;
ALTER TABLE financials ADD COLUMN net_debt_ebitda   REAL;
ALTER TABLE financials ADD COLUMN return_on_assets  REAL;
ALTER TABLE financials ADD COLUMN pct_from_52w_high REAL;
