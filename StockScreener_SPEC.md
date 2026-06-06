# Stock Screener — Specification Document
**Project:** Personal PEG-based stock screener  
**Server:** Old PC (RX 570) running 24/7  
**Status:** Spec v0.2

---

## Purpose

A self-hosted, modular stock screener that scans the full NYSE and Nasdaq markets for undervalued growth stocks using PEG ratio as the primary filter. Designed as a standalone module that can later be integrated into a broader personal finance platform alongside other projects (WatchDog budget app, portfolio tracker, trading bot signals).

Secondary function: weekly tracking of personal holdings to monitor how existing positions are moving.

---

## Goals

- Automate fundamental data collection across ~5000-6000 tickers
- Flag stocks meeting PEG and quality criteria as potential buys
- Track personal holdings separately on a weekly cadence
- No manual spreadsheet work — open dashboard, see results
- Run unattended on the server, don't need to babysit it
- Support safe stop/resume so scans can be paused without losing progress
- Clean module boundaries so this can plug into a future unified finance app

---

## Data Sources

| Source | What For |
|--------|----------|
| Nasdaq CSV download | Full Nasdaq ticker list + metadata (sector, industry) |
| NYSE CSV / Wikipedia | Full NYSE ticker list |
| `yfinance` Python library | Financial data per ticker (free, no API key) |

Ticker lists are downloaded once and refreshed monthly alongside the full scan.

---

## Scan Schedule

| Scan Type | Frequency | Scope |
|-----------|-----------|-------|
| Full market scan | Monthly | All NYSE + Nasdaq tickers |
| Holdings scan | Weekly | Personal watchlist only |

---

## Data Points Pulled Per Ticker

### Valuation
- P/E ratio (trailing)
- EPS (TTM and per fiscal year)
- EPS growth rate (YoY, last 3-4 years)
- PEG ratio (calculated, not just taken from yfinance)

### Fundamentals
- Revenue (last 4 quarters + last 3-4 fiscal years)
- Revenue growth rate (YoY)
- Debt/Equity ratio
- Free Cash Flow
- Market Cap

### Metadata
- Sector
- Industry
- Average daily volume
- Exchange

### Historical depth
- Last 4 quarters (TTM view)
- Last 3-4 fiscal years (trend view)

---

## Flagging Criteria (Potential Buy)

A stock gets flagged as a **potential buy** if it passes ALL of the following:

| Criteria | Threshold | Reason |
|----------|-----------|--------|
| PEG ratio | 0.6 – 1.0 | Core filter — undervalued relative to growth |
| Revenue growth | > 0% YoY | Confirms the G in PEG is real, not declining |
| EPS growth | Positive trend | Earnings actually growing |
| Market Cap | > $300M | Avoids penny stocks and micro caps |
| Avg daily volume | > 100k shares | Ensures you can actually enter/exit |
| Debt/Equity | < 2.0 | Filters overleveraged cheap-for-a-reason stocks |

Stocks that pass all criteria get stored with a **BUY_CANDIDATE** flag.  
Stocks that partially pass get stored with a **WATCHLIST** flag for manual review.

---

## Database

### Strategy: SQLite now → PostgreSQL later

Start with SQLite for simplicity — zero setup, runs on the server, no internet needed.  
All database access goes through a `DatabaseService` abstraction layer, so swapping to PostgreSQL later means changing one file, not the whole codebase.

PostgreSQL (self-hosted on old PC) is the target for v2 when multiple projects need to share data. Supabase is also viable since it's hosted Postgres — migration from local PostgreSQL to Supabase would be straightforward when needed.

### Tables

**`tickers`**  
Master list of all tickers with metadata.
```
id, ticker, company_name, exchange, sector, industry, last_updated
```

**`financials`**  
Financial data per ticker per scan date. Historical — not overwritten, appended.
```
id, ticker_id, scan_date, pe_ratio, eps_ttm, eps_growth_yoy,
peg_ratio, revenue_ttm, revenue_growth_yoy, debt_equity,
free_cash_flow, market_cap, avg_volume
```

**`flags`**  
Latest flag result per ticker.
```
id, ticker_id, flag (BUY_CANDIDATE / WATCHLIST / PASS / ERROR),
flag_date, notes
```

**`holdings`**  
Personal holdings for weekly scan.
```
id, ticker, shares, avg_buy_price, added_date
```

**`scan_state`**  
Tracks current scan progress for safe stop/resume.
```
id, scan_id, status (running / paused / complete),
total_tickers, processed_tickers, last_ticker_id,
started_at, paused_at, completed_at
```

---

## Safe Stop / Resume

The scanner checks a `stop_requested` flag in `scan_state` between every batch.

