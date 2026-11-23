import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogClose,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@ui-sdk/react/alert-dialog"
import { Progress, ProgressIndicator, ProgressTrack } from "@ui-sdk/react/progress"
import { toast } from "@ui-sdk/react/toast"
import { useState } from "react"
import { api, messageOf } from "../api"
import type { ScanState, ScanStats } from "../types"

type Props = {
  status: ScanState | null
  stats: Partial<ScanStats>
  scanStarting: boolean
  onStart: () => void
  onStop: () => void
  /** Called after a successful wipe or reset so the page re-reads what changed. */
  onChanged: () => void
}

export function ScanStatusView({ status, stats, scanStarting, onStart, onStop, onChanged }: Props) {
  const s = status ?? ({ active: false, live: false } as ScanState)
  const running = !!(s.active && s.status === "running")
  const paused = !!(s.active && s.status === "paused")
  const stopping = !!s.stop_requested
  const showStop = running || scanStarting

  const stateLabel = scanStarting && !running
    ? "Starting…"
    : running ? (stopping ? "Stop requested…" : "Scanning…")
    : paused ? "Scan paused"
    : s.last ? "Idle — last scan complete"
    : "Idle — no scan yet"

  const pct = s.pct || 0
  const processed = s.processed || 0
  const total = s.total || 0
  const last = s.last

  return (
    <div className="scanwrap">
      <div className="scan-card">
        <div className="scan-head">
          <span className="scan-state" role="status">{stateLabel}</span>
          <span className="scan-profile">PEG 0.6–1.0 · NYSE + Nasdaq</span>
          <span className={"live-tag" + (showStop ? " on" : "")}>
            <span className={"dot" + (showStop ? "" : " idle")} />
            {running ? "LIVE" : scanStarting ? "STARTING" : "IDLE"}
          </span>
        </div>

        <div className="scan-now">
          {running && s.cur
            ? <>Evaluating <b>{s.cur}</b></>
            : paused
            ? <span className="dim-text">Halted at {processed.toLocaleString()} / {total.toLocaleString()}. Start to resume.</span>
            : last
            ? <span className="dim-text">Last scan: {last.scan_id} — {last.status}</span>
            : <span className="dim-text">No scan history. Press Start Scan to begin.</span>}
        </div>

        <Progress value={pct} aria-label="Scan progress" className={"scan-progress" + (running ? "" : " idle")}>
          <ProgressTrack>
            <ProgressIndicator />
          </ProgressTrack>
        </Progress>

        <div className="scan-row">
          <div className="scan-counts">
            <div className="scan-count">
              <div className="v num">{processed.toLocaleString()}<span className="faint">/{total.toLocaleString()}</span></div>
              <div className="k">Evaluated</div>
            </div>
            <div className="scan-count">
              <div className="v num" style={{ color: "var(--green)" }}>{stats.buy || 0}</div>
              <div className="k">Buy Cands</div>
            </div>
            <div className="scan-count">
              <div className="v num" style={{ color: "var(--yellow)" }}>{stats.watch || 0}</div>
              <div className="k">Watchlist</div>
            </div>
            <div className="scan-count">
              <div className="v num">{pct}<span className="faint">%</span></div>
              <div className="k">Progress</div>
            </div>
          </div>
          {showStop
            ? <button type="button" className="btn btn-stop" onClick={onStop} disabled={stopping}>
                <span className="btn-sq" /> {stopping ? "STOPPING…" : "STOP SCAN"}
              </button>
            : <button type="button" className="btn btn-go" onClick={onStart} disabled={scanStarting}>
                {scanStarting ? "⟳ Starting…" : "▶ START SCAN"}
              </button>}
        </div>

        <div className="scan-meta">
          <div>batch size · <b>5 tickers</b></div>
          <div>sleep interval · <b>12–18 s</b></div>
          <div>data source · <b>yfinance</b></div>
          <div>peg range · <b>0.6 – 1.0</b></div>
          <div>min market cap · <b>$300 M</b></div>
          <div>min avg volume · <b>100 K</b></div>
        </div>
      </div>

      <WipeScanCard disabled={running} onWiped={onChanged} />
      <ResetScanCard onReset={onChanged} />
    </div>
  )
}

function ResetScanCard({ onReset }: { onReset: () => void }) {
  const [resetting, setResetting] = useState(false)
  const doReset = async () => {
    setResetting(true)
    try {
      await api.resetScan()
      toast.success("Scan marked complete")
      onReset()
    } catch (e) {
      toast.error("Could not reset the scan", { description: messageOf(e) })
    } finally {
      setResetting(false)
    }
  }
  return (
    <div className="scan-card action-card">
      <div className="action-text">
        <div className="action-title">Reset Stuck Scan</div>
        <div className="action-desc">
          Marks the current scan as complete without deleting any data. Use if the scanner process was killed externally.
        </div>
      </div>
      <button type="button" className="btn btn-xs" onClick={doReset} disabled={resetting}
              title="Marks the stuck scan row as complete. Keeps all financials, flags, watchlist and holdings.">
        {resetting ? "Resetting…" : "Reset scan"}
      </button>
    </div>
  )
}

function WipeScanCard({ disabled, onWiped }: { disabled: boolean; onWiped: () => void }) {
  const [open, setOpen] = useState(false)

  // Runs while the confirm button shows its pending state. Errors are reported here so the dialog closes.
  const wipe = async () => {
    try {
      await api.wipeScan()
      toast.success("Scan data wiped")
      onWiped()
    } catch (e) {
      toast.error("Could not wipe the scan data", { description: messageOf(e) })
    }
  }

  return (
    <div className="scan-card action-card">
      <div className="action-text">
        <div className="action-title">Wipe Scan Data</div>
        <div className="action-desc">Clears all financials, flags and scan history. Keeps tickers, watchlist and holdings.</div>
      </div>
      <AlertDialog open={open} onOpenChange={setOpen}>
        <AlertDialogTrigger className="btn btn-xs" disabled={disabled}
                            title="Deletes all financials, flags and scan history. Watchlist and holdings are kept. Cannot be undone.">
          Wipe data
        </AlertDialogTrigger>
        <AlertDialogBackdrop />
        <AlertDialogContent className="entry-dialog">
          <AlertDialogTitle>Wipe all scan data?</AlertDialogTitle>
          <AlertDialogDescription>
            This deletes every financial, flag and scan-history record. Your tickers, watchlist and holdings are kept.
            It cannot be undone; a full scan is needed to fill the lists again.
          </AlertDialogDescription>
          <div className="dialog-actions">
            <AlertDialogClose className="btn">Cancel</AlertDialogClose>
            <AlertDialogClose className="btn btn-stop" value="confirm" action={wipe}>Confirm wipe</AlertDialogClose>
          </div>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  )
}
