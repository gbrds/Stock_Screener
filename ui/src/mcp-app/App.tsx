import {
  Drawer,
  DrawerBackdrop,
  DrawerClose,
  DrawerContent,
  DrawerDescription,
  DrawerTitle,
} from "@ui-sdk/react/drawer"
import {
  Pagination,
  PaginationEllipsis,
  PaginationItem,
  PaginationLink,
  PaginationList,
  PaginationNext,
  PaginationPrevious,
} from "@ui-sdk/react/pagination"
import { SegmentedControl, SegmentedControlIndicator, SegmentedControlItem } from "@ui-sdk/react/segmented-control"
import { Toast, ToastClose, ToastDescription, ToastRegion, ToastTitle, toast } from "@ui-sdk/react/toast"
import { useCallback, useEffect, useRef, useState } from "react"
import { fmtDate, stockSummary } from "../shared/format"
import { StockDetail } from "../shared/StockDetail"
import { StockTable } from "../shared/StockTable"
import { FLAGS, SORT_ASCENDING, type FlagFilter, type Stock, type StockList } from "../shared/types"
import { callTool, proposeMessage, useHost } from "./useMcpApp"

const FLAG_LABELS: Record<FlagFilter, string> = {
  BUY_CANDIDATE: "Buy",
  TRAP_DEMOTED: "Trap",
  WATCHLIST: "Watch",
  PASS: "Pass",
  ERROR: "Error",
  ALL: "All",
}

const messageOf = (e: unknown) => (e instanceof Error ? e.message : String(e))

type Query = { flag: string; sort: string; query: string | null; limit: number; offset: number }

const queryOf = (l: StockList): Query => ({ flag: l.flag, sort: l.sort, query: l.query, limit: l.limit, offset: l.offset })

// ── Detail (drawer body, or the whole page when the host pushed a get_stock result) ───────────────────────

function DetailPanel({ sym, initial }: { sym: string; initial?: Stock }) {
  const [stock, setStock] = useState<Stock | null>(initial ?? null)
  const [error, setError] = useState<string | null>(null)
  const [watched, setWatched] = useState<boolean | null>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let live = true
    setError(null)
    // Fetch even when `initial` is given for the watchlist state; refetch the stock only when it is not.
    if (!initial) {
      setStock(null)
      callTool("get_stock", { symbol: sym }).then(
        (p) => live && p.kind === "detail" && setStock(p.stock),
        (e) => live && setError(messageOf(e)),
      )
    }
    callTool("get_watchlist", {}).then(
      (p) => {
        const rows = p.kind === "other" ? (p.structured?.watchlist as { sym: string }[] | undefined) : undefined
        if (live && rows) setWatched(rows.some((r) => r.sym === sym))
      },
      () => {}, // the button simply stays disabled; the stock itself is still readable
    )
    return () => { live = false }
  }, [sym, initial])

  const toggleWatch = async () => {
    if (watched == null) return
    setBusy(true)
    try {
      await callTool(watched ? "remove_from_watchlist" : "add_to_watchlist", { symbol: sym })
      setWatched(!watched)
      toast.success(watched ? `${sym} removed from watchlist` : `${sym} added to watchlist`)
    } catch (e) {
      toast.error("Watchlist not changed", { description: messageOf(e) })
    } finally {
      setBusy(false)
    }
  }

  const askClaude = async () => {
    if (!stock) return
    const text = `Here is my screener data for ${stock.sym}: ${stockSummary(stock)}. What stands out, and is it worth researching further? Please check recent news too.`
    try {
      const { declined } = await proposeMessage(text)
      if (declined) throw new Error("declined")
      toast.info("Prompt added to the chat box", { description: "Press Enter there to send it to Claude." })
    } catch {
      toast.warning("Claude Desktop did not take the message", { description: `Ask Claude about ${stock.sym} in the chat instead.` })
    }
  }

  if (error) return <p className="error-text" role="alert">{error}</p>
  if (!stock) return <p className="muted" aria-live="polite">Loading {sym}…</p>
  return (
    <StockDetail
      stock={stock}
      actions={
        <>
          <button type="button" className="btn" onClick={toggleWatch} disabled={watched == null || busy}>
            {watched == null ? "Watchlist…" : watched ? "✓ On watchlist — remove" : "+ Add to watchlist"}
          </button>
          <button type="button" className="btn btn-go" onClick={askClaude}>Ask Claude about this stock</button>
        </>
      }
    />
  )
}

// ── Page ──────────────────────────────────────────────────────────────────────────────────────────────

