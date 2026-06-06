"""
Exploratory script — inspect Nasdaq and NYSE ticker list CSVs.
Downloads both files from nasdaqtrader.com, prints format and stats.
"""

import urllib.request
import os

NASDAQ_URL = "https://www.nasdaqtrader.com/dynamic/symdir/nasdaqlisted.txt"
OTHER_URL  = "https://www.nasdaqtrader.com/dynamic/symdir/otherlisted.txt"

NASDAQ_FILE = "nasdaqlisted.txt"
OTHER_FILE  = "otherlisted.txt"


def download(url, filename):
    print(f"Downloading {filename} ...")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req) as r, open(filename, "wb") as f:
        f.write(r.read())
    print(f"  Saved: {filename}")


def inspect(filename, label):
    print(f"\n{'='*60}")
    print(f"  {label}  —  {filename}")
    print(f"{'='*60}")

    with open(filename, encoding="utf-8") as f:
        lines = f.readlines()

    # Last line is a file-creation timestamp footer — strip it
    data_lines = [l.rstrip("\n") for l in lines if not l.startswith("File Creation Time")]

    header = data_lines[0]
    rows   = data_lines[1:]

    cols = header.split("|")
    print(f"\nColumns ({len(cols)}):")
    for i, c in enumerate(cols):
        print(f"  [{i}] {c}")

    print(f"\nSample rows (first 5):")
    for row in rows[:5]:
        parts = row.split("|")
        for i, (col, val) in enumerate(zip(cols, parts)):
            print(f"  {col:<30} {val}")
        print()

    print(f"Total data rows: {len(rows)}")

    # Stats on key flags
    if "ETF" in cols:
        etf_idx = cols.index("ETF")
        etf_count = sum(1 for r in rows if len(r.split("|")) > etf_idx and r.split("|")[etf_idx] == "Y")
        print(f"  ETF=Y:          {etf_count}")

    if "Test Issue" in cols:
        ti_idx = cols.index("Test Issue")
        ti_count = sum(1 for r in rows if len(r.split("|")) > ti_idx and r.split("|")[ti_idx] == "Y")
        print(f"  Test Issue=Y:   {ti_count}")

    if "Financial Status" in cols:
        fs_idx = cols.index("Financial Status")
        from collections import Counter
        fs_counts = Counter(r.split("|")[fs_idx] for r in rows if len(r.split("|")) > fs_idx)
        print(f"  Financial Status breakdown: {dict(fs_counts)}")

    if "Exchange" in cols:
        ex_idx = cols.index("Exchange")
        from collections import Counter
        ex_counts = Counter(r.split("|")[ex_idx] for r in rows if len(r.split("|")) > ex_idx)
        print(f"  Exchange breakdown: {dict(ex_counts)}")

    return cols, rows


def estimate_usable(nasdaq_rows, nasdaq_cols, other_rows, other_cols):
    print(f"\n{'='*60}")
    print("  Usable ticker estimate (after filtering)")
    print(f"{'='*60}")

    def filter_rows(rows, cols):
        etf_idx = cols.index("ETF") if "ETF" in cols else None
        ti_idx  = cols.index("Test Issue") if "Test Issue" in cols else None
        fs_idx  = cols.index("Financial Status") if "Financial Status" in cols else None

        kept = []
        for r in rows:
            parts = r.split("|")
            if etf_idx and len(parts) > etf_idx and parts[etf_idx] == "Y":
                continue
            if ti_idx and len(parts) > ti_idx and parts[ti_idx] == "Y":
                continue
            if fs_idx and len(parts) > fs_idx and parts[fs_idx] not in ("N", ""):
                continue
            kept.append(parts)
        return kept

    nasdaq_kept = filter_rows(nasdaq_rows, nasdaq_cols)
    other_kept  = filter_rows(other_rows, other_cols)

    print(f"  Nasdaq after filter: {len(nasdaq_kept)}")
    print(f"  Other after filter:  {len(other_kept)}")
    print(f"  Total (may include duplicates): {len(nasdaq_kept) + len(other_kept)}")


if __name__ == "__main__":
    for url, fname in [(NASDAQ_URL, NASDAQ_FILE), (OTHER_URL, OTHER_FILE)]:
        if not os.path.exists(fname):
            download(url, fname)
        else:
            print(f"Already exists, skipping download: {fname}")

    nasdaq_cols, nasdaq_rows = inspect(NASDAQ_FILE, "NASDAQ LISTED")
    other_cols,  other_rows  = inspect(OTHER_FILE,  "OTHER LISTED (NYSE etc.)")
    estimate_usable(nasdaq_rows, nasdaq_cols, other_rows, other_cols)
