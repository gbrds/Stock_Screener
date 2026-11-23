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


def test_next_serves_the_built_dashboard(client, monkeypatch, tmp_path):
    import dashboard
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><title>new</title>", encoding="utf-8")
    (tmp_path / "assets" / "a.js").write_text("console.log(1)", encoding="utf-8")
    monkeypatch.setattr(dashboard, "WEB_DIST", tmp_path)
    r = client.get("/next")
    assert r.status_code == 200 and b"<title>new</title>" in r.data
    assert client.get("/assets/a.js").status_code == 200
    assert client.get("/assets/../index.html").status_code == 404
    assert client.get("/assets/missing.js").status_code == 404


def test_next_without_a_build_says_so(client, monkeypatch, tmp_path):
    import dashboard
    monkeypatch.setattr(dashboard, "WEB_DIST", tmp_path / "nope")
    r = client.get("/next")
    assert r.status_code == 503 and b"npm run build" in r.data
