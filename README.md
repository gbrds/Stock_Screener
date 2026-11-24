# Stock Screener

A personal screener for US-listed equities. It scans the market with yfinance, computes a PEG ratio
(trailing P/E ÷ multi-year EPS CAGR × 100) plus a few quality checks, and flags each ticker:
`BUY_CANDIDATE`, `TRAP_DEMOTED` (passed the screen but recent earnings are rolling over),
`WATCHLIST` (near miss), `PASS`, `ERROR`. Data is as old as the last scan. It is a screen, not advice.

One Python process serves two front doors on port 5000, both on top of the same service layer
(`core/services.py`) and SQLite database (`data/screener.db`):

- **Web dashboard** at `http://<server-ip>:5000/`
- **MCP server** at `http://<server-ip>:5000/mcp` (no trailing slash), with an interactive MCP App for Claude Desktop

`PLAN.md` is the design and history; read it before larger changes.

## Run it

```
python -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
venv\Scripts\python.exe dashboard.py
```

The database and migrations are created on first start. Scans are started from the dashboard (Scan Status)
or from Claude (`start_scan`); a scan runs in its own console window (`batch_runner.py`), survives a
dashboard restart, and can be stopped and resumed. `python batch_runner.py --status` prints the scan state.

The built UI is committed (`ui/dist/`), so the server needs only Python, no Node.

To try the UI without real data, seed a throwaway database (the seed script refuses to touch `data/screener.db`):

```
$env:SCREENER_DB_PATH = "C:\temp\demo.db"
venv\Scripts\python.exe tools\seed_demo.py
venv\Scripts\python.exe dashboard.py
```

## Connect Claude Desktop

Claude Desktop reaches the server through `mcp-remote`. In Settings → Developer → Edit Config add:

```json
{ "mcpServers": { "screener": {
    "command": "cmd",
    "args": ["/c", "npx", "-y", "mcp-remote@0.16.6", "http://<server-ip>:5000/mcp", "--allow-http"] } } }
```

`--allow-http` is required for any non-localhost `http://` address. Fully quit and restart Claude Desktop
afterwards; it caches the tool list and the app UI, so restart it again after any UI rebuild or deploy.

Tools: `screen_stocks`, `get_stock`, `get_holdings`, `get_watchlist`, `add_to_watchlist`,
`remove_from_watchlist`, `get_scan_status`, `start_scan`, `stop_scan`, `get_screening_criteria`.
Holdings edits, wipe, reset and CSV export are deliberately dashboard-only.

## Build the UI

Needs Node (developed on 24). From `ui/`:

```
npm install
npm run typecheck
npm run build        # build:app -> dist/mcp-app.html, build:web -> dist/web/
```

Commit the rebuilt `ui/dist/`; the server deploys by `git pull` and restart.

## Tests

```
venv\Scripts\python.exe -m pip install -r requirements-dev.txt
venv\Scripts\python.exe -m pytest -q
```

Tests use a temporary database (`tests/conftest.py` forces `SCREENER_DB_PATH`), never `data/screener.db`.

## Layout

```
dashboard.py     Flask app + ASGI wiring (Flask at /, MCP at /mcp), boot recovery
mcp_server.py    FastMCP tools and the MCP App resource
core/            services (all use-cases and validation), serialize, scan_control
db/              DatabaseService and SQL migrations
scanner.py screener.py batch_runner.py ticker_fetcher.py config.py
ui/              Vite + React 19 + TypeScript: src/web (dashboard), src/mcp-app, src/shared
tools/           seed_demo.py
tests/           pytest
```
