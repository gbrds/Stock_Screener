import { FlagBadge } from "./FlagBadge"
import { fmtMcap, fmtN, fmtPct, signClass } from "./format"
import type { Stock } from "./types"

type Column = {
  label: string
  /** Server sort key; columns without one are not sortable. */
  sort?: string
  left?: boolean
  render: (s: Stock) => React.ReactNode
}

const COLUMNS: Column[] = [
  { label: "Symbol", left: true, render: (s) => <button type="button" className="sym sym-btn" aria-label={`Details for ${s.sym}`}>{s.sym}</button> },
  { label: "Company", left: true, render: (s) => <span className="co" title={s.name}>{s.name}</span> },
  { label: "Flag", left: true, render: (s) => <FlagBadge flag={s.flag} signal={s.signal} /> },
  { label: "PEG", sort: "peg", render: (s) => fmtN(s.peg) },
  { label: "P/E", sort: "pe", render: (s) => fmtN(s.pe, 1) },
  { label: "EPS CAGR", sort: "eps_cagr", render: (s) => <span className={signClass(s.eps_cagr)}>{fmtPct(s.eps_cagr)}</span> },
  { label: "EPS YoY", render: (s) => <span className={signClass(s.eps_yoy)}>{fmtPct(s.eps_yoy)}</span> },
  { label: "Rev YoY", sort: "rev_yoy", render: (s) => <span className={signClass(s.rev_yoy)}>{fmtPct(s.rev_yoy)}</span> },
  { label: "Mkt cap", sort: "mcap", render: (s) => fmtMcap(s.mcap) },
  { label: "vs 52w high", sort: "from_high", render: (s) => <span className={signClass(s.from_high)}>{fmtPct(s.from_high)}</span> },
]

export type StockTableProps = {
  stocks: Stock[]
  /** Active server sort key, and its fixed direction. */
  sort?: string | null
  sortAscending?: (key: string) => boolean
  /** Called with a column's sort key when its header is pressed. Omit to render plain headers. */
  onSort?: (key: string) => void
  onSelect: (s: Stock) => void
  selectedSym?: string | null
  emptyText?: string
}

export function StockTable({ stocks, sort, sortAscending, onSort, onSelect, selectedSym, emptyText }: StockTableProps) {
  return (
    <div className="table-wrap">
      <table className="data">
        <thead>
          <tr>
            {COLUMNS.map((c) => {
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
                      {c.label}
                      {active && <span className="arr" aria-hidden="true">{ascending ? "▲" : "▼"}</span>}
                    </button>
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
              key={s.sym}
              className={s.signal + (selectedSym === s.sym ? " sel" : "")}
              onClick={() => onSelect(s)}
            >
              {COLUMNS.map((c) => (
                <td key={c.label} className={c.label === "Company" ? "left co-cell" : c.left ? "left" : "num"}>
                  {c.render(s)}
                </td>
              ))}
            </tr>
          ))}
          {!stocks.length && (
            <tr>
              <td colSpan={COLUMNS.length} className="empty">{emptyText ?? "No stocks to show."}</td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  )
}
