import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from . import schema

log = logging.getLogger(__name__)


class DatabaseService:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self):
        """Run all pending migrations in order, skipping already-applied ones."""
        conn = sqlite3.connect(self.db_path)
        try:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    name       TEXT PRIMARY KEY,
                    applied_at TEXT NOT NULL
                );
            """)
            migrations_dir = Path(__file__).parent / "migrations"
            for path in sorted(migrations_dir.glob("*.sql")):
                already = conn.execute(
                    "SELECT 1 FROM schema_migrations WHERE name = ?", (path.name,)
                ).fetchone()
                if already:
                    continue
                conn.executescript(path.read_text(encoding="utf-8"))
                conn.execute(
                    "INSERT INTO schema_migrations (name, applied_at) VALUES (?, datetime('now'))",
                    (path.name,),
                )
                conn.commit()
                log.info("Applied migration %s", path.name)
        finally:
            conn.close()

    # ── Tickers ──────────────────────────────────────────────────────────────

    def upsert_tickers(self, tickers: list[dict]) -> int:
        """Insert or update a list of ticker dicts. Returns number of changes."""
        sql = """
            INSERT INTO tickers (ticker, company_name, exchange, sector, industry, last_updated)
            VALUES (:ticker, :company_name, :exchange, :sector, :industry, :last_updated)
            ON CONFLICT(ticker) DO UPDATE SET
                company_name = excluded.company_name,
                exchange     = excluded.exchange,
                sector       = excluded.sector,
                industry     = excluded.industry,
                last_updated = excluded.last_updated
        """
        with self._conn() as conn:
            conn.executemany(sql, tickers)
            return conn.total_changes

    def get_all_tickers(self) -> list[sqlite3.Row]:
        with self._conn() as conn:
            return conn.execute("SELECT * FROM tickers ORDER BY id").fetchall()

    def get_ticker_by_symbol(self, symbol: str) -> sqlite3.Row | None:
        with self._conn() as conn:
            return conn.execute(
                "SELECT * FROM tickers WHERE ticker = ?", (symbol,)
            ).fetchone()

    def get_ticker_count(self) -> int:
        with self._conn() as conn:
            return conn.execute("SELECT COUNT(*) FROM tickers").fetchone()[0]

    def get_tickers_from_position(self, after_id: int = 0) -> list[sqlite3.Row]:
        """Return all tickers with id > after_id, ordered by id. Used for scan resume."""
        with self._conn() as conn:
            return conn.execute(
                "SELECT * FROM tickers WHERE id > ? ORDER BY id", (after_id,)
            ).fetchall()

    # ── Financials ───────────────────────────────────────────────────────────

    def insert_financials(self, ticker_id: int, data: dict) -> int:
        """
        Insert a financials row. data keys must match column names.
        Returns the new row id.
        """
        data["ticker_id"] = ticker_id
        cols = ", ".join(data.keys())
        placeholders = ", ".join(f":{k}" for k in data.keys())
        sql = f"""
            INSERT OR IGNORE INTO financials ({cols})
            VALUES ({placeholders})
        """
        with self._conn() as conn:
            cur = conn.execute(sql, data)
            # rowcount is the reliable "did it insert?" signal — lastrowid after an
            # ignored insert is not guaranteed to be 0. Return 0 when the row was a
            # UNIQUE(ticker_id, scan_date) conflict (already scanned today).
            return cur.lastrowid if cur.rowcount > 0 else 0

    def get_latest_financials(self, ticker_id: int) -> sqlite3.Row | None:
        with self._conn() as conn:
            return conn.execute(
                "SELECT * FROM financials WHERE ticker_id = ? ORDER BY scan_date DESC LIMIT 1",
                (ticker_id,),
            ).fetchone()

    def get_tickers_with_latest_financials(self) -> list[sqlite3.Row]:
        """
        Returns one row per ticker that has financials, joined with its most
        recent financials row. ticker_id is the tickers.id column.
        Tickers with no financials (FLAG_ERROR set by scanner) are excluded.
        """
        sql = """
            SELECT
                t.id    AS ticker_id,
                t.ticker, t.company_name, t.exchange, t.sector, t.industry,
                f.scan_date, f.pe_ratio, f.eps_ttm,
                f.eps_growth_yoy, f.eps_growth_cagr, f.eps_growth_avg,
                f.peg_ratio, f.peg_ratio_forward,
                f.revenue_ttm, f.revenue_growth_yoy,
                f.debt_equity, f.free_cash_flow,
                f.market_cap, f.avg_volume,
                f.gross_margins, f.operating_margins, f.return_on_equity,
                f.fcf_conversion, f.net_debt_ebitda, f.return_on_assets, f.pct_from_52w_high,
                f.trap_flag, f.trap_reason
            FROM tickers t
            JOIN financials f ON f.ticker_id = t.id
            JOIN (
                SELECT ticker_id, MAX(scan_date) AS max_date
                FROM financials
                GROUP BY ticker_id
            ) latest ON f.ticker_id = latest.ticker_id
                    AND f.scan_date  = latest.max_date
            ORDER BY t.ticker
        """
        with self._conn() as conn:
            return conn.execute(sql).fetchall()

    # ── Flags ────────────────────────────────────────────────────────────────

    def upsert_flag(self, ticker_id: int, flag: str, notes: str | None = None):
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        sql = """
            INSERT INTO flags (ticker_id, flag, flag_date, notes)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(ticker_id) DO UPDATE SET
                flag      = excluded.flag,
                flag_date = excluded.flag_date,
                notes     = excluded.notes
        """
        with self._conn() as conn:
            conn.execute(sql, (ticker_id, flag, today, notes))

    def get_flags_by_type(self, flag: str) -> list[sqlite3.Row]:
        with self._conn() as conn:
            return conn.execute(
                "SELECT * FROM flags WHERE flag = ? ORDER BY flag_date DESC", (flag,)
            ).fetchall()

    # ── Scan state ───────────────────────────────────────────────────────────

    def create_scan(self, scan_id: str, total_tickers: int) -> int:
        now = datetime.now(timezone.utc).isoformat()
        sql = """
            INSERT INTO scan_state (scan_id, status, total_tickers, started_at)
            VALUES (?, ?, ?, ?)
        """
        with self._conn() as conn:
            cur = conn.execute(sql, (scan_id, schema.SCAN_RUNNING, total_tickers, now))
            return cur.lastrowid

    def get_active_scan(self) -> sqlite3.Row | None:
        with self._conn() as conn:
            return conn.execute(
                "SELECT * FROM scan_state WHERE status IN ('running', 'paused') ORDER BY started_at DESC LIMIT 1"
            ).fetchone()

    def update_scan_progress(self, scan_id: str, processed: int, last_ticker_id: int):
        with self._conn() as conn:
            conn.execute(
                "UPDATE scan_state SET processed_tickers = ?, last_ticker_id = ? WHERE scan_id = ?",
                (processed, last_ticker_id, scan_id),
            )

    def request_stop(self, scan_id: str):
        with self._conn() as conn:
            conn.execute(
                "UPDATE scan_state SET stop_requested = 1 WHERE scan_id = ?", (scan_id,)
            )

    def is_stop_requested(self, scan_id: str) -> bool:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT stop_requested FROM scan_state WHERE scan_id = ?", (scan_id,)
            ).fetchone()
            return bool(row["stop_requested"]) if row else False

    def pause_scan(self, scan_id: str):
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            conn.execute(
                "UPDATE scan_state SET status = ?, paused_at = ?, stop_requested = 0 WHERE scan_id = ?",
                (schema.SCAN_PAUSED, now, scan_id),
            )

    def complete_scan(self, scan_id: str):
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            conn.execute(
                "UPDATE scan_state SET status = ?, completed_at = ? WHERE scan_id = ?",
                (schema.SCAN_COMPLETE, now, scan_id),
            )

    def mark_running_as_paused(self) -> int:
        """
        Flip any scan stuck in 'running' to 'paused' so it can be resumed.

        A 'running' row with no live process is a ghost — left behind when the
        batch_runner window is killed. There is never a legitimately-running scan
        at dashboard boot or when the user presses Start, so treating 'running' as
        a resumable 'paused' is safe and loses no progress. Returns rows changed.
        """
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE scan_state SET status = ?, paused_at = ?, stop_requested = 0 WHERE status = 'running'",
                (schema.SCAN_PAUSED, now),
            )
            return cur.rowcount

    def force_complete_active_scan(self):
        """Mark any stuck running/paused scan as completed without touching scan data."""
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            conn.execute(
                "UPDATE scan_state SET status = ?, completed_at = ? WHERE status IN ('running', 'paused')",
                (schema.SCAN_COMPLETE, now),
            )

    def get_scan_history(self) -> list[sqlite3.Row]:
        with self._conn() as conn:
            return conn.execute(
                "SELECT * FROM scan_state ORDER BY started_at DESC"
            ).fetchall()

    def update_ticker_metadata(self, ticker_id: int, sector: str | None, industry: str | None):
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with self._conn() as conn:
            conn.execute(
                "UPDATE tickers SET sector = ?, industry = ?, last_updated = ? WHERE id = ?",
                (sector, industry, today, ticker_id),
            )

    # ── Watchlist ────────────────────────────────────────────────────────────

    def add_to_watchlist(self, ticker: str, note: str | None = None):
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with self._conn() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO watchlist (ticker, note, added_date) VALUES (?, ?, ?)",
                (ticker.upper(), note, today),
            )

    def remove_from_watchlist(self, ticker: str):
        with self._conn() as conn:
            conn.execute("DELETE FROM watchlist WHERE ticker = ?", (ticker.upper(),))

    def get_watchlist_with_financials(self) -> list[sqlite3.Row]:
        sql = """
            SELECT
                w.id, w.ticker, w.note, w.added_date,
                t.company_name, t.sector, t.exchange,
                f.pe_ratio, f.eps_ttm, f.eps_growth_yoy, f.eps_growth_cagr,
                f.peg_ratio, f.revenue_growth_yoy, f.market_cap,
                f.debt_equity, f.avg_volume,
                fl.flag
            FROM watchlist w
            LEFT JOIN tickers t ON t.ticker = w.ticker
            LEFT JOIN (
                SELECT ticker_id, MAX(scan_date) AS max_date
                FROM financials GROUP BY ticker_id
            ) latest ON latest.ticker_id = t.id
            LEFT JOIN financials f ON f.ticker_id = t.id
                                   AND f.scan_date = latest.max_date
            LEFT JOIN flags fl ON fl.ticker_id = t.id
            ORDER BY w.added_date DESC
        """
        with self._conn() as conn:
            return conn.execute(sql).fetchall()

    # ── Holdings ─────────────────────────────────────────────────────────────

    def insert_holding(self, ticker: str, shares: float, avg_buy_price: float) -> int:
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        ticker_row = self.get_ticker_by_symbol(ticker)
        ticker_id = ticker_row["id"] if ticker_row else None
        sql = """
            INSERT INTO holdings (ticker_id, ticker, shares, avg_buy_price, added_date)
            VALUES (?, ?, ?, ?, ?)
        """
        with self._conn() as conn:
            cur = conn.execute(sql, (ticker_id, ticker, shares, avg_buy_price, today))
            return cur.lastrowid

    def get_all_holdings(self) -> list[sqlite3.Row]:
        with self._conn() as conn:
            return conn.execute("SELECT * FROM holdings ORDER BY ticker").fetchall()

    def delete_holding(self, holding_id: int):
        with self._conn() as conn:
            conn.execute("DELETE FROM holdings WHERE id = ?", (holding_id,))

    # ── Dashboard queries ─────────────────────────────────────────────────────

    def get_ticker_by_id(self, ticker_id: int) -> sqlite3.Row | None:
        with self._conn() as conn:
            return conn.execute("SELECT * FROM tickers WHERE id = ?", (ticker_id,)).fetchone()

    def get_ticker_detail(self, symbol: str) -> sqlite3.Row | None:
        """
        Full latest-financials row for one symbol — every stored column, joined with
        its flag. Backs the detail drawer so it shows everything the DB has regardless
        of which list view the ticker was clicked from. LEFT JOINs so an unscanned
        ticker still returns its metadata (financial columns come back NULL).
        """
        sql = """
            SELECT
                t.id AS ticker_id, t.ticker, t.company_name, t.exchange, t.sector, t.industry,
                f.scan_date, f.pe_ratio, f.eps_ttm,
                f.eps_growth_yoy, f.eps_growth_cagr, f.eps_growth_avg,
                f.peg_ratio, f.peg_ratio_forward,
                f.revenue_ttm, f.revenue_growth_yoy,
                f.debt_equity, f.free_cash_flow, f.market_cap, f.avg_volume,
                f.gross_margins, f.operating_margins, f.return_on_equity,
                f.fcf_conversion, f.net_debt_ebitda, f.return_on_assets, f.pct_from_52w_high,
                f.trap_flag, f.trap_reason,
                fl.flag, fl.notes, fl.flag_date
            FROM tickers t
            LEFT JOIN (
                SELECT ticker_id, MAX(scan_date) AS max_date
                FROM financials GROUP BY ticker_id
            ) latest ON latest.ticker_id = t.id
            LEFT JOIN financials f ON f.ticker_id = t.id AND f.scan_date = latest.max_date
            LEFT JOIN flags fl ON fl.ticker_id = t.id
            WHERE t.ticker = ?
        """
        with self._conn() as conn:
            return conn.execute(sql, (symbol.upper(),)).fetchone()

    def get_flagged_tickers(self, flag: str) -> list[sqlite3.Row]:
        """Tickers with a given flag joined with their latest financials, sorted by PEG."""
        sql = """
            SELECT
                t.id AS ticker_id, t.ticker, t.company_name, t.exchange, t.sector,
                f.scan_date, f.pe_ratio, f.eps_ttm,
                f.eps_growth_yoy, f.eps_growth_cagr, f.eps_growth_avg,
                f.peg_ratio, f.peg_ratio_forward,
                f.revenue_ttm, f.revenue_growth_yoy,
                f.debt_equity, f.free_cash_flow, f.market_cap, f.avg_volume,
                f.gross_margins, f.operating_margins, f.return_on_equity,
                f.fcf_conversion, f.net_debt_ebitda, f.return_on_assets, f.pct_from_52w_high,
                f.trap_flag, f.trap_reason,
                fl.flag, fl.notes, fl.flag_date
            FROM tickers t
            JOIN flags fl ON fl.ticker_id = t.id AND fl.flag = ?
            JOIN financials f ON f.ticker_id = t.id
            JOIN (
                SELECT ticker_id, MAX(scan_date) AS max_date
                FROM financials GROUP BY ticker_id
            ) latest ON f.ticker_id = latest.ticker_id
                    AND f.scan_date  = latest.max_date
            ORDER BY
                CASE WHEN f.peg_ratio IS NULL THEN 1 ELSE 0 END,
                f.peg_ratio ASC
        """
        with self._conn() as conn:
            return conn.execute(sql, (flag,)).fetchall()

    def get_holdings_with_financials(self) -> list[sqlite3.Row]:
        sql = """
            SELECT
                h.id, h.ticker, h.shares, h.avg_buy_price, h.added_date,
                t.company_name, t.sector, t.exchange,
                f.pe_ratio, f.eps_ttm, f.eps_growth_yoy,
                f.peg_ratio, f.revenue_growth_yoy, f.market_cap,
                f.debt_equity, f.avg_volume,
                fl.flag
            FROM holdings h
            LEFT JOIN tickers t ON t.id = h.ticker_id
            LEFT JOIN (
                SELECT ticker_id, MAX(scan_date) AS max_date
                FROM financials GROUP BY ticker_id
            ) latest ON latest.ticker_id = h.ticker_id
            LEFT JOIN financials f ON f.ticker_id = h.ticker_id
                                   AND f.scan_date = latest.max_date
            LEFT JOIN flags fl ON fl.ticker_id = h.ticker_id
            ORDER BY h.ticker
        """
        with self._conn() as conn:
            return conn.execute(sql).fetchall()

    def _browse_where(self, flag: str | None, q: str | None):
        clauses, params = [], []
        if flag and flag != "ALL":
            clauses.append("fl.flag = ?")
            params.append(flag)
        if q and q.strip():
            like = f"%{q.strip()}%"
            clauses.append("(t.ticker LIKE ? OR t.company_name LIKE ? OR t.sector LIKE ?)")
            params.extend([like, like, like])
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        return where, params

    def browse_tickers(self, flag: str | None = None, q: str | None = None,
                       limit: int = 100, offset: int = 0) -> list[sqlite3.Row]:
        """Paginated scanned tickers with latest financials + flag. Server-side filtered."""
        base = """
            SELECT
                t.id AS ticker_id, t.ticker, t.company_name, t.exchange, t.sector,
                f.scan_date, f.pe_ratio, f.eps_ttm,
                f.eps_growth_yoy, f.eps_growth_cagr,
                f.peg_ratio, f.revenue_growth_yoy,
                f.debt_equity, f.market_cap, f.avg_volume,
                fl.flag, fl.notes
            FROM tickers t
            JOIN financials f ON f.ticker_id = t.id
            JOIN (
                SELECT ticker_id, MAX(scan_date) AS max_date
                FROM financials GROUP BY ticker_id
            ) latest ON f.ticker_id = latest.ticker_id
                     AND f.scan_date = latest.max_date
            LEFT JOIN flags fl ON fl.ticker_id = t.id
            {where}
            ORDER BY
                CASE WHEN f.peg_ratio IS NULL THEN 1 ELSE 0 END,
                f.peg_ratio ASC
            LIMIT ? OFFSET ?
        """
        where, params = self._browse_where(flag, q)
        params.extend([limit, offset])
        with self._conn() as conn:
            return conn.execute(base.format(where=where), params).fetchall()

    def browse_ticker_count(self, flag: str | None = None, q: str | None = None) -> int:
        """Count of all matching tickers (for pagination total)."""
        sql = """
            SELECT COUNT(*) FROM tickers t
            JOIN financials f ON f.ticker_id = t.id
            JOIN (
                SELECT ticker_id, MAX(scan_date) AS max_date
                FROM financials GROUP BY ticker_id
            ) latest ON f.ticker_id = latest.ticker_id
                     AND f.scan_date = latest.max_date
            LEFT JOIN flags fl ON fl.ticker_id = t.id
            {where}
        """
        where, params = self._browse_where(flag, q)
        with self._conn() as conn:
            return conn.execute(sql.format(where=where), params).fetchone()[0]

    def wipe_scan_data(self):
        """Delete all scan results (financials, flags, scan_state). Keeps tickers, watchlist, holdings."""
        with self._conn() as conn:
            conn.execute("DELETE FROM financials")
            conn.execute("DELETE FROM flags")
            conn.execute("DELETE FROM scan_state")

    def get_scan_stats(self) -> dict:
        with self._conn() as conn:
            buy     = conn.execute("SELECT COUNT(*) FROM flags WHERE flag = 'BUY_CANDIDATE'").fetchone()[0]
            trap    = conn.execute("SELECT COUNT(*) FROM flags WHERE flag = 'TRAP_DEMOTED'").fetchone()[0]
            watch   = conn.execute("SELECT COUNT(*) FROM flags WHERE flag = 'WATCHLIST'").fetchone()[0]
            error   = conn.execute("SELECT COUNT(*) FROM flags WHERE flag = 'ERROR'").fetchone()[0]
            scanned = conn.execute("SELECT COUNT(DISTINCT ticker_id) FROM financials").fetchone()[0]
            universe= conn.execute("SELECT COUNT(*) FROM tickers").fetchone()[0]
        return {"buy": buy, "trap": trap, "watch": watch, "error": error, "scanned": scanned, "universe": universe}
