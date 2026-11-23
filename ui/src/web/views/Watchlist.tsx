import { useMemo } from "react"
import { StockTable, type Column } from "../../shared/StockTable"
import { COL } from "../columns"
import type { WatchRow } from "../types"
import { useSort } from "../useSort"

const STATUS_LABELS: Record<string, string> = {
  BUY_CANDIDATE: "Buy", TRAP_DEMOTED: "Trap", WATCHLIST: "Near miss", PASS: "Pass", ERROR: "Error", UNSCANNED: "Not scanned",
}
const STATUS_COLORS: Record<string, string> = {
  BUY_CANDIDATE: "var(--green)", TRAP_DEMOTED: "var(--red)", WATCHLIST: "var(--yellow)", PASS: "var(--text-dim)", ERROR: "var(--red)", UNSCANNED: "var(--text-faint)",
}

type Props = {
  rows: WatchRow[]
  query: string
  onSelect: (s: WatchRow) => void
  selectedSym?: string | null
  onRemove: (sym: string) => void
}

export function Watchlist({ rows, query, onSelect, selectedSym, onRemove }: Props) {
  const { sort, onSort, sortRows, sortAscending } = useSort("added_date", "desc")

  const columns = useMemo<Column<WatchRow>[]>(() => [
    COL.dot, COL.sym, COL.name, COL.sector, COL.peg, COL.pe, COL.epsYoy, COL.revYoy, COL.mcap, COL.de,
    {
      label: "Status",
      render: (s) => (
        <span className="flag-text" style={{ color: STATUS_COLORS[s.flag ?? ""] || "var(--text-dim)" }}>
          {STATUS_LABELS[s.flag ?? ""] || s.flag}
        </span>
      ),
    },
    { label: "Note", left: true, cellClass: "note-cell", render: (s) => <span className="co" title={s.note ?? undefined}>{s.note || "—"}</span> },
    { label: "Added", sort: "added_date", render: (s) => <span className="faint">{s.added_date || "—"}</span> },
    {
      label: "Remove", hideLabel: true,
      render: (s) => (
        <button type="button" className="row-x" title="Remove from watchlist" aria-label={`Remove ${s.sym} from watchlist`}
                onClick={(e) => { e.stopPropagation(); onRemove(s.sym) }}>×</button>
      ),
    },
  ], [onRemove])

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase()
    const filtered = !q ? rows : rows.filter((x) => [x.sym, x.name, x.sector].some((v) => (v ?? "").toLowerCase().includes(q)))
    return sortRows(filtered)
  }, [rows, query, sortRows])

  return (
    <StockTable
      stocks={visible}
      columns={columns}
      sort={sort.key}
      sortAscending={sortAscending}
      onSort={onSort}
      onSelect={onSelect}
      selectedSym={selectedSym}
      emptyText="Watchlist is empty — add tickers from the detail drawer or the + button."
    />
  )
}
