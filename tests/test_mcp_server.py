"""The MCP tools, called through FastMCP's in-memory client against the seeded DB:
one happy path and one failure per tool (tools with no input get an empty/refused state instead),
plus the server instructions, tool annotations and the combined Flask + MCP ASGI app."""

import asyncio
import json

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

import config
import mcp_server
from core import scan_control
from mcp_server import FLAG_MEANINGS, mcp

READ_ONLY_TOOLS = {"screen_stocks", "get_stock", "get_holdings", "get_watchlist", "get_scan_status",
                   "get_screening_criteria"}
WRITE_TOOLS = {"add_to_watchlist", "remove_from_watchlist", "start_scan", "stop_scan"}


def call(name, **arguments):
    """Run one tool call through the in-memory client. Returns the result; a tool error raises ToolError."""
    async def run():
        async with Client(mcp) as client:
            return await client.call_tool(name, arguments)
    return asyncio.run(run())


def text(result) -> str:
    return result.content[0].text


def claim_live_scan(db):
    assert db.claim_scan("scan-1", config.SCAN_HEARTBEAT_TIMEOUT_S)["outcome"] == "started"


# ── Registration ──────────────────────────────────────────────────────────────

def test_tool_names_and_annotations():
    async def run():
        async with Client(mcp) as client:
            return await client.list_tools()
    tools = {t.name: t for t in asyncio.run(run())}
    assert set(tools) == READ_ONLY_TOOLS | WRITE_TOOLS
    for name in READ_ONLY_TOOLS:
        assert tools[name].annotations.read_only_hint is True, name
    for name in WRITE_TOOLS:
        assert not tools[name].annotations.read_only_hint, name


def test_instructions_state_the_domain_rules():
    ins = mcp.instructions
    assert "trailing P/E ÷ (multi-year EPS CAGR × 100)" in ins
    assert all(flag in ins for flag in FLAG_MEANINGS)
    assert "rolling over" in ins
    assert "last completed scan" in ins
    assert "not investment advice" in ins


# ── Read tools ────────────────────────────────────────────────────────────────

def test_screen_stocks_defaults_to_buy_candidates(seeded_db):
    claim_live_scan(seeded_db)
    seeded_db.complete_scan("scan-1")
    r = call("screen_stocks")
    d = r.structured_content
    assert {s["sym"] for s in d["stocks"]} == {"AAAA", "BBBB"}
    assert d["total"] == 2 and d["flag"] == "BUY_CANDIDATE" and d["sort"] == "peg"
    assert d["data_as_of"] is not None
    assert all(s["from_high"] is not None for s in d["stocks"])   # the column sort=from_high orders by
    assert "AAAA" in text(r) and "Data as of the last completed scan" in text(r)


def test_screen_stocks_filters_and_pages(seeded_db):
    d = call("screen_stocks", flag="ALL", limit=3, offset=3).structured_content
    assert d["total"] == 10 and len(d["stocks"]) == 3   # the 10 scanned names; ERRA/NEWA have no financials
    assert call("screen_stocks", flag="ALL", query="trap").structured_content["total"] == 2


def test_screen_stocks_rejects_bad_input(seeded_db):
    with pytest.raises(ToolError, match="flag must be one of"):
        call("screen_stocks", flag="MAYBE")
    with pytest.raises(ToolError, match="sort must be one of"):
        call("screen_stocks", sort="price")


def test_screen_stocks_with_nothing_scanned(db):
    r = call("screen_stocks")
    assert r.structured_content["stocks"] == [] and r.structured_content["data_as_of"] is None
    assert "Nothing has been scanned yet" in text(r)


def test_get_stock_explains_a_trap(seeded_db):
    r = call("get_stock", symbol="trpa")
    assert r.structured_content["flag"] == "TRAP_DEMOTED"
    assert "TRAP VETO: eps_yoy<0" in text(r)
    assert "Annual EPS, newest first" in text(r)


def test_get_stock_unknown_symbol(seeded_db):
    with pytest.raises(ToolError, match="Unknown symbol 'XYZ'"):
        call("get_stock", symbol="xyz")
    with pytest.raises(ToolError, match="Invalid symbol"):
        call("get_stock", symbol="a;drop")


def test_get_holdings(seeded_db):
    r = call("get_holdings")
    assert [h["sym"] for h in r.structured_content["holdings"]] == ["AAAA"]
    assert "AAAA" in text(r) and "$50.00" in text(r)


def test_get_holdings_empty(db):
    assert text(call("get_holdings")) == "No holdings recorded."


def test_get_watchlist(seeded_db):
    r = call("get_watchlist")
    assert [w["sym"] for w in r.structured_content["watchlist"]] == ["WCHA"]
    assert "WCHA" in text(r)


def test_get_watchlist_empty(db):
    assert text(call("get_watchlist")) == "The watchlist is empty."


def test_get_scan_status_idle_then_live(seeded_db):
    r = call("get_scan_status")
    assert "idle" in text(r) and "2 BUY_CANDIDATE" in text(r) and "No scan has completed yet" in text(r)
    claim_live_scan(seeded_db)
    r = call("get_scan_status")
    assert r.structured_content["scan"]["live"] is True
    assert "Scan: running (runner is alive)" in text(r)


