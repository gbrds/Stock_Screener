"""The Flask routes against the seeded DB: status codes, and that every key the old
frontend (static/app.jsx, static/views.jsx) read from the old row helpers is still there."""

import csv
import io
import json

OLD_TICKER_ROW = {"sym", "name", "sector", "exchange", "peg", "pe", "eps_yoy", "eps_cagr", "rev_yoy", "mcap",
                  "volume", "de", "signal", "trap_reason", "fcf_conv", "nd_ebitda", "roa", "from_high", "notes",
                  "scan_date"}
OLD_WATCHLIST_ROW = {"sym", "name", "sector", "exchange", "peg", "pe", "eps_yoy", "rev_yoy", "mcap", "de", "flag",
                     "signal", "note", "added_date"}
OLD_HOLDING_ROW = {"id", "sym", "name", "sector", "shares", "cost", "peg", "pe", "eps_ttm", "eps_yoy", "rev_yoy",
                   "de", "status"}
OLD_BROWSE_ROW = {"sym", "name", "sector", "exchange", "peg", "pe", "eps_yoy", "eps_cagr", "rev_yoy", "mcap",
                  "volume", "de", "flag", "signal", "notes", "scan_date"}
OLD_DETAIL = {"sym", "name", "sector", "industry", "exchange", "flag", "signal", "notes", "flag_date", "scan_date",
              "peg", "peg_fwd", "pe", "eps_ttm", "eps_yoy", "eps_cagr", "eps_avg", "rev_yoy", "rev_ttm",
              "fcf_conv", "roe", "roa", "gross_m", "op_m", "fcf", "nd_ebitda", "de", "from_high", "mcap",
              "volume", "trap_flag", "trap_reason"}


def post(client, url, body):
    return client.post(url, data=json.dumps(body), content_type="application/json")


def test_scan(client):
    r = client.get("/api/scan")
    assert r.status_code == 200
    d = r.get_json()
    assert set(d) == {"buy", "trap", "watch", "stats"}
    assert OLD_TICKER_ROW <= set(d["buy"][0])
    assert {"buy", "trap", "watch", "error", "scanned", "universe", "last_scan"} <= set(d["stats"])


def test_watchlist_get_post_delete(client):
    rows = client.get("/api/watchlist").get_json()
    assert OLD_WATCHLIST_ROW <= set(rows[0])
    assert post(client, "/api/watchlist", {"ticker": "bbbb", "note": " x "}).get_json()["ok"] is True
    assert len(client.get("/api/watchlist").get_json()) == 2
    assert client.delete("/api/watchlist/BBBB").get_json()["ok"] is True
    assert len(client.get("/api/watchlist").get_json()) == 1


def test_watchlist_post_validation(client):
    assert post(client, "/api/watchlist", {}).status_code == 400
    r = post(client, "/api/watchlist", {"ticker": "ZZZZ"})
    assert r.status_code == 404 and "ZZZZ" in r.get_json()["error"]
    assert post(client, "/api/watchlist", {"ticker": "AAAA", "note": "x" * 201}).status_code == 400
    assert client.post("/api/watchlist", data="not json", content_type="application/json").status_code == 400
    assert client.post("/api/watchlist", data="[1,2]", content_type="application/json").status_code == 400


def test_holdings_get_post_delete(client):
    rows = client.get("/api/holdings").get_json()
    assert OLD_HOLDING_ROW <= set(rows[0])
    r = post(client, "/api/holdings", {"ticker": "BBBB", "shares": 3, "avg_buy_price": 12.5})
    assert r.status_code == 200 and r.get_json()["id"]
    hid = r.get_json()["id"]
    assert client.delete(f"/api/holdings/{hid}").get_json()["ok"] is True


def test_holdings_post_rejects_negative_and_nan_b9(client):
    base = {"ticker": "BBBB", "shares": 3, "avg_buy_price": 12.5}
    assert post(client, "/api/holdings", {**base, "shares": -1}).status_code == 400
    assert post(client, "/api/holdings", {**base, "avg_buy_price": 0}).status_code == 400
    # json.dumps writes NaN as a bare NaN token, which Flask's parser accepts as float('nan')
    r = client.post("/api/holdings", data='{"ticker":"BBBB","shares":NaN,"avg_buy_price":1}',
                    content_type="application/json")
    assert r.status_code == 400
    assert post(client, "/api/holdings", {**base, "shares": "abc"}).status_code == 400
    # and the holdings list is still valid JSON afterwards
    assert client.get("/api/holdings").status_code == 200
    assert len(client.get("/api/holdings").get_json()) == 1


def test_ticker_detail(client):
    r = client.get("/api/ticker/aaaa")
    assert r.status_code == 200 and OLD_DETAIL <= set(r.get_json())
    assert client.get("/api/ticker/ZZZZ").status_code == 404


