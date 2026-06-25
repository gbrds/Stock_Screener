import csv
import io
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

from flask import Flask, Response, jsonify, render_template, request

import config
from db import DatabaseService
from db.schema import FLAG_BUY_CANDIDATE, FLAG_TRAP_DEMOTED, FLAG_WATCHLIST

app = Flask(__name__)
db  = DatabaseService(config.DB_PATH)

LOG_RE = re.compile(r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})\s+(\w+)\s+(.+)$")


# ── Pages ─────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


# ── API ───────────────────────────────────────────────────────────────────────

@app.route("/api/scan")
def api_scan():
    buy   = [_ticker_row(r) for r in db.get_flagged_tickers(FLAG_BUY_CANDIDATE)]
    trap  = [_ticker_row(r) for r in db.get_flagged_tickers(FLAG_TRAP_DEMOTED)]
    watch = [_ticker_row(r) for r in db.get_flagged_tickers(FLAG_WATCHLIST)]
    stats = db.get_scan_stats()
    history = db.get_scan_history()
    stats["last_scan"] = dict(history[0]) if history else None
    return jsonify({"buy": buy, "trap": trap, "watch": watch, "stats": stats})


# Ordered (header, sqlite-column) pairs for the Market Scan CSV export.
# Pulls every field the scan query already fetches — not just what the UI shows.
_SCAN_EXPORT_COLUMNS = [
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


@app.route("/api/scan/export.csv")
def api_scan_export():
    rows = (db.get_flagged_tickers(FLAG_BUY_CANDIDATE)
            + db.get_flagged_tickers(FLAG_TRAP_DEMOTED)
            + db.get_flagged_tickers(FLAG_WATCHLIST))
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([header for header, _ in _SCAN_EXPORT_COLUMNS])
    for r in rows:
        writer.writerow([r[col] for _, col in _SCAN_EXPORT_COLUMNS])

    filename = f"market-scan-{datetime.now().strftime('%Y-%m-%d')}.csv"
    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.route("/api/watchlist")
def api_watchlist():
    return jsonify([_watchlist_row(r) for r in db.get_watchlist_with_financials()])


@app.route("/api/watchlist", methods=["POST"])
def api_watchlist_add():
    body   = request.get_json(force=True, silent=True) or {}
    ticker = (body.get("ticker") or "").strip().upper()
    note   = (body.get("note") or "").strip() or None
    if not ticker:
        return jsonify({"error": "ticker required"}), 400
    db.add_to_watchlist(ticker, note)
    return jsonify({"ok": True})


@app.route("/api/watchlist/<ticker>", methods=["DELETE"])
def api_watchlist_remove(ticker):
    db.remove_from_watchlist(ticker)
    return jsonify({"ok": True})


@app.route("/api/holdings")
def api_holdings():
    return jsonify([_holding_row(r) for r in db.get_holdings_with_financials()])


@app.route("/api/status")
def api_status():
    active = db.get_active_scan()
    if not active:
        history = db.get_scan_history()
        last = dict(history[0]) if history else None
        return jsonify({"active": False, "last": last})

    total     = active["total_tickers"] or 0
    processed = active["processed_tickers"] or 0
    pct       = round(100 * processed / total, 1) if total else 0

    cur = None
    if active["last_ticker_id"]:
        row = db.get_ticker_by_id(active["last_ticker_id"])
        cur = row["ticker"] if row else None

    return jsonify({
        "active":         True,
        "scan_id":        active["scan_id"],
        "status":         active["status"],
        "processed":      processed,
        "total":          total,
        "pct":            pct,
        "stop_requested": bool(active["stop_requested"]),
        "started_at":     active["started_at"],
        "paused_at":      active["paused_at"],
        "cur":            cur,
    })


@app.route("/api/stop", methods=["POST"])
def api_stop():
    active = db.get_active_scan()
    if not active:
        # batch_runner may not have written DB state yet — check recent history
        history = db.get_scan_history()
        if history and dict(history[0])["status"] == "running":
            active = history[0]
    if not active:
        return jsonify({"error": "No running scan found"}), 400
    db.request_stop(active["scan_id"])
    return jsonify({"ok": True, "scan_id": active["scan_id"]})


def _spawn_batch_runner(*extra_args):
    subprocess.Popen(
        [sys.executable, str(config.BASE_DIR / "batch_runner.py"), *extra_args],
        creationflags=subprocess.CREATE_NEW_CONSOLE,
        cwd=str(config.BASE_DIR),
    )


@app.route("/api/start", methods=["POST"])
def api_start():
    # A leftover 'running' row is a ghost (killed cmd window) — convert it to
    # 'paused' so batch_runner resumes from where it stopped instead of being
    # silently rejected. No data is lost.
    db.mark_running_as_paused()
    _spawn_batch_runner()
    return jsonify({"ok": True})


@app.route("/api/scan-holdings", methods=["POST"])
def api_scan_holdings():
    active = db.get_active_scan()
    if active and active["status"] == "running":
        return jsonify({"error": "A full scan is running — try again after it finishes"}), 400
    _spawn_batch_runner("--holdings")
    return jsonify({"ok": True})


@app.route("/api/reset-scan", methods=["POST"])
def api_reset_scan():
    db.force_complete_active_scan()
    return jsonify({"ok": True})


@app.route("/api/wipe", methods=["POST"])
def api_wipe():
    active = db.get_active_scan()
    if active and active["status"] == "running":
        return jsonify({"error": "Cannot wipe while a scan is running"}), 400
    db.wipe_scan_data()
    return jsonify({"ok": True})


@app.route("/api/holdings", methods=["POST"])
def api_holdings_add():
    body = request.get_json(force=True, silent=True) or {}
    ticker = (body.get("ticker") or "").strip().upper()
    shares = body.get("shares")
    cost   = body.get("avg_buy_price")
    if not ticker:
        return jsonify({"error": "ticker required"}), 400
    try:
        shares = float(shares)
        cost   = float(cost)
    except (TypeError, ValueError):
        return jsonify({"error": "shares and avg_buy_price must be numbers"}), 400
    row_id = db.insert_holding(ticker, shares, cost)
    return jsonify({"ok": True, "id": row_id})


@app.route("/api/holdings/<int:holding_id>", methods=["DELETE"])
def api_holdings_delete(holding_id):
    db.delete_holding(holding_id)
    return jsonify({"ok": True})


@app.route("/api/ticker/<sym>")
def api_ticker_detail(sym):
    r = db.get_ticker_detail(sym)
    if not r:
        return jsonify({"error": "not found"}), 404
    return jsonify(_detail_row(r))


@app.route("/api/browse")
def api_browse():
    flag   = request.args.get("flag") or None
    q      = request.args.get("q") or None
    limit  = min(max(int(request.args.get("limit", 100)), 1), 500)
    offset = max(int(request.args.get("offset", 0)), 0)
    rows   = db.browse_tickers(flag=flag, q=q, limit=limit, offset=offset)
    total  = db.browse_ticker_count(flag=flag, q=q)
    return jsonify({"rows": [_browse_row(r) for r in rows], "total": total})


@app.route("/api/log")
def api_log():
    return jsonify(_parse_log())


# ── Helpers ───────────────────────────────────────────────────────────────────

_SIGNAL_BY_FLAG = {
    FLAG_BUY_CANDIDATE: "buy",
    FLAG_TRAP_DEMOTED:  "trap",
    FLAG_WATCHLIST:     "watch",
}


def _ticker_row(r):
    return {
        "sym":      r["ticker"],
        "name":     r["company_name"] or r["ticker"],
        "sector":   r["sector"] or "—",
        "exchange": r["exchange"] or "—",
        "peg":      r["peg_ratio"],
        "pe":       r["pe_ratio"],
        "eps_yoy":  r["eps_growth_yoy"],
        "eps_cagr": r["eps_growth_cagr"],
        "rev_yoy":  r["revenue_growth_yoy"],
        "mcap":     r["market_cap"],
        "volume":   r["avg_volume"],
        "de":       r["debt_equity"],
        "signal":   _SIGNAL_BY_FLAG.get(r["flag"], "watch"),
        "trap_reason": r["trap_reason"],
        "fcf_conv":    r["fcf_conversion"],
        "nd_ebitda":   r["net_debt_ebitda"],
        "roa":         r["return_on_assets"],
        "from_high":   r["pct_from_52w_high"],
        "notes":    r["notes"],
        "scan_date":r["scan_date"],
    }


def _watchlist_row(r):
    flag   = r["flag"] or "UNSCANNED"
    signal = _SIGNAL_BY_FLAG.get(flag, "none")
    return {
        "sym":      r["ticker"],
        "name":     r["company_name"] or r["ticker"],
        "sector":   r["sector"] or "—",
        "exchange": r["exchange"] or "—",
        "peg":      r["peg_ratio"],
        "pe":       r["pe_ratio"],
        "eps_yoy":  r["eps_growth_yoy"],
        "rev_yoy":  r["revenue_growth_yoy"],
        "mcap":     r["market_cap"],
        "de":       r["debt_equity"],
        "flag":     flag,
        "signal":   signal,
        "note":     r["note"],
        "added_date": r["added_date"],
    }


def _holding_row(r):
    flag   = r["flag"]
    status = "buy" if flag == FLAG_BUY_CANDIDATE else ("watch" if flag == FLAG_WATCHLIST else "none")
    return {
        "id":      r["id"],
        "sym":     r["ticker"],
        "name":    r["company_name"] or r["ticker"],
        "sector":  r["sector"] or "—",
        "shares":  r["shares"],
        "cost":    r["avg_buy_price"],
        "peg":     r["peg_ratio"],
        "pe":      r["pe_ratio"],
        "eps_ttm": r["eps_ttm"],
        "eps_yoy": r["eps_growth_yoy"],
        "rev_yoy": r["revenue_growth_yoy"],
        "de":      r["debt_equity"],
        "status":  status,
    }


def _browse_row(r):
    flag = r["flag"] or "PASS"
    signal = _SIGNAL_BY_FLAG.get(flag, "none")
    return {
        "sym":      r["ticker"],
        "name":     r["company_name"] or r["ticker"],
        "sector":   r["sector"] or "—",
        "exchange": r["exchange"] or "—",
        "peg":      r["peg_ratio"],
        "pe":       r["pe_ratio"],
        "eps_yoy":  r["eps_growth_yoy"],
        "eps_cagr": r["eps_growth_cagr"],
        "rev_yoy":  r["revenue_growth_yoy"],
        "mcap":     r["market_cap"],
        "volume":   r["avg_volume"],
        "de":       r["debt_equity"],
        "flag":     flag,
        "signal":   signal,
        "notes":    r["notes"],
        "scan_date":r["scan_date"],
    }


def _detail_row(r):
    """Every stored financial field for one ticker — flat dict, raw numbers; the
    frontend groups and formats. Backs the detail drawer."""
    return {
        "sym":       r["ticker"],
        "name":      r["company_name"] or r["ticker"],
        "sector":    r["sector"] or "—",
        "industry":  r["industry"] or "—",
        "exchange":  r["exchange"] or "—",
        "flag":      r["flag"],
        "signal":    _SIGNAL_BY_FLAG.get(r["flag"], "none"),
        "notes":     r["notes"],
        "flag_date": r["flag_date"],
        "scan_date": r["scan_date"],
        # valuation
        "peg":       r["peg_ratio"],
        "peg_fwd":   r["peg_ratio_forward"],
        "pe":        r["pe_ratio"],
        # growth
        "eps_ttm":   r["eps_ttm"],
        "eps_yoy":   r["eps_growth_yoy"],
        "eps_cagr":  r["eps_growth_cagr"],
        "eps_avg":   r["eps_growth_avg"],
        "rev_yoy":   r["revenue_growth_yoy"],
        "rev_ttm":   r["revenue_ttm"],
        # quality
        "fcf_conv":  r["fcf_conversion"],
        "roe":       r["return_on_equity"],
        "roa":       r["return_on_assets"],
        "gross_m":   r["gross_margins"],
        "op_m":      r["operating_margins"],
        "fcf":       r["free_cash_flow"],
        # risk
        "nd_ebitda": r["net_debt_ebitda"],
        "de":        r["debt_equity"],
        "from_high": r["pct_from_52w_high"],
        # meta
        "mcap":      r["market_cap"],
        "volume":    r["avg_volume"],
        # trap
        "trap_flag":   r["trap_flag"],
        "trap_reason": r["trap_reason"],
    }


def _parse_log(n: int = 300) -> list[dict]:
    path = config.BASE_DIR / "data" / "scan.log"
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    result = []
    for line in reversed(lines[-n:]):
        m = LOG_RE.match(line.strip())
        if not m:
            continue
        ts, lvl, msg = m.groups()
        level_map = {"INFO": "info", "WARNING": "warn", "ERROR": "err", "DEBUG": "info"}
        normalized = level_map.get(lvl, "info")
        if normalized == "info" and any(kw in msg for kw in ("complete", "Done", "loaded", "Applied", "Resuming", "Starting")):
            normalized = "ok"
        result.append({"t": ts, "lvl": normalized, "msg": msg.strip()})
    return result


def _boot_recovery():
    """
    Self-heal on startup so the server 'just works' after a reboot or crash:
      - convert any ghost 'running' scan to 'paused'
      - resume a paused scan (AUTO_RESUME_ON_BOOT)
      - optionally kick off a full scan if the last one is overdue
        (AUTO_SCAN_IF_OVERDUE — off by default until the server is proven 24/7)

    Guarded against Flask's reloader double-spawn via WERKZEUG_RUN_MAIN, though
    the app runs with reloader disabled anyway.
    """
    if os.environ.get("WERKZEUG_RUN_MAIN") == "false":
        return

    ghosts = db.mark_running_as_paused()
    if ghosts:
        print(f"Boot recovery: marked {ghosts} ghost scan(s) as paused.")

    active = db.get_active_scan()

    if config.AUTO_RESUME_ON_BOOT and active and active["status"] == "paused":
        print(f"Boot recovery: resuming paused scan {active['scan_id']}.")
        _spawn_batch_runner()
        return

    if config.AUTO_SCAN_IF_OVERDUE and not active:
        history = db.get_scan_history()
        last = history[0] if history else None
        overdue = True
        if last and last["completed_at"]:
            try:
                completed = datetime.fromisoformat(last["completed_at"])
                overdue = (datetime.now(timezone.utc) - completed).days >= config.FULL_SCAN_INTERVAL_DAYS
            except ValueError:
                overdue = True
        if overdue:
            print("Boot recovery: last full scan is overdue — starting a new one.")
            _spawn_batch_runner()


if __name__ == "__main__":
    db.initialize()
    _boot_recovery()
    print("Dashboard running at http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=False)
