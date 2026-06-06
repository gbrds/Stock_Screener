import sqlite3
con = sqlite3.connect("data/screener.db")
con.row_factory = sqlite3.Row
rows = con.execute("SELECT scan_id, status, processed_tickers, total_tickers, stop_requested, started_at FROM scan_state ORDER BY started_at DESC LIMIT 5").fetchall()
for r in rows:
    print(dict(r))
con.close()
