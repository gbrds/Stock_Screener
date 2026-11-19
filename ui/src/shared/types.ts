// Mirrors core/serialize.stock_dict. tests/test_ui_contract.py checks that every key in
// stock-keys.json (itself checked against the Python key set) is declared below.

export type Signal = "buy" | "trap" | "watch" | "none"

export type Stock = {
  sym: string
  name: string
  sector: string
  industry: string
  exchange: string
  flag: string | null
  signal: Signal
  notes: string | null
  flag_date: string | null
  scan_date: string | null
  peg: number | null
  peg_fwd: number | null
  pe: number | null
  eps_ttm: number | null
  eps_yoy: number | null
  eps_cagr: number | null
  eps_avg: number | null
  rev_yoy: number | null
  rev_ttm: number | null
  fcf_conv: number | null
  roe: number | null
  roa: number | null
  gross_m: number | null
  op_m: number | null
  fcf: number | null
  nd_ebitda: number | null
  de: number | null
  from_high: number | null
  mcap: number | null
  volume: number | null
  trap_flag: number | null
  eps_history: (number | null)[] | null
  trap_reason: string | null
}

// structuredContent of the screen_stocks tool (mcp_server.screen_stocks).
export type StockList = {
  stocks: Stock[]
  total: number
  flag: string
  sort: string
  query: string | null
  limit: number
  offset: number
  last_completed_scan: string | null
  data_as_of: string | null
}

export const FLAGS = ["BUY_CANDIDATE", "TRAP_DEMOTED", "WATCHLIST", "PASS", "ERROR", "ALL"] as const
export type FlagFilter = (typeof FLAGS)[number]

// Sort keys the server accepts (core.services). Direction is fixed per key by the server.
export const SORT_KEYS = ["peg", "pe", "mcap", "eps_cagr", "rev_yoy", "from_high"] as const
export type SortKey = (typeof SORT_KEYS)[number]
export const SORT_ASCENDING: ReadonlySet<string> = new Set(["peg", "pe"])
