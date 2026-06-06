import logging
import urllib.request
from datetime import date
from pathlib import Path

import config
from db import DatabaseService

log = logging.getLogger(__name__)

NASDAQ_URL = "https://www.nasdaqtrader.com/dynamic/symdir/nasdaqlisted.txt"
OTHER_URL  = "https://www.nasdaqtrader.com/dynamic/symdir/otherlisted.txt"

NASDAQ_FILE = config.BASE_DIR / "data" / "nasdaqlisted.txt"
OTHER_FILE  = config.BASE_DIR / "data" / "otherlisted.txt"

EXCHANGE_MAP = {
    "N": "NYSE",
    "P": "NYSE Arca",
    "Z": "BATS",
    "A": "NYSE MKT",
}

# Substrings in Security Name that identify non-equity instruments
SKIP_KEYWORDS = [
    "warrant",
    "- right",
    "- unit",
    "preferred",
    "- note",
    "- debenture",
]


def _download(url: str, dest: Path):
    log.info("Downloading %s", url)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            dest.write_bytes(r.read())
        log.info("Saved %s (%d KB)", dest.name, dest.stat().st_size // 1024)
    except Exception as e:
        if dest.exists():
            log.warning("Download failed (%s) — using cached %s", e, dest.name)
        else:
            raise


def _is_junk(name: str) -> bool:
    lower = name.lower()
    return any(kw in lower for kw in SKIP_KEYWORDS)


def _parse_nasdaq(path: Path) -> list[dict]:
    today = date.today().isoformat()
    rows = []
    dropped = {"etf": 0, "test": 0, "status": 0, "junk": 0}

    with open(path, encoding="utf-8") as f:
        lines = [l.rstrip("\n") for l in f if not l.startswith("File Creation Time")]

    col = {name: i for i, name in enumerate(lines[0].split("|"))}

    for line in lines[1:]:
        parts = line.split("|")
        if len(parts) < len(col):
            continue
        if parts[col["ETF"]] == "Y":
            dropped["etf"] += 1; continue
        if parts[col["Test Issue"]] == "Y":
            dropped["test"] += 1; continue
        if parts[col["Financial Status"]] not in ("N", ""):
            dropped["status"] += 1; continue
        if _is_junk(parts[col["Security Name"]]):
            dropped["junk"] += 1; continue

        rows.append({
            "ticker":       parts[col["Symbol"]].strip(),
            "company_name": parts[col["Security Name"]].strip(),
            "exchange":     "NASDAQ",
            "sector":       None,
            "industry":     None,
            "last_updated": today,
        })

    log.info(
        "nasdaqlisted : %4d raw  →  kept %4d   "
        "(dropped etf=%-4d test=%-2d status=%-3d junk=%d)",
        len(lines) - 1, len(rows),
        dropped["etf"], dropped["test"], dropped["status"], dropped["junk"],
    )
    return rows


def _parse_other(path: Path) -> list[dict]:
    today = date.today().isoformat()
    rows = []
    dropped = {"etf": 0, "test": 0, "exchange": 0, "junk": 0}

    with open(path, encoding="utf-8") as f:
        lines = [l.rstrip("\n") for l in f if not l.startswith("File Creation Time")]

    col = {name: i for i, name in enumerate(lines[0].split("|"))}

    for line in lines[1:]:
        parts = line.split("|")
        if len(parts) < len(col):
            continue
        exchange_code = parts[col["Exchange"]].strip()
        if exchange_code not in EXCHANGE_MAP:
            dropped["exchange"] += 1; continue
        if parts[col["ETF"]] == "Y":
            dropped["etf"] += 1; continue
        if parts[col["Test Issue"]] == "Y":
            dropped["test"] += 1; continue
        if _is_junk(parts[col["Security Name"]]):
            dropped["junk"] += 1; continue

        rows.append({
            "ticker":       parts[col["ACT Symbol"]].strip(),
            "company_name": parts[col["Security Name"]].strip(),
            "exchange":     EXCHANGE_MAP[exchange_code],
            "sector":       None,
            "industry":     None,
            "last_updated": today,
        })

    log.info(
        "otherlisted   : %4d raw  →  kept %4d   "
        "(dropped etf=%-4d test=%-2d exchange=%-2d junk=%d)",
        len(lines) - 1, len(rows),
        dropped["etf"], dropped["test"], dropped["exchange"], dropped["junk"],
    )
    return rows


def fetch_and_load(db: DatabaseService) -> dict:
    _download(NASDAQ_URL, NASDAQ_FILE)
    _download(OTHER_URL, OTHER_FILE)

    nasdaq_rows = _parse_nasdaq(NASDAQ_FILE)
    other_rows  = _parse_other(OTHER_FILE)

    # Nasdaq takes priority on duplicates
    seen = {r["ticker"] for r in nasdaq_rows}
    unique_other = []
    dupes = 0
    for r in other_rows:
        if r["ticker"] in seen:
            dupes += 1
        else:
            seen.add(r["ticker"])
            unique_other.append(r)

    if dupes:
        log.info("Skipped %d duplicate tickers (already in Nasdaq list)", dupes)

    all_rows = nasdaq_rows + unique_other
    db.upsert_tickers(all_rows)

    log.info(
        "DB loaded: %d tickers total  (nasdaq=%d  other=%d)",
        len(all_rows), len(nasdaq_rows), len(unique_other),
    )
    return {
        "nasdaq":     len(nasdaq_rows),
        "other":      len(unique_other),
        "duplicates": dupes,
        "total":      len(all_rows),
    }


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(message)s",
        datefmt="%H:%M:%S",
    )
    db = DatabaseService(config.DB_PATH)
    db.initialize()
    stats = fetch_and_load(db)
    print(
        f"\nDone — {stats['total']} tickers loaded  "
        f"(nasdaq={stats['nasdaq']}  other={stats['other']}  dupes={stats['duplicates']})"
    )
