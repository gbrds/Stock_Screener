"""The Python stock dict, the TypeScript `Stock` type and the committed MCP App build must not drift apart."""

import json
import re
from pathlib import Path

from core.serialize import STOCK_KEYS

UI = Path(__file__).resolve().parent.parent / "ui"


def test_stock_keys_json_matches_the_python_key_set():
    keys = json.loads((UI / "src" / "shared" / "stock-keys.json").read_text(encoding="utf-8"))
    assert set(keys) == set(STOCK_KEYS) and len(keys) == len(set(keys))


def test_every_stock_key_is_declared_in_types_ts():
    types_ts = (UI / "src" / "shared" / "types.ts").read_text(encoding="utf-8")
    declared = set(re.findall(r"^\s{2}(\w+)\??:", types_ts, flags=re.MULTILINE))
    missing = set(STOCK_KEYS) - declared
    assert not missing, f"Stock type in types.ts is missing {sorted(missing)}"


def test_built_app_is_one_self_contained_file():
    html = (UI / "dist" / "mcp-app.html").read_text(encoding="utf-8")
    assert not re.search(r"<script[^>]*\ssrc=|<link[^>]*\shref=|@import|url\(\s*[\"']?https?:", html)
    assert not re.search(r"""(?:src|href)=["']https?:""", html)
    # dist/ also holds the dashboard build in web/; the MCP App itself must stay a single file.
    assert sorted(p.name for p in (UI / "dist").iterdir()) == ["mcp-app.html", "web"]