**Stop flow:**
1. User clicks STOP in dashboard
2. Dashboard sets `stop_requested = true` in `scan_state`
3. Scanner finishes current batch, checks flag
4. Scanner saves position (`last_ticker_id`), sets status to `paused`
5. Logs: *"Safe stop completed — saved at ticker 1842 of 5920"*
6. Scanner exits cleanly

**Resume flow:**
1. Scanner starts, checks `scan_state` for any `paused` scan
2. If found, resumes from `last_ticker_id`
3. Logs: *"Resuming scan from ticker 1842 of 5920"*

Stop granularity is **between batches** (~5 ticker delay max). No mid-batch interruption needed.

---

## Batching & Rate Limiting

- Process tickers in batches of **5**
- Sleep **2-3 seconds** between batches
- On HTTP error or timeout — log the ticker as ERROR, skip, continue
- Full NYSE+Nasdaq scan estimated completion: **12-24 hours** at safe intervals
- Runs unattended, logs progress to file

---

## Module Architecture

Designed for future integration into a unified personal finance platform.

```
┌─────────────────────────────────────────────────┐
│                 screener/                        │
│                                                  │
│  ticker_fetcher.py   — downloads NYSE+Nasdaq     │
│                         ticker lists monthly     │
│                                                  │
│  scanner.py          — main loop, batches,       │
│                         pulls yfinance data,     │
│                         checks stop flag         │
│                                                  │
│  screener.py         — applies flagging logic,   │
│                         writes flags to DB       │
│                                                  │
│  db/                                             │
│    database_service.py  — abstraction layer,     │
│                           all DB calls go here   │
│    schema.py            — table definitions      │
│    migrations/          — versioned schema files │
│                                                  │
│  dashboard.py        — Flask app, localhost:5000 │
│                                                  │
│  config.py           — thresholds, batch size,  │
│                         DB path, schedule        │
└─────────────────────────────────────────────────┘
```

**Key principle:** Nothing calls the database directly. Everything goes through `DatabaseService`. When the DB backend changes (SQLite → PostgreSQL), only `DatabaseService` changes.

---

## Dashboard (localhost:5000)

Simple browser-based UI, no external hosting needed.

### Views

**Market Scan Results**
- Table of all BUY_CANDIDATE stocks, sortable by PEG, sector, market cap
- Last scan date shown
- Filter by sector, exchange

**Watchlist / Partial Passes**
- Stocks that almost met criteria — manual review territory

**Holdings Tracker**
- Personal positions
- Current PEG, revenue growth, EPS vs buy price
- Simple green/yellow/red status per holding

**Scan Status**
- Current scan progress bar (X of Y tickers)
- STOP button — triggers safe stop
- Resume button — shown when a paused scan exists
- Last safe stop position shown if paused

**Scan Log**
- When last full scan ran
- How many tickers processed, errors, flagged

---

## Tech Stack

| Component | Tech |
|-----------|------|
| Language | Python |
| Data | `yfinance` |
| Database (v1) | SQLite via `DatabaseService` abstraction |
| Database (v2) | PostgreSQL self-hosted or Supabase |
| Web dashboard | Flask + basic HTML/CSS |
| Scheduling | `schedule` library or Windows Task Scheduler |
| Logging | Python `logging` to file |

---

## Out of Scope (v1)

- Automated buying/selling — manual decision only
- Real-time prices — fundamentals screener, not a trading terminal
- Chinese stocks — US markets only, revisit in v2
- Price alerts / notifications — potential v2 feature
- Backtesting — separate project
- Multi-user access — single user, local only

---

## Decided Questions

- [x] **Forward vs trailing PEG** — Trailing is primary (source of truth), forward stored as secondary reference column. If they wildly disagree, treat as a yellow flag.
- [x] **Minimum fiscal years** — Skip tickers with < 2 years of history. Can't calculate a meaningful growth trend without it.
- [x] **Order backlog** — Not in v1. yfinance doesn't expose it, would need a paid API. Note as v2 enhancement.
- [x] **Chinese stocks** — US markets only in v1, revisit in v2.
- [x] **PostgreSQL vs Supabase for v2** — Self-hosted PostgreSQL. Supabase is a future problem if needed.

---

## Phased Development Plan

### Phase 1 — Foundation
*Goal: DB and config working, nothing else depends on broken ground*

- [ ] `config.py` — thresholds, batch size, DB path, schedule settings
- [ ] `db/schema.py` — all table definitions in one place
- [ ] `db/database_service.py` — abstraction layer, all DB calls go here
- [ ] `db/migrations/001_initial.sql` — first migration file
- [ ] Verify SQLite DB creates correctly, all tables present
- [ ] Manual test: insert and read a dummy ticker

