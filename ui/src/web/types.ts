// JSON shapes of the Flask /api routes (core/services.py, core/scan_control.py). The stock fields
// themselves are the shared `Stock` type, checked against core.serialize in tests/test_ui_contract.py.

import type { Stock } from "../shared/types"

export type WatchRow = Stock & { note: string | null; added_date: string | null }
export type HoldingRow = Stock & { id: number; shares: number; cost: number; status: Stock["signal"] }

export type ScanRecord = { scan_id: string; status: string; [column: string]: unknown }

export type ScanStats = {
  buy: number
  trap: number
  watch: number
  error: number
  scanned: number
  universe: number
  last_scan: ScanRecord | null
}

export type ScanOverview = { buy: Stock[]; trap: Stock[]; watch: Stock[]; stats: ScanStats }
export type BrowsePage = { rows: Stock[]; total: number }

export type ScanState = {
  active: boolean
  live: boolean
  last?: ScanRecord | null
  scan_id?: string
  status?: "running" | "paused" | string
  processed?: number
  total?: number
  pct?: number
  stop_requested?: boolean
  started_at?: string | null
  paused_at?: string | null
  cur?: string | null
}

export type LogLevel = "info" | "warn" | "err" | "ok"
export type LogLine = { t: string; lvl: LogLevel; msg: string }

// Success replies carry ok:true (plus id / symbol for adds). Failures never get here: api.ts throws.
export type ActionResult = { ok: boolean; id?: number; symbol?: string; reason?: string }

export type ViewId = "scan" | "watch" | "browse" | "holdings" | "status" | "log"
