import csv
import io
import os
import subprocess
import sys
from datetime import datetime, timezone

from flask import Flask, Response, jsonify, render_template, request

import config
from core import services
from core.runtime import get_db
from core.services import NotFoundError, ValidationError

app = Flask(__name__)


# ── Pages ─────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


# ── API ───────────────────────────────────────────────────────────────────────
# Routes parse input, call core.services, and return JSON. No SQL, no row-shaping.

@app.errorhandler(NotFoundError)
def _not_found(e):
    return jsonify({"error": str(e)}), 404


@app.errorhandler(ValidationError)
def _bad_request(e):
    return jsonify({"error": str(e)}), 400


def _json_body() -> dict:
    body = request.get_json(force=True, silent=True)
    return body if isinstance(body, dict) else {}


@app.route("/api/scan")
def api_scan():
    return jsonify(services.scan_overview())


@app.route("/api/scan/export.csv")
def api_scan_export():
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=services.EXPORT_HEADERS)
    writer.writeheader()
    writer.writerows(services.export_rows())

    filename = f"market-scan-{datetime.now().strftime('%Y-%m-%d')}.csv"
    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.route("/api/watchlist")
def api_watchlist():
    return jsonify(services.watchlist())


@app.route("/api/watchlist", methods=["POST"])
def api_watchlist_add():
    body = _json_body()
    return jsonify(services.watchlist_add(body.get("ticker"), body.get("note")))


@app.route("/api/watchlist/<ticker>", methods=["DELETE"])
def api_watchlist_remove(ticker):
    return jsonify(services.watchlist_remove(ticker))


@app.route("/api/holdings")
def api_holdings():
    return jsonify(services.holdings())


@app.route("/api/holdings", methods=["POST"])
def api_holdings_add():
    body = _json_body()
    return jsonify(services.holding_add(body.get("ticker"), body.get("shares"), body.get("avg_buy_price")))


@app.route("/api/holdings/<int:holding_id>", methods=["DELETE"])
def api_holdings_delete(holding_id):
    return jsonify(services.holding_delete(holding_id))


@app.route("/api/ticker/<sym>")
def api_ticker_detail(sym):
    return jsonify(services.stock_detail(sym))


@app.route("/api/browse")
def api_browse():
    args = request.args
    return jsonify(services.browse(
        flag=args.get("flag"), q=args.get("q"), sort=args.get("sort"),
        limit=args.get("limit"), offset=args.get("offset"),
    ))


@app.route("/api/log")
def api_log():
    return jsonify(services.scan_log())


# ── Scan control (moves to core/scan_control.py in step 1.4) ─────────────────

@app.route("/api/status")
def api_status():
    db = get_db()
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
    db = get_db()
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
    db = get_db()
    # A leftover 'running' row is a ghost (killed cmd window) — convert it to
    # 'paused' so batch_runner resumes from where it stopped instead of being
    # silently rejected. No data is lost.
    db.mark_running_as_paused()
    _spawn_batch_runner()
    return jsonify({"ok": True})


@app.route("/api/scan-holdings", methods=["POST"])
def api_scan_holdings():
    db = get_db()
    active = db.get_active_scan()
    if active and active["status"] == "running":
        return jsonify({"error": "A full scan is running — try again after it finishes"}), 400
    _spawn_batch_runner("--holdings")
    return jsonify({"ok": True})


@app.route("/api/reset-scan", methods=["POST"])
def api_reset_scan():
    db = get_db()
    db.force_complete_active_scan()
    return jsonify({"ok": True})


@app.route("/api/wipe", methods=["POST"])
def api_wipe():
    db = get_db()
    active = db.get_active_scan()
    if active and active["status"] == "running":
        return jsonify({"error": "Cannot wipe while a scan is running"}), 400
    db.wipe_scan_data()
    return jsonify({"ok": True})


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

    db = get_db()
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
    get_db().initialize()
    _boot_recovery()
    print("Dashboard running at http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=False)
