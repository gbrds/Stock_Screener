import { useState } from "react"
import type { LogLevel, LogLine } from "../types"

const LEVELS: ("all" | LogLevel)[] = ["all", "info", "warn", "err", "ok"]

export function ScanLog({ lines }: { lines: LogLine[] }) {
  const [filter, setFilter] = useState<"all" | LogLevel>("all")
  const rows = lines.filter((l) => filter === "all" || l.lvl === filter)
  return (
    <div>
      <div className="logfilter">
        <span className="filter-label">FILTER</span>
        {LEVELS.map((lv) => (
          <button key={lv} type="button" className={"chip" + (filter === lv ? " on" : "")} aria-pressed={filter === lv} onClick={() => setFilter(lv)}>
            {lv.toUpperCase()}
          </button>
        ))}
        <span className="browse-count">{rows.length} lines</span>
      </div>
      {rows.length === 0 && <div className="empty">No log entries yet.</div>}
      {rows.map((l, i) => (
        <div key={i} className={"logline " + l.lvl}>
          <span className="ts">{l.t}</span>
          <span className={"loglvl " + l.lvl}>{l.lvl}</span>
          <span className="msg">{l.msg}</span>
        </div>
      ))}
    </div>
  )
}