def test_browse(client):
    r = client.get("/api/browse?limit=5&offset=0&flag=ALL&q=")
    d = r.get_json()
    assert r.status_code == 200 and d["total"] == 10 and len(d["rows"]) == 5
    assert OLD_BROWSE_ROW <= set(d["rows"][0])


def test_browse_bad_numbers_are_400_not_500_b8(client):
    assert client.get("/api/browse?limit=abc").status_code == 400
    assert client.get("/api/browse?offset=xyz").status_code == 400
    assert client.get("/api/browse?offset=-3").status_code == 400
    assert client.get("/api/browse?flag=NOPE").status_code == 400
    assert client.get("/api/browse?sort=NOPE").status_code == 400
    assert client.get("/api/browse?limit=9999").status_code == 200      # clamped, not rejected


def test_log(client):
    r = client.get("/api/log")
    assert r.status_code == 200 and isinstance(r.get_json(), list)


def test_export_csv(client):
    r = client.get("/api/scan/export.csv")
    assert r.status_code == 200 and r.mimetype == "text/csv"
    assert "attachment" in r.headers["Content-Disposition"]
    rows = list(csv.reader(io.StringIO(r.get_data(as_text=True))))
    assert rows[0][:5] == ["symbol", "company", "sector", "exchange", "flag"]
    assert len(rows) == 1 + 7


def test_index_serves_the_built_dashboard(client, monkeypatch, tmp_path):
    import dashboard
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><title>new</title>", encoding="utf-8")
    (tmp_path / "assets" / "a.js").write_text("console.log(1)", encoding="utf-8")
    monkeypatch.setattr(dashboard, "WEB_DIST", tmp_path)
    r = client.get("/")
    assert r.status_code == 200 and b"<title>new</title>" in r.data
    assert client.get("/assets/a.js").status_code == 200
    assert client.get("/assets/../index.html").status_code == 404
    assert client.get("/assets/missing.js").status_code == 404
    assert client.get("/static/anything").status_code == 404   # the old static folder is gone


def test_index_without_a_build_says_so(client, monkeypatch, tmp_path):
    import dashboard
    monkeypatch.setattr(dashboard, "WEB_DIST", tmp_path / "nope")
    r = client.get("/")
    assert r.status_code == 503 and b"npm run build" in r.data


def test_the_committed_dashboard_build_is_served(client):
    """The real ui/dist/web (committed, because the server has no Node) loads and has no external URLs."""
    import re
    r = client.get("/")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert '<div id="root">' in html
    assert not re.search(r"""(?:src|href)=["']https?:""", html)      # B12: nothing from the internet
    assets = re.findall(r"""(?:src|href)=["']\./(assets/[^"']+)""", html)
    assert assets and all(client.get("/" + a).status_code == 200 for a in assets)


WRITES = [
    ("post", "/api/watchlist", {"ticker": "BBBB"}),
    ("delete", "/api/watchlist/AAAA", None),
    ("post", "/api/holdings", {"ticker": "BBBB", "shares": 1, "avg_buy_price": 1}),
    ("delete", "/api/holdings/1", None),
    ("post", "/api/start", None),
    ("post", "/api/stop", None),
    ("post", "/api/scan-holdings", None),
    ("post", "/api/reset-scan", None),
    ("post", "/api/wipe", None),
]


def test_writes_without_the_screener_header_are_refused_b11(bare_client):
    for method, url, body in WRITES:
        r = getattr(bare_client, method)(url, data=json.dumps(body) if body else None, content_type="application/json")
        assert r.status_code == 403, (method, url)
        assert "X-Screener" in r.get_json()["error"]
    # a form post, the cross-site case the header exists to stop
    r = bare_client.post("/api/wipe", data={"x": "1"})
    assert r.status_code == 403
    # a wrong value is refused too
    assert bare_client.post("/api/wipe", headers={"X-Screener": "0"}).status_code == 403


def test_the_guard_changes_nothing_when_it_refuses_b11(bare_client, seeded_db):
    before = seeded_db.get_scan_stats()
    bare_client.post("/api/wipe")
    assert seeded_db.get_scan_stats() == before


def test_reads_do_not_need_the_header(bare_client):
    for url in ("/api/scan", "/api/status", "/api/watchlist", "/api/holdings", "/api/log", "/api/browse?limit=1",
                "/api/ticker/AAAA", "/api/scan/export.csv"):
        assert bare_client.get(url).status_code == 200, url


def test_a_write_with_the_header_still_works(bare_client):
    r = bare_client.post("/api/watchlist", data=json.dumps({"ticker": "BBBB"}),
                         content_type="application/json", headers={"X-Screener": "1"})
    assert r.status_code == 200 and r.get_json()["ok"] is True


def test_the_server_grants_no_cors_preflight_b11(bare_client):
    """The header only protects us if a browser's preflight for it is never approved."""
    r = bare_client.options("/api/wipe", headers={
        "Origin": "https://evil.example", "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "x-screener"})
    assert not any(h.lower().startswith("access-control-allow") for h in r.headers.keys())