export function App() {
  const host = useHost()
  const [list, setList] = useState<StockList | null>(null)
  const [q, setQ] = useState<Query | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const [only, setOnly] = useState<Stock | null>(null) // a get_stock result with no list behind it
  const request = useRef(0)

  // A result pushed by the host replaces whatever is showing, including a now-stale selection.
  useEffect(() => {
    const p = host.incoming?.parsed
    if (!p) return
    request.current++ // any call still in flight belongs to the old view
    setLoading(false)
    if (p.kind === "list") {
      setList(p.list); setQ(queryOf(p.list)); setOnly(null); setSelected(null); setError(null)
    } else if (p.kind === "detail") {
      setError(null)
      if (list) setSelected(p.stock.sym)
      else setOnly(p.stock)
    } else if (p.kind === "error") {
      setError(p.message)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- reacts only to a new push
  }, [host.incoming?.seq])

  const load = useCallback(async (next: Query) => {
    const id = ++request.current
    setQ(next); setLoading(true); setError(null)
    try {
      const args: Record<string, unknown> = { flag: next.flag, sort: next.sort, limit: next.limit, offset: next.offset }
      if (next.query) args.query = next.query
      const p = await callTool("screen_stocks", args)
      if (id !== request.current) return // a newer request or push superseded this one
      if (p.kind === "list") { setList(p.list); setQ(queryOf(p.list)) }
    } catch (e) {
      if (id === request.current) setError(messageOf(e))
    } finally {
      if (id === request.current) setLoading(false)
    }
  }, [])

  if (host.status === "failed") return <main className="page"><p className="error-text" role="alert">Could not connect to Claude: {host.error}</p></main>

  let body: React.ReactNode
  if (only && !list) {
    body = <DetailPanel key={only.sym} sym={only.sym} initial={only} />
  } else if (list && q) {
    const empty = list.data_as_of == null && list.stocks.length === 0 ? "No scan data yet." : "No stocks match this filter."
    const page = Math.floor(q.offset / q.limit) + 1
    body = (
      <>
        <header className="app-head">
          <div>
            <h1>Stock Screener</h1>
            <div className="muted">
              {list.data_as_of ? `Data as of ${fmtDate(list.data_as_of)}` : "No completed scan yet"}
              {list.query ? ` · matching “${list.query}”` : ""}
            </div>
          </div>
          <div className="muted num" aria-live="polite">{loading ? "Loading…" : `${list.total} match${list.total === 1 ? "" : "es"}`}</div>
        </header>

        <SegmentedControl
          aria-label="Filter by flag"
          value={q.flag}
          onValueChange={(v) => v && v !== q.flag && load({ ...q, flag: v, offset: 0 })}
        >
          <SegmentedControlIndicator />
          {FLAGS.map((f) => (
            <SegmentedControlItem key={f} value={f}>{FLAG_LABELS[f]}</SegmentedControlItem>
          ))}
        </SegmentedControl>

        <div className={loading ? "dim" : ""} aria-busy={loading}>
          <StockTable
            stocks={list.stocks}
            sort={q.sort}
            sortAscending={(k) => SORT_ASCENDING.has(k)}
            onSort={(k) => k !== q.sort && load({ ...q, sort: k, offset: 0 })}
            onSelect={(s) => setSelected(s.sym)}
            selectedSym={selected}
            emptyText={empty}
          />
        </div>

        {list.total > q.limit && (
          <Pagination
            aria-label="Pages"
            total={list.total}
            pageSize={q.limit}
            page={page}
            onPageChange={(p) => load({ ...q, offset: (p - 1) * q.limit })}
          >
            <PaginationList>
              {({ items }) => (
                <>
                  <PaginationItem><PaginationPrevious><span data-slot="visually-hidden">Previous page</span></PaginationPrevious></PaginationItem>
                  {items.map((item) => (
                    <PaginationItem key={item}>
                      {typeof item === "number" ? <PaginationLink page={item} /> : <PaginationEllipsis />}
                    </PaginationItem>
                  ))}
                  <PaginationItem><PaginationNext><span data-slot="visually-hidden">Next page</span></PaginationNext></PaginationItem>
                </>
              )}
            </PaginationList>
          </Pagination>
        )}
      </>
    )
  } else {
    body = <p className="muted" aria-live="polite">{error ? "" : host.status === "connecting" ? "Connecting to Claude…" : "Loading…"}</p>
  }

  return (
    <main className="page">
      {error && (
        <div className="error-banner" role="alert">
          <span>{error}</span>
          {q && <button type="button" className="btn" onClick={() => load(q)}>Retry</button>}
        </div>
      )}
      {body}

      <Drawer open={selected !== null} onOpenChange={(open) => !open && setSelected(null)} side="right">
        <DrawerBackdrop />
        <DrawerContent>
          <div className="drawer-bar">
            <DrawerTitle>Stock details</DrawerTitle>
            <DrawerClose>Close</DrawerClose>
          </div>
          <DrawerDescription className="sr-only">Metrics, flag notes and actions for the selected stock.</DrawerDescription>
          {selected && <DetailPanel key={selected} sym={selected} />}
        </DrawerContent>
      </Drawer>

      <ToastRegion side="bottom" align="start">
        {() => (
          <Toast>
            <ToastTitle />
            <ToastDescription />
            <ToastClose aria-label="Dismiss" />
          </Toast>
        )}
      </ToastRegion>
    </main>
  )
}