**Exit criteria:** DB spins up cleanly, DatabaseService reads and writes correctly.

---

### Phase 2 — Ticker Lists
*Goal: Full NYSE + Nasdaq ticker list loaded into DB*

- [ ] Download Nasdaq CSV, inspect format
- [ ] Find/download NYSE equivalent, inspect format
- [ ] `ticker_fetcher.py` — parses both CSVs, deduplicates, loads into `tickers` table
- [ ] Handle edge cases: delisted tickers, missing fields, duplicates across exchanges
- [ ] Log how many tickers loaded per exchange

**Exit criteria:** `tickers` table populated with ~5000-6000 rows, sector/industry/exchange metadata present.

---

### Phase 3 — Scanner Core
*Goal: Pull financial data for a ticker, store it, handle failures gracefully*

- [ ] `scanner.py` — single ticker data pull via yfinance
- [ ] Pull all required fields: P/E, EPS, revenue, debt/equity, FCF, market cap, volume
- [ ] Calculate trailing PEG and forward PEG from raw data (don't trust yfinance's PEG directly)
- [ ] Store results in `financials` table
- [ ] Error handling: timeout, missing data, delisted — log as ERROR, skip, continue
- [ ] Test on 20-30 tickers manually before full batching

**Exit criteria:** Single ticker pulls cleanly, data lands in DB correctly, errors don't crash the loop.

---

### Phase 4 — Batching + Safe Stop
*Goal: Full market scan runs unattended with pause/resume support*

- [ ] Batch loop — process 5 tickers, sleep 2-3 seconds, repeat
- [ ] `scan_state` table integration — track progress per scan
- [ ] Stop flag check between every batch
- [ ] Safe stop — saves position, logs "Safe stop at ticker X of Y", exits cleanly
- [ ] Resume — detects paused scan on startup, continues from last position
- [ ] Progress logging to file
- [ ] Test: run 100 tickers, trigger stop mid-scan, resume, verify no duplicates or gaps

**Exit criteria:** Scanner runs unattended, stop/resume works correctly, no data loss on interrupt.

---

### Phase 5 — Screener Logic
*Goal: Flagging criteria applied, BUY_CANDIDATE and WATCHLIST stocks identified*

- [ ] `screener.py` — reads from `financials`, applies all flagging criteria
- [ ] Writes results to `flags` table
- [ ] BUY_CANDIDATE — passes all criteria
- [ ] WATCHLIST — passes PEG filter but fails 1-2 secondary criteria
- [ ] PASS — doesn't meet criteria, stored but not flagged
- [ ] ERROR — data missing or pull failed
- [ ] Skip tickers with < 2 years of fiscal history
- [ ] Test on Phase 3/4 data, manually verify a few flagged stocks make sense

**Exit criteria:** Flags table populated, a spot-check of BUY_CANDIDATE stocks looks reasonable.

---

### Phase 6 — Dashboard
*Goal: Open browser, see everything, control the scanner*

- [ ] `dashboard.py` — Flask app on localhost:5000
- [ ] Market Scan Results view — BUY_CANDIDATE table, sortable, filterable by sector/exchange
- [ ] Watchlist view — partial passes for manual review
- [ ] Holdings Tracker view — personal positions with green/yellow/red status
- [ ] Scan Status view — progress bar, STOP button, resume button, last stop position
- [ ] Scan Log view — history of scans, ticker counts, error counts
- [ ] Basic HTML/CSS — clean and readable, nothing fancy

**Exit criteria:** All views render correctly, STOP button triggers safe stop, holdings tracker shows current data.

---

### Phase 7 — Deploy to Server
*Goal: Running 24/7 on old PC unattended*

- [ ] Transfer project to old PC via FTP/LAN
- [ ] Install Python dependencies
- [ ] Set up Windows Task Scheduler for monthly full scan + weekly holdings scan
- [ ] Verify dashboard accessible from main PC via LAN IP
- [ ] Run first full NYSE + Nasdaq scan end to end
- [ ] Review first batch of BUY_CANDIDATE results

**Exit criteria:** First full scan completes, dashboard accessible from main PC, results look sane.

---

### Phase 8 — v2 Enhancements (future, no timeline)
- PostgreSQL migration (self-hosted)
- Chinese stocks support
- Order backlog data point (requires paid data source)
- Price alerts / notifications
- Integration with future unified finance platform

---
*Spec v0.1 written: May 2026*
*Spec v0.2 updated: May 2026 — modular architecture, DatabaseService abstraction, SQLite→PostgreSQL path, safe stop/resume*
*Spec v0.3 updated: May 2026 — closed all open questions, added phased dev plan*
