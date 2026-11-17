-- Migration 005 — latest_financials view, scan heartbeat, stored EPS history
--
-- heartbeat_at lets the dashboard tell a live scan from a ghost 'running' row.
-- eps_history is a JSON array of annual diluted EPS, newest first, null for missing
-- years, so growth can be re-derived later without a rescan.
--
-- The view is created AFTER the ALTERs: SQLite expands f.* when a view is created,
-- so a column added to financials later is not in the view until it is recreated.

ALTER TABLE scan_state ADD COLUMN heartbeat_at TEXT;
ALTER TABLE financials ADD COLUMN eps_history TEXT;

CREATE VIEW latest_financials AS
SELECT f.*
FROM financials f
WHERE f.scan_date = (
    SELECT MAX(scan_date) FROM financials WHERE ticker_id = f.ticker_id
);
