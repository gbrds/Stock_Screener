import type { ReactNode } from "react"
import { FlagBadge } from "./FlagBadge"
import { fmtMcap, fmtN, fmtPct, signClass } from "./format"
import type { Stock } from "./types"

export type Column<T extends Stock = Stock> = {
  label: string
  /** Sort key (a server key in the MCP App, a field name in the dashboard); columns without one are not sortable. */
  sort?: string
  left?: boolean
  /** Extra class on the cell, e.g. "co-cell" for the truncating company column. */
  cellClass?: string
  /** Keep the header text for screen readers only (for icon-only columns). */
  hideLabel?: boolean
  render: (s: T) => ReactNode
}

const COLUMNS: Column[] = [
  { label: "Symbol", left: true, render: (s) => <button type="button" className="sym sym-btn" aria-label={`Details for ${s.sym}`}>{s.sym}</button> },
  { label: "Company", left: true, cellClass: "co-cell", render: (s) => <span className="co" title={s.name}>{s.name}</span> },
  { label: "Flag", left: true, render: (s) => <FlagBadge flag={s.flag} signal={s.signal} /> },
  { label: "PEG", sort: "peg", render: (s) => fmtN(s.peg) },
  { label: "P/E", sort: "pe", render: (s) => fmtN(s.pe, 1) },
  { label: "EPS CAGR", sort: "eps_cagr", render: (s) => <span className={signClass(s.eps_cagr)}>{fmtPct(s.eps_cagr)}</span> },
  { label: "EPS YoY", render: (s) => <span className={signClass(s.eps_yoy)}>{fmtPct(s.eps_yoy)}</span> },
  { label: "Rev YoY", sort: "rev_yoy", render: (s) => <span className={signClass(s.rev_yoy)}>{fmtPct(s.rev_yoy)}</span> },
  { label: "Mkt cap", sort: "mcap", render: (s) => fmtMcap(s.mcap) },
  { label: "vs 52w high", sort: "from_high", render: (s) => <span className={signClass(s.from_high)}>{fmtPct(s.from_high)}</span> },
]

export type StockTableProps<T extends Stock = Stock> = {
  stocks: T[]
  /** Defaults to the MCP App's list columns. */
  columns?: Column<T>[]
  /** Defaults to the symbol; pass one when a symbol can repeat (two holdings of the same ticker). */
  rowKey?: (s: T) => string | number
  /** Active server sort key, and its fixed direction. */
  sort?: string | null
  sortAscending?: (key: string) => boolean
  /** Called with a column's sort key when its header is pressed. Omit to render plain headers. */
  onSort?: (key: string) => void
  onSelect: (s: T) => void
  selectedSym?: string | null
  emptyText?: string
}

export function StockTable<T extends Stock = Stock>({
  stocks, columns, rowKey, sort, sortAscending, onSort, onSelect, selectedSym, emptyText,
}: StockTableProps<T>) {
  const COLS = (columns ?? (COLUMNS as unknown as Column<T>[]))
  return (
    <div className="table-wrap">
      <table className="data">
        <thead>
          <tr>
            {COLS.map((c) => {
              const active = !!c.sort && c.sort === sort
              const ascending = c.sort && sortAscending ? sortAscending(c.sort) : false
              return (
                <th
                  key={c.label}
                  className={c.left ? "left" : ""}
                  aria-sort={active ? (ascending ? "ascending" : "descending") : undefined}
                >
                  {c.sort && onSort ? (
                    <button type="button" className="th-btn" onClick={() => onSort(c.sort!)}>
                      {c.hideLabel ? <span className="sr-only">{c.label}</span> : c.label}
                      {active && <span className="arr" aria-hidden="true">{ascending ? "▲" : "▼"}</span>}
                    </button>
                  ) : c.hideLabel ? (
                    <span className="sr-only">{c.label}</span>
                  ) : (
                    c.label
                  )}
                </th>
              )
            })}
          </tr>
        </thead>
        <tbody>
          {stocks.map((s) => (
            <tr
              key={rowKey ? rowKey(s) : s.sym}
              className={s.signal + (selectedSym === s.sym ? " sel" : "")}
              onClick={() => onSelect(s)}
            >
              {COLS.map((c) => (
                <td key={c.label} className={[c.left ? "left" : "num", c.cellClass].filter(Boolean).join(" ")}>
                  {c.render(s)}
                </td>
              ))}
            </tr>
          ))}
          {!stocks.length && (
            <tr>
              <td colSpan={COLS.length} className="empty">{emptyText ?? "No stocks to show."}</td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  )
}
