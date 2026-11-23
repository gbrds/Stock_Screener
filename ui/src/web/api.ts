// The ONLY place the dashboard calls fetch. Every non-GET sends `X-Screener: 1`: Flask rejects non-GET
// /api/* requests without it. A custom header forces a CORS preflight, which the server never grants,
// so a form post or fetch from another site cannot reach the destructive routes (plan item B11).

import type {
  ActionResult,
  BrowsePage,
  HoldingRow,
  LogLine,
  ScanOverview,
  ScanState,
  WatchRow,
} from "./types"
import type { Stock } from "../shared/types"

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

export const EXPORT_CSV_URL = "/api/scan/export.csv"

async function request<T>(method: "GET" | "POST" | "DELETE", path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = {}
  if (method !== "GET") headers["X-Screener"] = "1"
  if (body !== undefined) headers["Content-Type"] = "application/json"
  let res: Response
  try {
    res = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) })
  } catch {
    throw new ApiError("Could not reach the server", 0)
  }
  let data: unknown = null
  try {
    data = await res.json()
  } catch {
    // not JSON; fall through to the status check
  }
  if (!res.ok) {
    const d = (data ?? {}) as { error?: string; reason?: string }
    throw new ApiError(d.error ?? d.reason ?? `Request failed (${res.status})`, res.status)
  }
  return data as T
}

const get = <T>(path: string) => request<T>("GET", path)
const post = <T>(path: string, body?: unknown) => request<T>("POST", path, body)

export const api = {
  scan: () => get<ScanOverview>("/api/scan"),
  status: () => get<ScanState>("/api/status"),
  log: () => get<LogLine[]>("/api/log"),
  watchlist: () => get<WatchRow[]>("/api/watchlist"),
  holdings: () => get<HoldingRow[]>("/api/holdings"),
  ticker: (sym: string) => get<Stock>("/api/ticker/" + encodeURIComponent(sym)),
  browse: (p: { flag: string; q: string; limit: number; offset: number }) => {
    const params = new URLSearchParams({ limit: String(p.limit), offset: String(p.offset) })
    if (p.flag && p.flag !== "ALL") params.set("flag", p.flag)
    if (p.q.trim()) params.set("q", p.q.trim())
    return get<BrowsePage>("/api/browse?" + params)
  },

  addWatch: (ticker: string, note: string | null) => post<ActionResult>("/api/watchlist", { ticker, note }),
  removeWatch: (sym: string) => request<ActionResult>("DELETE", "/api/watchlist/" + encodeURIComponent(sym)),
  addHolding: (ticker: string, shares: number, avgBuyPrice: number) =>
    post<ActionResult>("/api/holdings", { ticker, shares, avg_buy_price: avgBuyPrice }),
  deleteHolding: (id: number) => request<ActionResult>("DELETE", `/api/holdings/${id}`),

  startScan: () => post<ActionResult>("/api/start"),
  stopScan: () => post<ActionResult>("/api/stop"),
  scanHoldings: () => post<ActionResult>("/api/scan-holdings"),
  resetScan: () => post<ActionResult>("/api/reset-scan"),
  wipeScan: () => post<ActionResult>("/api/wipe"),
}

export const messageOf = (e: unknown) => (e instanceof Error ? e.message : String(e))
