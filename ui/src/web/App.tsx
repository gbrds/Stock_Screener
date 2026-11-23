import { Toast, ToastClose, ToastDescription, ToastRegion, ToastTitle, toast } from "@ui-sdk/react/toast"
import { useCallback, useEffect, useRef, useState } from "react"
import type { Stock } from "../shared/types"
import { AddHoldingDialog } from "./AddHoldingDialog"
import { AddWatchDialog } from "./AddWatchDialog"
import { api, EXPORT_CSV_URL, messageOf } from "./api"
import { DetailDrawer } from "./DetailDrawer"
import { ICONS, SearchIcon } from "./icons"
import { HoldingsStrip, ScanStrip } from "./Strips"
import type { HoldingRow, LogLine, ScanState, ScanStats, ViewId, WatchRow } from "./types"
import { useBrowse } from "./useBrowse"
import { Browse } from "./views/Browse"
import { Holdings } from "./views/Holdings"
import { MarketScan } from "./views/MarketScan"
import { ScanLog } from "./views/ScanLog"
import { ScanStatusView } from "./views/ScanStatusView"
import { Watchlist } from "./views/Watchlist"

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
  const [sel, setSel] = useState<Stock | HoldingRow | null>(null)
  const [buyRows, setBuyRows] = useState<Stock[]>([])
  const [nearMissRows, setNearMissRows] = useState<Stock[]>([]) // the screener's WATCHLIST flag
  const [stats, setStats] = useState<Partial<ScanStats>>({})
  const [watchRows, setWatchRows] = useState<WatchRow[]>([]) // the user's watchlist
  const [watchDialog, setWatchDialog] = useState<string | null>(null) // null = closed, otherwise the prefilled symbol
  const [holdings, setHoldings] = useState<HoldingRow[]>([])
  const [holdingDialog, setHoldingDialog] = useState(false)
  const [holdingsRefreshing, setHoldingsRefreshing] = useState(false)
  const [logLines, setLogLines] = useState<LogLine[]>([])
  const [scanStarting, setScanStarting] = useState(false)
  const browse = useBrowse(view === "browse", query)

  const fetchLog = useCallback(() => api.log().then(setLogLines).catch(() => {}), [])
  const fetchScan = useCallback(
    () =>
      api.scan()
        .then((d) => { setBuyRows(d.buy || []); setNearMissRows(d.watch || []); setStats(d.stats || {}) })
        .catch(() => {}),
    [],
  )

  const fetchWatchlist = useCallback(() => api.watchlist().then(setWatchRows).catch(() => {}), [])

  const removeWatch = useCallback(async (sym: string) => {
    try {
      await api.removeWatch(sym)
      toast.success(`${sym} removed from the watchlist`)
    } catch (e) {
      toast.error("Could not remove " + sym, { description: messageOf(e) })
    }
    fetchWatchlist()
  }, [fetchWatchlist])

  const fetchHoldings = useCallback(() => api.holdings().then(setHoldings).catch(() => {}), [])

  const deleteHolding = useCallback(async (row: HoldingRow) => {
    try {
      await api.deleteHolding(row.id)
      toast.success(`${row.sym} holding removed`)
    } catch (e) {
      toast.error("Could not remove " + row.sym, { description: messageOf(e) })
    }
    fetchHoldings()
  }, [fetchHoldings])

  // The refresh runs in a background process with no scan row to watch, so (as before) re-read the list
  // every 5 s and re-enable the button after an estimated duration.
  const refreshHoldings = async () => {
    if (holdingsRefreshing) return
    setHoldingsRefreshing(true)
    try {
      await api.scanHoldings()
    } catch (e) {
      setHoldingsRefreshing(false)
      toast.error("Could not refresh holdings", { description: messageOf(e) })
      return
    }
    toast.info("Refreshing your holdings", { description: "New numbers appear here as each one finishes." })
    const estimateMs = Math.max(8000, (holdings.length || 1) * 18000 + 8000)
    const poll = setInterval(fetchHoldings, 5000)
    setTimeout(() => { clearInterval(poll); fetchHoldings(); setHoldingsRefreshing(false) }, estimateMs)
  }

  // Poll the status every 3 s; refresh the visible data while a scan runs and once when it ends.
  const wasActive = useRef(false)
  const onStatus = useRef<(s: ScanState) => void>(() => {})
  onStatus.current = (s) => {
    setStatus(s)
    const isActive = !!(s.active && s.status === "running")
    const ended = wasActive.current && !isActive
    wasActive.current = isActive
    if (isActive) setScanStarting(false)
    if (isActive || ended) { fetchScan(); fetchLog() }
    if (ended) setScanStarting(false)
    if (isActive && view === "browse") browse.refresh()
  }
  const pollStatus = useCallback(() => api.status().then((s) => onStatus.current(s)).catch(() => {}), [])

  useEffect(() => {
    fetchScan()
    fetchWatchlist()
    fetchHoldings()
    fetchLog()
    pollStatus()
    const id = setInterval(pollStatus, STATUS_POLL_MS)
    return () => clearInterval(id)
  }, [fetchScan, fetchWatchlist, fetchHoldings, fetchLog, pollStatus])

  // After Start, poll every 500 ms (up to 15 s) until the scan shows up as running.
  const fastPoll = useRef<ReturnType<typeof setInterval> | null>(null)
  const startScan = async () => {
    setScanStarting(true)
    if (fastPoll.current) clearInterval(fastPoll.current)
    let ticks = 0
    fastPoll.current = setInterval(() => {
      pollStatus()
      ticks++
      if (ticks >= 30 || wasActive.current) {
        if (fastPoll.current) clearInterval(fastPoll.current)
        setScanStarting(false)
      }
    }, 500)
    try {
      await api.startScan()
    } catch (e) {
      if (fastPoll.current) clearInterval(fastPoll.current)
      setScanStarting(false)
      toast.error("Could not start the scan", { description: messageOf(e) })
    }
  }

  const stopScan = async () => {
    try {
      await api.stopScan()
      toast.info("Stop requested", { description: "The scan halts after the current batch." })
      setTimeout(pollStatus, 400)
    } catch (e) {
      toast.error("Could not stop the scan", { description: messageOf(e) })
    }
  }

  // After a wipe or reset: re-read everything the scan owns.
  const scanChanged = () => {
    setScanStarting(false)
    pollStatus()
    fetchScan()
    fetchLog()
  }

  // Refresh a view's data when it is opened.
  useEffect(() => {
    if (view === "scan") fetchScan()
    if (view === "watch") fetchWatchlist()
    if (view === "holdings") fetchHoldings()
    if (view === "log") fetchLog()
  }, [view, fetchScan, fetchWatchlist, fetchHoldings, fetchLog])

  const running = !!(status && status.active && status.status === "running")
  const scanPct = status?.pct ?? 0
  const showSearch = view === "scan" || view === "watch" || view === "holdings" || view === "browse"
  const current = NAV.find((n) => n.id === view)!
  const subtitles: Partial<Record<ViewId, string>> = {
    scan: `${buyRows.length} buy · ${nearMissRows.length} near miss · sorted by PEG`,
    watch: `${watchRows.length} pinned · user curated`,
    holdings: `${holdings.length} positions`,
    status: running ? `scanning · ${scanPct}%` : "idle",
    log: `${logLines.length} entries`,
    browse: `${browse.total.toLocaleString()} matching · page ${browse.page + 1} of ${browse.totalPages} · sorted by PEG`,
  }
  const sub = subtitles[view] ?? (running ? `scanning · ${scanPct}%` : "idle")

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
              {n.id === "scan" && buyRows.length > 0 && <span className="nav-badge green">{buyRows.length}</span>}
              {n.id === "watch" && watchRows.length > 0 && <span className="nav-badge">{watchRows.length}</span>}
              {n.id === "holdings" && holdings.length > 0 && <span className="nav-badge">{holdings.length}</span>}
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
            <div className="view-sub">{sub}</div>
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
          {view === "scan" && (
            <a className="btn btn-sm" href={EXPORT_CSV_URL} download title="Download all candidates with full financials as CSV.">
              ⬇ Export CSV
            </a>
          )}
          {view === "watch" && (
            <button type="button" className="btn btn-sm" onClick={() => setWatchDialog("")}>+ Add to Watchlist</button>
          )}
          {view === "holdings" && (
            <>
              <button type="button" className="btn btn-sm" onClick={refreshHoldings} disabled={holdingsRefreshing}
                      title="Re-pull financials and flags for your holdings only.">
                {holdingsRefreshing ? "↻ Refreshing…" : "↻ Refresh data"}
              </button>
              <button type="button" className="btn btn-sm" onClick={() => setHoldingDialog(true)}>+ Add Holding</button>
            </>
          )}
          <div className="meta-pill">
            <span className="dot" />
            <Clock />
          </div>
        </header>
        {view === "scan" && <ScanStrip stats={stats} />}
        {view === "holdings" && <HoldingsStrip rows={holdings} />}

        <div className="content">
          {view === "scan" && (
            <MarketScan rows={[...buyRows, ...nearMissRows]} query={query} onSelect={setSel} selectedSym={sel?.sym} />
          )}
          {view === "watch" && (
            <Watchlist rows={watchRows} query={query} onSelect={setSel} selectedSym={sel?.sym} onRemove={removeWatch} />
          )}
          {view === "holdings" && (
            <Holdings rows={holdings} query={query} onSelect={setSel} selectedSym={sel?.sym} onDelete={deleteHolding} />
          )}
          {view === "browse" && (
            <Browse
              rows={browse.rows} total={browse.total} flag={browse.flag} onFlag={browse.setFlag}
              page={browse.page} totalPages={browse.totalPages} onPage={browse.setPage}
              onSelect={setSel} selectedSym={sel?.sym}
            />
          )}
          {view === "status" && (
            <ScanStatusView status={status} stats={stats} scanStarting={scanStarting} onStart={startScan} onStop={stopScan} onChanged={scanChanged} />
          )}
          {view === "log" && <ScanLog lines={logLines} />}
        </div>
      </main>

      <DetailDrawer
        row={sel}
        watchedSyms={watchRows.map((r) => r.sym)}
        onClose={() => setSel(null)}
        onAddWatch={(sym) => { setSel(null); setWatchDialog(sym) }}
      />

      {watchDialog !== null && (
        <AddWatchDialog prefill={watchDialog} onClose={() => setWatchDialog(null)} onAdded={fetchWatchlist} />
      )}

      {holdingDialog && <AddHoldingDialog onClose={() => setHoldingDialog(false)} onAdded={fetchHoldings} />}

      <ToastRegion side="bottom" align="end">
        {() => (
          <Toast>
            <ToastTitle />
            <ToastDescription />
            <ToastClose aria-label="Dismiss" />
          </Toast>
        )}
      </ToastRegion>
    </div>
  )
}