def test_get_screening_criteria(db):
    r = call("get_screening_criteria")
    assert r.structured_content["thresholds"]["peg_max"] == config.PEG_MAX
    assert "TRAP_DEMOTED" in text(r) and "peg_min" in text(r)


# ── Write tools ───────────────────────────────────────────────────────────────

def test_add_to_watchlist(seeded_db):
    r = call("add_to_watchlist", symbol="bbbb", note="  looks cheap ")
    assert r.structured_content == {"ok": True, "symbol": "BBBB"}
    assert {w["sym"]: w["note"] for w in call("get_watchlist").structured_content["watchlist"]}["BBBB"] == "looks cheap"


def test_add_to_watchlist_rejects_bad_input(seeded_db):
    with pytest.raises(ToolError, match="Unknown symbol 'XYZ'"):
        call("add_to_watchlist", symbol="XYZ")
    with pytest.raises(ToolError, match="note must be at most 200"):
        call("add_to_watchlist", symbol="AAAA", note="x" * 201)


def test_remove_from_watchlist(seeded_db):
    assert call("remove_from_watchlist", symbol="wcha").structured_content["symbol"] == "WCHA"
    assert call("get_watchlist").structured_content["watchlist"] == []


def test_remove_from_watchlist_rejects_blank(seeded_db):
    with pytest.raises(ToolError, match="symbol required"):
        call("remove_from_watchlist", symbol="  ")


def test_start_scan_spawns_unless_live(seeded_db, monkeypatch):
    spawned = []
    monkeypatch.setattr(scan_control, "_spawn_runner", lambda *a: spawned.append(a))
    r = call("start_scan")
    assert r.structured_content["ok"] is True and spawned == [()]
    claim_live_scan(seeded_db)
    r = call("start_scan")                                   # refusal is a result, not an error
    assert r.structured_content == {"ok": False, "reason": "already running"}
    assert text(r) == "Scan not started: already running." and spawned == [()]


def test_stop_scan(seeded_db):
    r = call("stop_scan")                                    # nothing to stop
    assert r.structured_content["ok"] is False and "Nothing stopped" in text(r)
    claim_live_scan(seeded_db)
    assert call("stop_scan").structured_content["ok"] is True
    assert seeded_db.get_active_scan()["stop_requested"] == 1


# ── MCP App (ui://screener/app.html) ──────────────────────────────────────────

APP_TOOLS = {"screen_stocks", "get_stock"}


def test_only_the_two_stock_tools_point_at_the_app():
    async def run():
        async with Client(mcp) as client:
            return await client.list_tools()
    for tool in asyncio.run(run()):
        ui = (tool.meta or {}).get("ui")
        if tool.name in APP_TOOLS:
            assert ui == {"resourceUri": mcp_server.APP_URI}, tool.name
        else:
            assert ui is None, tool.name


def read_app_resource():
    async def run():
        async with Client(mcp) as client:
            return await client.read_resource(mcp_server.APP_URI)
    return asyncio.run(run())[0]


def test_app_resource_is_served_with_the_mcp_app_mime_type(tmp_path, monkeypatch):
    page = tmp_path / "mcp-app.html"
    page.write_text("<html>built v1</html>", encoding="utf-8")
    monkeypatch.setattr(mcp_server, "APP_FILE", page)
    first = read_app_resource()
    assert first.mime_type == "text/html;profile=mcp-app" and first.text == "<html>built v1</html>"
    page.write_text("<html>built v2</html>", encoding="utf-8")   # a rebuild shows up without a restart
    assert read_app_resource().text == "<html>built v2</html>"


def test_app_resource_says_how_to_build_when_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(mcp_server, "APP_FILE", tmp_path / "nope.html")
    assert "npm run build:app" in read_app_resource().text


def test_committed_build_is_the_real_app():
    assert "Stock Screener" in mcp_server.APP_FILE.read_text(encoding="utf-8")


# ── Not exposed on purpose ────────────────────────────────────────────────────

def test_destructive_actions_are_not_tools():
    for name in READ_ONLY_TOOLS | WRITE_TOOLS:
        assert not any(word in name for word in ("wipe", "reset", "holding_", "export")), name


# ── Combined ASGI app (Flask at /, MCP at /mcp) ───────────────────────────────

def test_asgi_app_serves_flask_and_mcp(seeded_db):
    from starlette.testclient import TestClient

    import dashboard
    headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    init = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                       "clientInfo": {"name": "pytest", "version": "0"}}}
    with TestClient(dashboard.build_asgi_app(), follow_redirects=False) as client:
        assert client.get("/").status_code == 200
        assert client.get("/api/status").status_code == 200
        r = client.post("/mcp", headers=headers, content=json.dumps(init))
        assert r.status_code == 200 and "Stock Screener" in r.text
        assert client.post("/mcp/", headers=headers, content=json.dumps(init)).status_code == 404
