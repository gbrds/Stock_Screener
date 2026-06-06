-- Migration 001 — initial schema

CREATE TABLE IF NOT EXISTS tickers (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    ticker       TEXT    NOT NULL UNIQUE,
    company_name TEXT,
    exchange     TEXT,
    sector       TEXT,
    industry     TEXT,
    last_updated TEXT
);

CREATE TABLE IF NOT EXISTS financials (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    ticker_id           INTEGER NOT NULL,
    scan_date           TEXT    NOT NULL,
    pe_ratio            REAL,
    eps_ttm             REAL,
    eps_growth_yoy      REAL,
    peg_ratio           REAL,
    peg_ratio_forward   REAL,
    revenue_ttm         REAL,
    revenue_growth_yoy  REAL,
    debt_equity         REAL,
    free_cash_flow      REAL,
    market_cap          REAL,
    avg_volume          INTEGER,
    gross_margins       REAL,
    operating_margins   REAL,
    return_on_equity    REAL,
    UNIQUE (ticker_id, scan_date),
    FOREIGN KEY (ticker_id) REFERENCES tickers(id)
);

CREATE TABLE IF NOT EXISTS flags (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    ticker_id INTEGER NOT NULL UNIQUE,
    flag      TEXT    NOT NULL,
    flag_date TEXT    NOT NULL,
    notes     TEXT,
    FOREIGN KEY (ticker_id) REFERENCES tickers(id)
);

CREATE TABLE IF NOT EXISTS holdings (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    ticker_id     INTEGER,
    ticker        TEXT    NOT NULL,
    shares        REAL    NOT NULL,
    avg_buy_price REAL    NOT NULL,
    added_date    TEXT    NOT NULL,
    FOREIGN KEY (ticker_id) REFERENCES tickers(id)
);

CREATE TABLE IF NOT EXISTS scan_state (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_id           TEXT    NOT NULL UNIQUE,
    status            TEXT    NOT NULL DEFAULT 'running',
    total_tickers     INTEGER,
    processed_tickers INTEGER DEFAULT 0,
    last_ticker_id    INTEGER,
    stop_requested    INTEGER DEFAULT 0,
    started_at        TEXT,
    paused_at         TEXT,
    completed_at      TEXT,
    FOREIGN KEY (last_ticker_id) REFERENCES tickers(id)
);

CREATE INDEX IF NOT EXISTS idx_financials_ticker_id ON financials(ticker_id);
CREATE INDEX IF NOT EXISTS idx_financials_scan_date  ON financials(scan_date);
CREATE INDEX IF NOT EXISTS idx_flags_ticker_id        ON flags(ticker_id);
CREATE INDEX IF NOT EXISTS idx_flags_flag             ON flags(flag);
