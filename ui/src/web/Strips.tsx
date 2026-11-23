import type { ReactNode } from "react"
import type { ScanStats } from "./types"

type StatProps = { label: string; value: ReactNode; sub: ReactNode; valueColor?: string; subColor?: string; subClass?: string }

function Stat({ label, value, sub, valueColor, subColor = "var(--text-faint)", subClass }: StatProps) {
  return (
    <div className="stat">
      <div className="stat-label">{label}</div>
      <div className="stat-val" style={{ color: valueColor }}>{value}</div>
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
