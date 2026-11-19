"""
The screener as an MCP server (FastMCP). Mounted at /mcp by dashboard.py.

Tools are thin: they call core.services / core.scan_control, then render the result as
structured data plus a short text table. No SQL and no row-shaping here. The model reads
the text `content`; the structured copy is for the MCP App in ui/.
"""

from contextlib import contextmanager
from pathlib import Path
from typing import Annotated

from fastmcp import FastMCP
from fastmcp.apps import AppConfig
from fastmcp.exceptions import ToolError
from fastmcp.tools import ToolResult
from mcp.types import ToolAnnotations
from pydantic import Field

from core import scan_control, services
from db import schema

# ── Server instructions ───────────────────────────────────────────────────────

FLAG_MEANINGS = {
    schema.FLAG_BUY_CANDIDATE: "Passed every screen criterion and the trap check. The shortlist.",
    schema.FLAG_TRAP_DEMOTED:  "Passed the screen, but recent earnings are rolling over (latest-year EPS falling, or "
                               "forward earnings worse than trailing), so it was demoted from BUY_CANDIDATE.",
    schema.FLAG_WATCHLIST:     "PEG is in range but one or more secondary criteria failed (revenue growth, EPS CAGR, "
                               "market cap, volume, debt/equity); the notes say which.",
    schema.FLAG_PASS:          "PEG is outside the range or could not be computed. Not interesting.",
    schema.FLAG_ERROR:         "Could not be scanned (not an equity, no market cap, too little EPS history, or the "
                               "data fetch failed).",
}

INSTRUCTIONS = f"""\
A stock screener over the US-listed universe. It looks for growth at a reasonable price using PEG.

PEG = trailing P/E ÷ (multi-year EPS CAGR × 100). Lower is cheaper for the growth. The screen keeps names with PEG
between {services.criteria()['peg_min']} and {services.criteria()['peg_max']} that also clear the revenue, size, liquidity and debt criteria
(call get_screening_criteria for the exact numbers). "peg_fwd" is the same ratio using forward P/E.

Flags:
""" + "\n".join(f"- {flag}: {meaning}" for flag, meaning in FLAG_MEANINGS.items()) + """

Data is only as fresh as the last completed scan; every result includes that date. EPS CAGR and PEG are
computed from annual EPS, so they lag the latest quarter. Percent fields are fractions in the structured data
(0.12 = +12%).

This is a screen, not investment advice: it narrows a large universe to names worth researching, nothing more.
Scans are slow (hours for a full universe) and run in the background; start_scan only starts one.
Not available here by design: editing holdings, wiping data, CSV export. Those stay in the web dashboard.
"""

mcp = FastMCP("Stock Screener", instructions=INSTRUCTIONS)

READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)

# The MCP App: one single-file page (built by `npm run build:app` in ui/, committed) that renders the
# structured results of screen_stocks and get_stock inside Claude Desktop.
APP_URI = "ui://screener/app.html"
APP_FILE = Path(__file__).parent / "ui" / "dist" / "mcp-app.html"
APP_MISSING_HTML = ("<!doctype html><html><body style=\"font-family:system-ui;padding:16px\">"
                    "The screener UI has not been built. Run <code>npm run build:app</code> in <code>ui/</code>."
                    "</body></html>")


@mcp.resource(APP_URI)
def screener_app() -> str:
    """The interactive screener view. Read on every request, so a rebuild needs no server restart."""
    try:
        return APP_FILE.read_text(encoding="utf-8")
    except FileNotFoundError:
        return APP_MISSING_HTML


@contextmanager
def _plain_errors():
    """Services raise ValidationError/NotFoundError with a message safe to show; surface it as a tool error."""
    try:
        yield
    except services.ValidationError as e:
        raise ToolError(str(e)) from None


# ── Text rendering ────────────────────────────────────────────────────────────

