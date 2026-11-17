"""Row -> dict. The single place a database row becomes the JSON shape the UI reads."""

import json

from db import schema

SIGNAL_BY_FLAG = {
    schema.FLAG_BUY_CANDIDATE: "buy",
    schema.FLAG_TRAP_DEMOTED:  "trap",
    schema.FLAG_WATCHLIST:     "watch",
}

# output key -> database column. Any column a given query did not select comes back as None.
_NUMERIC_FIELDS = {
    "peg":       "peg_ratio",
    "peg_fwd":   "peg_ratio_forward",
    "pe":        "pe_ratio",
    "eps_ttm":   "eps_ttm",
    "eps_yoy":   "eps_growth_yoy",
    "eps_cagr":  "eps_growth_cagr",
    "eps_avg":   "eps_growth_avg",
    "rev_yoy":   "revenue_growth_yoy",
    "rev_ttm":   "revenue_ttm",
    "fcf_conv":  "fcf_conversion",
    "roe":       "return_on_equity",
    "roa":       "return_on_assets",
    "gross_m":   "gross_margins",
    "op_m":      "operating_margins",
    "fcf":       "free_cash_flow",
    "nd_ebitda": "net_debt_ebitda",
    "de":        "debt_equity",
    "from_high": "pct_from_52w_high",
    "mcap":      "market_cap",
    "volume":    "avg_volume",
    "trap_flag": "trap_flag",
}

STOCK_KEYS = (
    "sym", "name", "sector", "industry", "exchange", "flag", "signal", "notes",
    "flag_date", "scan_date", *_NUMERIC_FIELDS, "eps_history", "trap_reason",
)


def signal_for(flag: str | None) -> str:
    return SIGNAL_BY_FLAG.get(flag, "none")


def _get(row, column):
    return row[column] if column in row.keys() else None


def _eps_history(raw):
    if not raw:
        return None
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return None
    return value if isinstance(value, list) else None


def stock_dict(row, default_flag: str | None = None) -> dict:
    """Every stock field the UI or MCP can ask for. `default_flag` is used when the
    ticker has no flag row (e.g. "UNSCANNED" for the watchlist)."""
    flag = _get(row, "flag") or default_flag
    out = {
        "sym":       row["ticker"],
        "name":      _get(row, "company_name") or row["ticker"],
        "sector":    _get(row, "sector") or "—",
        "industry":  _get(row, "industry") or "—",
        "exchange":  _get(row, "exchange") or "—",
        "flag":      flag,
        "signal":    signal_for(flag),
        "notes":     _get(row, "notes"),
        "flag_date": _get(row, "flag_date"),
        "scan_date": _get(row, "scan_date"),
    }
    for key, column in _NUMERIC_FIELDS.items():
        out[key] = _get(row, column)
    out["eps_history"] = _eps_history(_get(row, "eps_history"))
    out["trap_reason"] = _get(row, "trap_reason")
    return out


def holding_dict(row) -> dict:
    out = stock_dict(row)
    out.update({
        "id":     row["id"],
        "shares": row["shares"],
        "cost":   row["avg_buy_price"],
        "status": out["signal"],   # the old frontend reads `status`
    })
    return out


def watchlist_dict(row) -> dict:
    out = stock_dict(row, default_flag="UNSCANNED")
    out.update({"note": row["note"], "added_date": row["added_date"]})
    return out
