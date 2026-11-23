import { useCallback, useEffect, useState } from "react"
import { api } from "./api"
import { ICONS, SearchIcon } from "./icons"
import type { ScanState, ViewId } from "./types"

const NAV: { id: ViewId; label: string }[] = [
  { id: "scan", label: "Market Scan" },
  { id: "watch", label: "Watchlist" },
  { id: "browse", label: "Browse All" },
  { id: "holdings", label: "Holdings" },
  { id: "status", label: "Scan Status" },
  { id: "log", label: "Scan Log" },
]

const STATUS_POLL_MS = 3000

function Clock() {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), 1000)
    return () => clearInterval(id)
  }, [])
  return <>{now.toLocaleTimeString("en-US", { hour12: false })}</>
}

export function App() {
  const [view, setView] = useState<ViewId>("scan")
  const [query, setQuery] = useState("")
  const [status, setStatus] = useState<ScanState | null>(null)

  const fetchStatus = useCallback(
    () => api.status().then(setStatus).catch(() => {}),
    [],
  )

  useEffect(() => {
    fetchStatus()
    const id = setInterval(fetchStatus, STATUS_POLL_MS)
    return () => clearInterval(id)
  }, [fetchStatus])

  const running = !!(status && status.active && status.status === "running")
  const scanPct = status?.pct ?? 0
  const showSearch = view === "scan" || view === "watch" || view === "holdings" || view === "browse"
  const current = NAV.find((n) => n.id === view)!

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">S</div>
          <div className="brand-text">
            <div className="brand-name">SCREENER</div>
            <div className="brand-sub">terminal · PEG</div>
          </div>
        </div>
        <nav className="nav" aria-label="Views">
          <div className="nav-label">Views</div>
          {NAV.map((n) => (
            <button
              key={n.id}
              type="button"
              className={"nav-item" + (view === n.id ? " active" : "")}
              aria-current={view === n.id ? "page" : undefined}
              onClick={() => setView(n.id)}
            >
              {ICONS[n.id]}
              <span className="nav-text">{n.label}</span>
              {n.id === "status" && running && <span className="nav-badge green">{scanPct}%</span>}
            </button>
          ))}
        </nav>
        <div className="sidebar-foot">
          <span className={"dot" + (running ? " live" : "")} />
          <span className="foot-text">{running ? "scanning…" : "screener ready"}</span>
        </div>
      </aside>

      <main className="main">
        <header className="topbar">
          <div>
            <h1 className="view-title">{current.label}</h1>
            <div className="view-sub">{running ? `scanning · ${scanPct}%` : "idle"}</div>
          </div>
          <div className="topbar-spacer" />
          {showSearch && (
            <div className="search">
              <SearchIcon />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="filter symbol / sector…"
                aria-label="Filter by symbol or sector"
              />
            </div>
          )}
          <div className="meta-pill">
            <span className="dot" />
            <Clock />
          </div>
        </header>
        <div className="content">
          <div className="empty">{current.label} is not ported yet.</div>
        </div>
      </main>
    </div>
  )
}
