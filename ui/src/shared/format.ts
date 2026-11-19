// One home for number formatting. Ported from static/views.jsx (fmtN, fmtPct, fmtMcap, fmtVol, fmtDate).
// Differences from the old code: market cap / revenue / FCF carry a "$" (the plan's `$1.2B`), and
// fmtMoney is new (EPS and cost basis were formatted inline as '$' + fmtN(...)).

import type { Stock } from "./types"

export const DASH = "—"

/** Ratio / plain number with fixed decimals: 1.23 */
export const fmtN = (n: number | null | undefined, d = 2): string =>
  n == null ? DASH : n.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d })

/** Signed percent from a fraction: 0.123 -> +12.3% */
export const fmtPct = (n: number | null | undefined): string =>
  n == null ? DASH : (n > 0 ? "+" : "") + (n * 100).toFixed(1) + "%"

/** Dollar amount from a plain number: $1.23 */
export const fmtMoney = (n: number | null | undefined): string => (n == null ? DASH : "$" + fmtN(n))

/** Large dollar amounts: $1.20T, $1.2B, $340M */
export const fmtMcap = (n: number | null | undefined): string => {
  if (n == null) return DASH
  if (n >= 1e12) return "$" + (n / 1e12).toFixed(2) + "T"
  if (n >= 1e9) return "$" + (n / 1e9).toFixed(1) + "B"
  return "$" + (n / 1e6).toFixed(0) + "M"
}

/** Share volume: 1.2M, 340K */
export const fmtVol = (n: number | null | undefined): string => {
  if (n == null) return DASH
  if (n >= 1e6) return (n / 1e6).toFixed(1) + "M"
  return (n / 1e3).toFixed(0) + "K"
}

/** ISO timestamp or date -> YYYY-MM-DD */
export const fmtDate = (s: string | null | undefined): string => (s ? s.slice(0, 10) : DASH)

/** CSS class for positive / negative numbers (the old tables' `up` / `down`). */
export const signClass = (n: number | null | undefined): string => (n == null || n === 0 ? "" : n > 0 ? "up" : "down")

/** Compact one-paragraph summary of a stock, for a prompt that must carry the numbers with it. */
export function stockSummary(s: Stock): string {
  const parts = [
    `${s.sym} (${s.name}; ${s.sector} / ${s.industry}; ${s.exchange})`,
    `flag ${s.flag ?? "not scanned"}`,
    s.trap_reason ? `trap veto: ${s.trap_reason}` : null,
    `PEG ${fmtN(s.peg)}, forward PEG ${fmtN(s.peg_fwd)}, P/E ${fmtN(s.pe, 1)}`,
    `EPS CAGR ${fmtPct(s.eps_cagr)}, EPS YoY ${fmtPct(s.eps_yoy)}, revenue YoY ${fmtPct(s.rev_yoy)}`,
    `ROE ${fmtPct(s.roe)}, operating margin ${fmtPct(s.op_m)}, debt/equity ${fmtN(s.de)}`,
    `market cap ${fmtMcap(s.mcap)}, ${fmtPct(s.from_high)} vs 52-week high`,
    s.eps_history?.length
      ? "annual EPS newest first: " + s.eps_history.map((v) => (v == null ? DASH : v.toFixed(2))).join(", ")
      : null,
    s.scan_date ? `scanned ${fmtDate(s.scan_date)}` : null,
  ]
  return parts.filter(Boolean).join("; ")
}