def _ratio(n, d=2):
    return "—" if n is None else f"{n:.{d}f}"


def _pct(n):
    return "—" if n is None else f"{n:+.0%}"


def _mcap(n):
    if n is None:
        return "—"
    if n >= 1e12:
        return f"${n / 1e12:.2f}T"
    if n >= 1e9:
        return f"${n / 1e9:.1f}B"
    return f"${n / 1e6:.0f}M"


def _day(s):
    return s[:10] if s else "—"


def _table(headers, rows) -> str:
    """Pipe-separated text table (cheap for a model to read)."""
    return "\n".join([" | ".join(headers), *(" | ".join(str(c) for c in r) for r in rows)])


def _stock_rows(stocks):
    return [(s["sym"], s["name"][:28], s["flag"], _ratio(s["peg"]), _ratio(s["pe"], 1), _pct(s["eps_cagr"]),
             _pct(s["eps_yoy"]), _pct(s["rev_yoy"]), _mcap(s["mcap"]), _pct(s["from_high"])) for s in stocks]


STOCK_HEADERS = ("Symbol", "Name", "Flag", "PEG", "P/E", "EPS CAGR", "EPS YoY", "Rev YoY", "Mkt cap", "vs 52w high")


def _freshness(summary: dict) -> dict:
    last = summary["last_completed"]
    return {"last_completed_scan": last["completed_at"] if last else None,
            "data_as_of": _day(last["completed_at"]) if last else None}


def _as_of(summary: dict) -> str:
    day = _freshness(summary)["data_as_of"]
    return f"Data as of the last completed scan ({day})." if day else "No completed scan yet."


# ── Read tools ────────────────────────────────────────────────────────────────

@mcp.tool(annotations=READ_ONLY, app=AppConfig(resource_uri=APP_URI))
def screen_stocks(
    flag: Annotated[str, Field(description="One of BUY_CANDIDATE, TRAP_DEMOTED, WATCHLIST, PASS, ERROR, or ALL.")]
    = schema.FLAG_BUY_CANDIDATE,
    query: Annotated[str | None, Field(description="Optional text to match against ticker or company name (max 50 chars).")]
    = None,
    sort: Annotated[str, Field(description="peg or pe (lowest first); mcap, eps_cagr, rev_yoy, from_high (highest first).")]
    = services.SORT_DEFAULT,
    limit: Annotated[int, Field(description="Page size, 1-200.")] = 25,
    offset: Annotated[int, Field(description="Rows to skip, for paging.")] = 0,
) -> ToolResult:
    """List stocks from the latest scan, filtered by flag and optional search text.

    Defaults to the BUY_CANDIDATE shortlist sorted by lowest PEG. Missing values sort last.
    Returns the matching page plus the total match count and how old the data is.
    """
    with _plain_errors():
        page = services.browse(flag=flag, q=query, sort=sort, limit=limit, offset=offset)
        summary = services.scan_summary()
    stocks, total = page["rows"], page["total"]
    shown = f"{offset + 1}-{offset + len(stocks)}" if stocks else "0"
    head = f"{(flag or 'ALL').upper()}: {total} match(es), showing {shown}, sorted by {sort}. {_as_of(summary)}"
    text = head if not stocks else head + "\n" + _table(STOCK_HEADERS, _stock_rows(stocks))
    if not stocks and summary["scanned"] == 0:
        text += " Nothing has been scanned yet."
    return ToolResult(
        content=text,
        structured_content={"stocks": stocks, "total": total, "flag": (flag or "ALL").upper(), "sort": sort,
                            "query": query, "limit": limit, "offset": offset, **_freshness(summary)})


