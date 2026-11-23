import csv
import io
import os
from datetime import datetime, timezone

from flask import Flask, Response, jsonify, request, send_from_directory

import config
from core import scan_control, services
from core.runtime import get_db
from core.services import NotFoundError, ValidationError

app = Flask(__name__, static_folder=None)  # the UI is ui/dist/web, served by the routes below


# ── Pages ─────────────────────────────────────────────────────────────────────

# The dashboard UI is built by Vite (`npm run build` in ui/) and committed, so the server needs no Node.
# The build uses relative asset URLs, which all live under /assets/.
WEB_DIST = config.BASE_DIR / "ui" / "dist" / "web"


@app.route("/")
def index():
    if not (WEB_DIST / "index.html").is_file():
        return "The dashboard UI is not built. Run `npm run build` in ui/.", 503
    return send_from_directory(WEB_DIST, "index.html", max_age=0)


@app.route("/assets/<path:filename>")
def web_assets(filename):
    return send_from_directory(WEB_DIST / "assets", filename)


# ── API ───────────────────────────────────────────────────────────────────────
# Routes parse input, call core.services, and return JSON. No SQL, no row-shaping.

@app.before_request
def _require_screener_header():
    """B11: refuse state-changing /api calls that lack our custom header. A browser only sends a
    custom header after a CORS preflight, which this server never grants, so a form post or fetch
    from another site (e.g. a page open on the client PC) cannot reach /api/wipe and friends."""
    if (request.path.startswith("/api/")
            and request.method not in ("GET", "HEAD", "OPTIONS")
            and request.headers.get("X-Screener") != "1"):
        return jsonify({"error": "missing X-Screener header"}), 403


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


# ── Scan control ──────────────────────────────────────────────────────────────

def _control_response(result: dict):
    """ok -> 200; refusal -> 409 with `reason` (and `error`, which the old frontend reads)."""
    if result.get("ok"):
        return jsonify(result)
    return jsonify({**result, "error": result["reason"]}), 409


@app.route("/api/status")
def api_status():
    return jsonify(scan_control.status())


@app.route("/api/start", methods=["POST"])
def api_start():
    return _control_response(scan_control.start())


@app.route("/api/stop", methods=["POST"])
def api_stop():
    return _control_response(scan_control.stop())


@app.route("/api/scan-holdings", methods=["POST"])
def api_scan_holdings():
    return _control_response(scan_control.start_holdings())


@app.route("/api/reset-scan", methods=["POST"])
def api_reset_scan():
    return _control_response(scan_control.reset())


@app.route("/api/wipe", methods=["POST"])
def api_wipe():
    return _control_response(scan_control.wipe())


def _boot_recovery():
    """
    Self-heal on startup so the server 'just works' after a reboot or crash:
      - mark a ghost 'running' scan (runner no longer alive) as paused
      - resume a paused scan (AUTO_RESUME_ON_BOOT)
      - optionally kick off a full scan if the last one is overdue
        (AUTO_SCAN_IF_OVERDUE — off by default until the server is proven 24/7)

    A scan whose runner is still alive (it outlives a dashboard restart) is left alone.

    Guarded against Flask's reloader double-spawn via WERKZEUG_RUN_MAIN, though
    the app runs with reloader disabled anyway.
    """
    if os.environ.get("WERKZEUG_RUN_MAIN") == "false":
        return

    state = scan_control.status()

    if state["active"] and state["live"]:
        print(f"Boot recovery: scan {state['scan_id']} is still running.")
        return

    if state["active"] and state["status"] == "paused":
        # A ghost 'running' row reports as paused; stop() writes that down so the DB agrees.
        if get_db().get_active_scan()["status"] == "running":
            scan_control.stop()
            print(f"Boot recovery: scan {state['scan_id']} had no live runner; marked paused.")
        if config.AUTO_RESUME_ON_BOOT:
            print(f"Boot recovery: resuming paused scan {state['scan_id']}.")
            scan_control.start()
        return

    if config.AUTO_SCAN_IF_OVERDUE and not state["active"]:
        last = state["last"]
        overdue = True
        if last and last["completed_at"]:
            try:
                completed = datetime.fromisoformat(last["completed_at"])
                overdue = (datetime.now(timezone.utc) - completed).days >= config.FULL_SCAN_INTERVAL_DAYS
            except ValueError:
                overdue = True
        if overdue:
            print("Boot recovery: last full scan is overdue — starting a new one.")
            scan_control.start()


def build_asgi_app():
    """Flask at / and the MCP server at /mcp, on one port.

    The MCP routes are spliced in at the top level (path "/mcp" exactly) rather than via
    Mount("/mcp"): a Mount only answers "/mcp/" and sends bare "/mcp" to Flask, which 404s
    (proven in the Phase 0 spike). The Flask mount stays last so it catches everything else.
    """
    from a2wsgi import WSGIMiddleware
    from starlette.applications import Starlette
    from starlette.routing import Mount

    from mcp_server import mcp

    mcp_app = mcp.http_app(path="/mcp")
    return Starlette(
        routes=[*mcp_app.routes, Mount("/", app=WSGIMiddleware(app))],
        lifespan=mcp_app.lifespan,
    )


if __name__ == "__main__":
    import uvicorn

    get_db().initialize()
    _boot_recovery()
    print("Dashboard running at http://localhost:5000  (MCP server at /mcp)")
    uvicorn.run(build_asgi_app(), host="0.0.0.0", port=5000)
