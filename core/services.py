"""
Read/write use-cases shared by the Flask dashboard and (Phase 2) the MCP server.

Every function returns JSON-ready plain dicts/lists. No Flask or MCP imports here.
All input validation lives here so both front doors enforce the same rules; bad input
raises ValidationError (NotFoundError for a symbol that does not exist).
"""

import math
import re

import config
from db import schema
from db.database_service import BROWSE_SORTS

from .runtime import get_db
from .serialize import holding_dict, stock_dict, watchlist_dict


class ValidationError(ValueError):
    """The caller sent something we refuse. Safe to show to the user as-is."""


class NotFoundError(ValidationError):
    """The caller named a symbol that is not in the ticker universe."""


SYMBOL_RE = re.compile(r"^[A-Z0-9.\-]{1,10}$")
NOTE_MAX = 200
QUERY_MAX = 50
LIMIT_MIN, LIMIT_MAX, LIMIT_DEFAULT = 1, 200, 100
SORT_DEFAULT = "peg"
FLAG_ALL = "ALL"


# ── Validation ────────────────────────────────────────────────────────────────

def _clean_symbol(symbol) -> str:
    if not isinstance(symbol, str) or not symbol.strip():
        raise ValidationError("symbol required")
    sym = symbol.strip().upper()
    if not SYMBOL_RE.match(sym):
        raise ValidationError(f"Invalid symbol {symbol.strip()[:20]!r}")
    return sym


def _require_ticker(symbol):
    """Validated symbol + its tickers row, or NotFoundError."""
    sym = _clean_symbol(symbol)
    row = get_db().get_ticker_by_symbol(sym)
    if row is None:
        raise NotFoundError(f"Unknown symbol '{sym}'")
    return sym, row


def _positive_number(value, name: str) -> float:
    if isinstance(value, bool):
        raise ValidationError(f"{name} must be a number")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{name} must be a number") from None
    if not math.isfinite(number):
        raise ValidationError(f"{name} must be a finite number")
    if number <= 0:
        raise ValidationError(f"{name} must be greater than 0")
    return number


def _int(value, name: str) -> int:
    if isinstance(value, bool):
        raise ValidationError(f"{name} must be an integer")
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{name} must be an integer") from None


def _clean_limit(limit) -> int:
    if limit is None or limit == "":
        return LIMIT_DEFAULT
    return min(max(_int(limit, "limit"), LIMIT_MIN), LIMIT_MAX)


def _clean_offset(offset) -> int:
    if offset is None or offset == "":
        return 0
    n = _int(offset, "offset")
    if n < 0:
        raise ValidationError("offset must be 0 or more")
    return n


def _clean_flag(flag) -> str:
    if flag is None or flag == "":
        return FLAG_ALL
    if not isinstance(flag, str) or flag.strip().upper() not in (*schema.FLAGS, FLAG_ALL):
        raise ValidationError(f"flag must be one of {', '.join((*schema.FLAGS, FLAG_ALL))}")
    return flag.strip().upper()


def _clean_sort(sort) -> str:
    if sort is None or sort == "":
        return SORT_DEFAULT
    if sort not in BROWSE_SORTS:
        raise ValidationError(f"sort must be one of {', '.join(BROWSE_SORTS)}")
    return sort


def _clean_query(q) -> str | None:
    if q is None:
        return None
    if not isinstance(q, str):
        raise ValidationError("q must be text")
    q = q.strip()
    if len(q) > QUERY_MAX:
        raise ValidationError(f"q must be at most {QUERY_MAX} characters")
    return q or None


def _clean_note(note) -> str | None:
    if note is None:
        return None
    if not isinstance(note, str):
        raise ValidationError("note must be text")
    note = note.strip()
    if len(note) > NOTE_MAX:
        raise ValidationError(f"note must be at most {NOTE_MAX} characters")
    return note or None


# ── Scan data ─────────────────────────────────────────────────────────────────

def scan_overview() -> dict:
    """Everything the Market Scan view shows: flagged stocks per cohort plus counts."""
    db = get_db()
    stats = db.get_scan_stats()
    history = db.get_scan_history()
    stats["last_scan"] = dict(history[0]) if history else None
    return {
        "buy":   [stock_dict(r) for r in db.get_flagged_tickers(schema.FLAG_BUY_CANDIDATE)],
        "trap":  [stock_dict(r) for r in db.get_flagged_tickers(schema.FLAG_TRAP_DEMOTED)],
        "watch": [stock_dict(r) for r in db.get_flagged_tickers(schema.FLAG_WATCHLIST)],
        "stats": stats,
    }


def scan_summary() -> dict:
    """Counts per flag plus the last *completed* scan (the data's freshness), without loading any rows."""
    db = get_db()
    summary = db.get_scan_stats()
    summary["last_completed"] = next(
        (dict(s) for s in db.get_scan_history() if s["status"] == schema.SCAN_COMPLETE), None)
    return summary


def browse(flag=None, q=None, sort=None, limit=None, offset=None) -> dict:
    flag   = _clean_flag(flag)
    q      = _clean_query(q)
    sort   = _clean_sort(sort)
    limit  = _clean_limit(limit)
    offset = _clean_offset(offset)
    db = get_db()
    rows  = db.browse_tickers(flag=flag, q=q, limit=limit, offset=offset, sort=sort)
    total = db.browse_ticker_count(flag=flag, q=q)
    return {"rows": [stock_dict(r, default_flag=schema.FLAG_PASS) for r in rows], "total": total}