@mcp.tool(annotations=READ_ONLY, app=AppConfig(resource_uri=APP_URI))
def get_stock(symbol: Annotated[str, Field(description="Ticker symbol, e.g. AAPL.")]) -> ToolResult:
    """Every stored field for one ticker: flag and notes, valuation, growth, quality, risk, trap reason, EPS history."""
    with _plain_errors():
        s = services.stock_detail(symbol)
    hist = s["eps_history"]
    lines = [
        f"{s['sym']} — {s['name']} ({s['exchange']}; {s['sector']} / {s['industry']})",
        f"Flag: {s['flag'] or 'not scanned'}" + (f" (since {_day(s['flag_date'])})" if s["flag_date"] else ""),
        f"Notes: {s['notes']}" if s["notes"] else None,
        f"TRAP VETO: {s['trap_reason']}" if s["trap_reason"] else None,
        f"Valuation: PEG {_ratio(s['peg'])}, forward PEG {_ratio(s['peg_fwd'])}, P/E {_ratio(s['pe'], 1)}, "
        f"EPS TTM {_ratio(s['eps_ttm'])}",
        f"Growth: EPS CAGR {_pct(s['eps_cagr'])}, EPS YoY {_pct(s['eps_yoy'])}, EPS avg YoY {_pct(s['eps_avg'])}, "
        f"revenue YoY {_pct(s['rev_yoy'])}, revenue TTM {_mcap(s['rev_ttm'])}",
        f"Quality: ROE {_pct(s['roe'])}, ROA {_pct(s['roa'])}, gross margin {_pct(s['gross_m'])}, "
        f"operating margin {_pct(s['op_m'])}, FCF {_mcap(s['fcf'])}, FCF conversion {_ratio(s['fcf_conv'])}",
        f"Risk: debt/equity {_ratio(s['de'])}, net debt/EBITDA {_ratio(s['nd_ebitda'])}, "
        f"vs 52-week high {_pct(s['from_high'])}",
        f"Size: market cap {_mcap(s['mcap'])}, avg volume {'—' if s['volume'] is None else format(s['volume'], ',.0f')}",
        "Annual EPS, newest first: " + ", ".join("—" if v is None else f"{v:.2f}" for v in hist) if hist else None,
        f"Scanned {_day(s['scan_date'])}." if s["scan_date"] else "Not scanned yet; no financials stored.",
    ]
    return ToolResult(content="\n".join(l for l in lines if l), structured_content=s)


@mcp.tool(annotations=READ_ONLY)
def get_holdings() -> ToolResult:
    """The user's holdings (shares, average cost) with the latest scan numbers and signal. Read-only."""
    with _plain_errors():
        rows = services.holdings()
        summary = services.scan_summary()
    if not rows:
        text = "No holdings recorded."
    else:
        text = "Holdings. " + _as_of(summary) + "\n" + _table(
            ("Symbol", "Name", "Shares", "Avg cost", "Signal", "PEG", "P/E", "EPS YoY", "Rev YoY"),
            [(r["sym"], r["name"][:28], f"{r['shares']:g}", f"${r['cost']:.2f}", r["signal"], _ratio(r["peg"]),
              _ratio(r["pe"], 1), _pct(r["eps_yoy"]), _pct(r["rev_yoy"])) for r in rows])
    return ToolResult(content=text, structured_content={"holdings": rows, **_freshness(summary)})


@mcp.tool(annotations=READ_ONLY)
def get_watchlist() -> ToolResult:
    """The user's watchlist with the latest scan numbers and signal. Unscanned names show flag UNSCANNED."""
    with _plain_errors():
        rows = services.watchlist()
        summary = services.scan_summary()
    if not rows:
        text = "The watchlist is empty."
    else:
        text = "Watchlist. " + _as_of(summary) + "\n" + _table(
            ("Symbol", "Name", "Flag", "PEG", "P/E", "EPS YoY", "Rev YoY", "Note"),
            [(r["sym"], r["name"][:28], r["flag"], _ratio(r["peg"]), _ratio(r["pe"], 1), _pct(r["eps_yoy"]),
              _pct(r["rev_yoy"]), r["note"] or "") for r in rows])
    return ToolResult(content=text, structured_content={"watchlist": rows, **_freshness(summary)})


