import type { ReactNode } from "react"
import type { HoldingRow, ScanStats } from "./types"

type StatProps = {
  label: string
  value: ReactNode
  sub: ReactNode
  valueColor?: string
  valueSize?: number
  subColor?: string
  subClass?: string
}

function Stat({ label, value, sub, valueColor, valueSize, subColor = "var(--text-faint)", subClass }: StatProps) {
  return (
    <div className="stat">
      <div className="stat-label">{label}</div>
      <div className="stat-val" style={{ color: valueColor, fontSize: valueSize }}>{value}</div>
      <div className={"stat-sub" + (subClass ? " " + subClass : "")} style={subClass ? undefined : { color: subColor }}>{sub}</div>
    </div>
  )
}

export function ScanStrip({ stats }: { stats: Partial<ScanStats> }) {
  const n = (v: number | undefined) => (v ?? 0).toLocaleString()
  return (
    <div className="strip">
      <Stat label="Universe" value={n(stats.universe)} sub="NYSE + Nasdaq" />
      <Stat label="Scanned" value={n(stats.scanned)} sub="with financials" />
      <Stat label="Buy Candidates" value={stats.buy || 0} valueColor="var(--green)" sub="PEG 0.6–1.0, all criteria" subClass="up" />
      <Stat label="Trap-demoted" value={stats.trap || 0} valueColor="var(--red)" sub="vetoed: falling earnings" subColor="var(--red)" />
      <Stat label="Watchlist" value={stats.watch || 0} valueColor="var(--yellow)" sub="PEG in range, partial" subColor="var(--yellow)" />
      <Stat label="Errors" value={stats.error || 0} valueColor="var(--text-dim)" sub="no data from yfinance" />
    </div>
  )
}

export function HoldingsStrip({ rows }: { rows: HoldingRow[] }) {
  const totalCost = rows.reduce((a, x) => a + (x.shares || 0) * (x.cost || 0), 0)
  const top = rows.reduce<HoldingRow | null>((best, x) => (!best || (x.shares || 0) > (best.shares || 0) ? x : best), null)
  return (
    <div className="strip">
      <Stat label="Positions" value={rows.length} sub="tracked holdings" />
      <Stat label="Cost Basis" value={`$${(totalCost / 1000).toFixed(1)}k`} sub="invested" />
      <Stat label="Largest" value={top ? top.sym : "—"} valueSize={15} sub={top ? top.shares + " shares" : ""} />
      <Stat
        label="Buy / Watch"
        valueSize={15}
        value={
          <>
            <span style={{ color: "var(--green)" }}>{rows.filter((x) => x.status === "buy").length}</span>
            <span style={{ color: "var(--text-faint)", fontSize: 12, margin: "0 4px" }}>/</span>
            <span style={{ color: "var(--yellow)" }}>{rows.filter((x) => x.status === "watch").length}</span>
          </>
        }
        sub="screener signals"
      />
    </div>
  )
}
