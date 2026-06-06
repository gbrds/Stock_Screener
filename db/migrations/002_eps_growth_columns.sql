-- Migration 002 — add alternative EPS growth reference columns

ALTER TABLE financials ADD COLUMN eps_growth_cagr REAL;
ALTER TABLE financials ADD COLUMN eps_growth_avg  REAL;
