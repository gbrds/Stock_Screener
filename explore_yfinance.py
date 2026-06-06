"""
Exploratory script — pull NVDA from yfinance and print everything available.
Goal: validate what fields we can actually get vs what the spec assumes.
"""

import yfinance as yf
import pprint

TICKER = "NVDA"

t = yf.Ticker(TICKER)

# ── info dict (the main source for most fields) ──────────────────────────────
print("=" * 60)
print("  t.info  —  key fields relevant to screener")
print("=" * 60)

WANTED = [
    # valuation
    "trailingPE", "forwardPE",
    "trailingEps", "forwardEps",
    "pegRatio", "trailingPegRatio",
    # fundamentals
    "totalRevenue", "revenueGrowth",
    "debtToEquity", "freeCashflow",
    "marketCap",
    # volume / metadata
    "averageVolume", "averageDailyVolume10Day",
    "sector", "industry", "exchange", "quoteType",
    # extra useful
    "earningsGrowth", "earningsQuarterlyGrowth",
    "returnOnEquity", "grossMargins", "operatingMargins",
    "currentRatio", "quickRatio",
    "fiftyTwoWeekHigh", "fiftyTwoWeekLow",
    "shortName", "longName", "currency",
]

info = t.info
print(f"\n{'Field':<35} {'Value'}")
print("-" * 60)
for field in WANTED:
    val = info.get(field, "NOT FOUND")
    print(f"  {field:<33} {val}")

print(f"\n  Total keys in t.info: {len(info)}")

# ── annual income statement ───────────────────────────────────────────────────
print("\n" + "=" * 60)
print("  t.financials  —  annual income statement")
print("=" * 60)
try:
    fin = t.financials
    print(fin)
except Exception as e:
    print(f"  ERROR: {e}")

# ── quarterly income statement ───────────────────────────────────────────────
print("\n" + "=" * 60)
print("  t.quarterly_financials  —  last 4 quarters")
print("=" * 60)
try:
    qfin = t.quarterly_financials
    print(qfin)
except Exception as e:
    print(f"  ERROR: {e}")

# ── annual cash flow ─────────────────────────────────────────────────────────
print("\n" + "=" * 60)
print("  t.cashflow  —  annual cash flow")
print("=" * 60)
try:
    cf = t.cashflow
    # just show the rows we care about
    target_rows = ["Free Cash Flow", "Operating Cash Flow", "Capital Expenditure"]
    for row in target_rows:
        if row in cf.index:
            print(f"\n  {row}:")
            print(cf.loc[row])
        else:
            print(f"\n  {row}: NOT FOUND in cashflow index")
    print(f"\n  All cashflow rows available:")
    for r in cf.index:
        print(f"    {r}")
except Exception as e:
    print(f"  ERROR: {e}")

# ── annual balance sheet ──────────────────────────────────────────────────────
print("\n" + "=" * 60)
print("  t.balance_sheet  —  debt/equity check")
print("=" * 60)
try:
    bs = t.balance_sheet
    target_rows = ["Total Debt", "Stockholders Equity", "Total Assets", "Total Liabilities Net Minority Interest"]
    for row in target_rows:
        if row in bs.index:
            print(f"\n  {row}:")
            print(bs.loc[row])
        else:
            print(f"\n  {row}: NOT FOUND")
    print(f"\n  All balance sheet rows available:")
    for r in bs.index:
        print(f"    {r}")
except Exception as e:
    print(f"  ERROR: {e}")

# ── earnings (EPS per year) ───────────────────────────────────────────────────
print("\n" + "=" * 60)
print("  t.earnings_dates  —  recent earnings calendar")
print("=" * 60)
try:
    ed = t.earnings_dates
    print(ed.head(8))
except Exception as e:
    print(f"  ERROR: {e}")

# ── full info dump (everything yfinance returns) ──────────────────────────────
print("\n" + "=" * 60)
print("  FULL t.info dump  —  all keys")
print("=" * 60)
for k, v in sorted(info.items()):
    print(f"  {k:<45} {v}")
