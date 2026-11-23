// Dashboard table columns, ported from the per-view <Th>/<td> lists in static/views.jsx. Sort keys are
// field names (the sort is client-side). Colour thresholds (PEG 0.6–1.0 green, D/E above 1.5 yellow)
// are the old ones. Column<Stock> is assignable to Column<HoldingRow> etc., so views mix freely.

import type { ReactNode } from "react"
import { fmtMcap, fmtN, fmtPct, fmtVol, signClass } from "../shared/format"
import type { Column } from "../shared/StockTable"

const colored = (value: ReactNode, color?: string) => (color ? <span style={{ color }}>{value}</span> : value)

export const COL = {
  dot: { label: "Signal", hideLabel: true, left: true, cellClass: "sigcell", render: (s) => <span className={"sigdot " + s.signal} /> },
  sym: { label: "Symbol", sort: "sym", left: true, render: (s) => <button type="button" className="sym sym-btn" aria-label={`Details for ${s.sym}`}>{s.sym}</button> },
  name: { label: "Company", sort: "name", left: true, cellClass: "co-cell", render: (s) => <span className="co" title={s.name}>{s.name}</span> },
  sector: { label: "Sector", sort: "sector", left: true, render: (s) => <span className="sector-tag">{s.sector}</span> },
  peg: {
    label: "PEG", sort: "peg",
    render: (s) => colored(fmtN(s.peg), s.peg != null && s.peg >= 0.6 && s.peg <= 1.0 ? "var(--green)" : undefined),
  },
  pe: { label: "P/E", sort: "pe", render: (s) => fmtN(s.pe, 1) },
  epsTtm: { label: "EPS TTM", sort: "eps_ttm", render: (s) => fmtN(s.eps_ttm) },
  epsYoy: { label: "EPS YoY", sort: "eps_yoy", render: (s) => <span className={signClass(s.eps_yoy)}>{fmtPct(s.eps_yoy)}</span> },
  epsCagr: { label: "EPS CAGR", sort: "eps_cagr", render: (s) => <span className={signClass(s.eps_cagr)}>{fmtPct(s.eps_cagr)}</span> },
  revYoy: { label: "Rev YoY", sort: "rev_yoy", render: (s) => <span className={signClass(s.rev_yoy)}>{fmtPct(s.rev_yoy)}</span> },
  mcap: { label: "Mkt Cap", sort: "mcap", render: (s) => fmtMcap(s.mcap) },
  volume: { label: "Volume", sort: "volume", render: (s) => fmtVol(s.volume) },
  de: {
    label: "D/E", sort: "de",
    render: (s) => colored(fmtN(s.de), s.de != null && s.de > 1.5 ? "var(--yellow)" : undefined),
  },
} satisfies Record<string, Column>

export const SCAN_COLUMNS: Column[] = [
  COL.dot, COL.sym, COL.name, COL.sector, COL.peg, COL.pe, COL.epsYoy, COL.epsCagr, COL.revYoy, COL.mcap, COL.volume, COL.de,
]