@mcp.tool(annotations=READ_ONLY)
def get_scan_status() -> ToolResult:
    """Whether a scan is running, paused or idle, its progress, the last completed scan, and how many stocks carry each flag."""
    with _plain_errors():
        state = scan_control.status()
        summary = services.scan_summary()
    if not state["active"]:
        line = "Scan: idle (none in progress)."
    else:
        line = (f"Scan: {state['status']}" + (" (runner is alive)" if state["live"] else " (no runner active)")
                + f", {state['processed']}/{state['total']} tickers ({state['pct']}%)"
                + (f", at {state['cur']}" if state["cur"] else "")
                + (", stop requested" if state["stop_requested"] else "") + ".")
    last = summary["last_completed"]
    lines = [
        line,
        f"Last completed scan: {last['completed_at']}." if last else "No scan has completed yet.",
        f"Counts: {summary['buy']} BUY_CANDIDATE, {summary['trap']} TRAP_DEMOTED, {summary['watch']} WATCHLIST, "
        f"{summary['error']} ERROR; {summary['scanned']} of {summary['universe']} tickers scanned.",
    ]
    return ToolResult(content="\n".join(lines), structured_content={"scan": state, "counts": summary})


@mcp.tool(annotations=READ_ONLY)
def get_screening_criteria() -> ToolResult:
    """The numeric thresholds the screen uses (from config) and what each flag means."""
    thresholds = services.criteria()
    lines = ["Thresholds:", *(f"- {k}: {v}" for k, v in thresholds.items()), "", "Flags:",
             *(f"- {flag}: {meaning}" for flag, meaning in FLAG_MEANINGS.items())]
    return ToolResult(content="\n".join(lines),
                      structured_content={"thresholds": thresholds, "flags": FLAG_MEANINGS})


# ── Write tools (watchlist, scan control) ─────────────────────────────────────

@mcp.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True,
                                      open_world_hint=False))
def add_to_watchlist(
    symbol: Annotated[str, Field(description="Ticker symbol, must exist in the scanned universe.")],
    note: Annotated[str | None, Field(description="Optional note, max 200 chars. Ignored if already on the list.")]
    = None,
) -> ToolResult:
    """Add a ticker to the user's watchlist. Adding one that is already there changes nothing."""
    with _plain_errors():
        result = services.watchlist_add(symbol, note)
    return ToolResult(content=f"{result['symbol']} is on the watchlist.", structured_content=result)


@mcp.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=True,
                                      open_world_hint=False))
def remove_from_watchlist(symbol: Annotated[str, Field(description="Ticker symbol to remove.")]) -> ToolResult:
    """Remove a ticker from the user's watchlist. Removing one that is not there changes nothing."""
    with _plain_errors():
        result = services.watchlist_remove(symbol)
    return ToolResult(content=f"{result['symbol']} is not on the watchlist.", structured_content=result)


def _control_result(result: dict, done: str, refused: str) -> ToolResult:
    text = done if result.get("ok") else f"{refused}: {result.get('reason')}."
    if result.get("note"):
        text += f" ({result['note']})"
    return ToolResult(content=text, structured_content=result)


@mcp.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True,
                                      open_world_hint=True))
def start_scan() -> ToolResult:
    """Start (or resume) a full-universe scan in the background. Scans fetch fresh data from Yahoo Finance and take
    hours. Does nothing if one is already running; check progress with get_scan_status."""
    return _control_result(scan_control.start(), "Scan started in the background.", "Scan not started")


@mcp.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True,
                                      open_world_hint=False))
def stop_scan() -> ToolResult:
    """Ask the running scan to pause after its current batch. It can be resumed later with start_scan."""
    return _control_result(scan_control.stop(), "Stop requested; the scan will pause after its current batch.",
                           "Nothing stopped")