def stock_detail(symbol) -> dict:
    sym = _clean_symbol(symbol)
    row = get_db().get_ticker_detail(sym)
    if row is None:
        raise NotFoundError(f"Unknown symbol '{sym}'")
    return stock_dict(row)


def criteria() -> dict:
    """The screening thresholds currently in config.py."""
    return {
        "peg_min":            config.PEG_MIN,
        "peg_max":            config.PEG_MAX,
        "revenue_growth_min": config.REVENUE_GROWTH_MIN,
        "market_cap_min":     config.MARKET_CAP_MIN,
        "avg_volume_min":     config.AVG_VOLUME_MIN,
        "debt_equity_max":    config.DEBT_EQUITY_MAX,
        "min_fiscal_years":   config.MIN_FISCAL_YEARS,
    }


# ── Watchlist ─────────────────────────────────────────────────────────────────

def watchlist() -> list[dict]:
    return [watchlist_dict(r) for r in get_db().get_watchlist_with_financials()]


def watchlist_add(symbol, note=None) -> dict:
    sym, _ = _require_ticker(symbol)
    get_db().add_to_watchlist(sym, _clean_note(note))
    return {"ok": True, "symbol": sym}


def watchlist_remove(symbol) -> dict:
    # Deliberately lenient (no format / universe check): older versions accepted any
    # string into the watchlist, and those entries must stay removable. The value only
    # ever reaches SQL as a bound parameter.
    if not isinstance(symbol, str) or not symbol.strip() or len(symbol) > 64:
        raise ValidationError("symbol required")
    sym = symbol.strip().upper()
    get_db().remove_from_watchlist(sym)
    return {"ok": True, "symbol": sym}


# ── Holdings ──────────────────────────────────────────────────────────────────

def holdings() -> list[dict]:
    return [holding_dict(r) for r in get_db().get_holdings_with_financials()]


def holding_add(symbol, shares, cost) -> dict:
    sym, _ = _require_ticker(symbol)
    shares = _positive_number(shares, "shares")
    cost   = _positive_number(cost, "avg_buy_price")
    return {"ok": True, "id": get_db().insert_holding(sym, shares, cost)}


def holding_delete(holding_id) -> dict:
    holding_id = _int(holding_id, "id")
    get_db().delete_holding(holding_id)
    return {"ok": True}


# ── Log and export ────────────────────────────────────────────────────────────

_LOG_RE = re.compile(r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})\s+(\w+)\s+(.+)$")
_LOG_LEVELS = {"INFO": "info", "WARNING": "warn", "ERROR": "err", "DEBUG": "info"}
_LOG_OK_WORDS = ("complete", "Done", "loaded", "Applied", "Resuming", "Starting")


def scan_log(n: int = 300) -> list[dict]:
    """Last n lines of data/scan.log, newest first."""
    path = config.BASE_DIR / "data" / "scan.log"
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    result = []
    for line in reversed(lines[-n:]):
        m = _LOG_RE.match(line.strip())
        if not m:
            continue
        ts, lvl, msg = m.groups()
        level = _LOG_LEVELS.get(lvl, "info")
        if level == "info" and any(kw in msg for kw in _LOG_OK_WORDS):
            level = "ok"
        result.append({"t": ts, "lvl": level, "msg": msg.strip()})
    return result


# Ordered (header, sqlite-column) pairs for the Market Scan CSV export.
# Pulls every field the scan query already fetches — not just what the UI shows.
EXPORT_COLUMNS = [
    ("symbol",            "ticker"),
    ("company",           "company_name"),
    ("sector",            "sector"),
    ("exchange",          "exchange"),
    ("flag",              "flag"),
    ("trap_flag",         "trap_flag"),
    ("trap_reason",       "trap_reason"),
    ("scan_date",         "scan_date"),
    ("peg",               "peg_ratio"),
    ("peg_forward",       "peg_ratio_forward"),
    ("pe",                "pe_ratio"),
    ("eps_ttm",           "eps_ttm"),
    ("eps_growth_yoy",    "eps_growth_yoy"),
    ("eps_growth_cagr",   "eps_growth_cagr"),
    ("eps_growth_avg",    "eps_growth_avg"),
    ("revenue_ttm",       "revenue_ttm"),
    ("revenue_growth_yoy","revenue_growth_yoy"),
    ("market_cap",        "market_cap"),
    ("avg_volume",        "avg_volume"),
    ("debt_equity",       "debt_equity"),
    ("free_cash_flow",    "free_cash_flow"),
    ("fcf_conversion",    "fcf_conversion"),
    ("net_debt_ebitda",   "net_debt_ebitda"),
    ("return_on_assets",  "return_on_assets"),
    ("pct_from_52w_high", "pct_from_52w_high"),
    ("gross_margins",     "gross_margins"),
    ("operating_margins", "operating_margins"),
    ("return_on_equity",  "return_on_equity"),
    ("flag_date",         "flag_date"),
    ("notes",             "notes"),
]
EXPORT_HEADERS = [header for header, _ in EXPORT_COLUMNS]


def export_rows() -> list[dict]:
    """Flagged stocks (buy, trap, watch) as dicts keyed by EXPORT_HEADERS, for CSV."""
    db = get_db()
    rows = (db.get_flagged_tickers(schema.FLAG_BUY_CANDIDATE)
            + db.get_flagged_tickers(schema.FLAG_TRAP_DEMOTED)
            + db.get_flagged_tickers(schema.FLAG_WATCHLIST))
    return [{header: r[col] for header, col in EXPORT_COLUMNS} for r in rows]
