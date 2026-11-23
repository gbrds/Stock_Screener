import { Pagination, PaginationEllipsis, PaginationItem, PaginationLink, PaginationList, PaginationNext, PaginationPrevious } from "@ui-sdk/react/pagination"
import { SegmentedControl, SegmentedControlIndicator, SegmentedControlItem } from "@ui-sdk/react/segmented-control"
import { useMemo } from "react"
import { StockTable, type Column } from "../../shared/StockTable"
import type { Stock } from "../../shared/types"
import { COL } from "../columns"
import { PAGE_SIZE } from "../useBrowse"
import { useSort } from "../useSort"

export const FLAG_LABELS: Record<string, string> = {
  ALL: "All", BUY_CANDIDATE: "Buy", TRAP_DEMOTED: "Trap", WATCHLIST: "Watch", PASS: "Pass", ERROR: "Error",
}
const FLAG_COLORS: Record<string, string> = {
  BUY_CANDIDATE: "var(--green)", TRAP_DEMOTED: "var(--red)", WATCHLIST: "var(--yellow)", PASS: "var(--text-dim)", ERROR: "var(--red)",
}

const FLAG_COLUMN: Column = {
  label: "Flag",
  render: (s) => (
    <span className="flag-text" style={{ color: (s.flag && FLAG_COLORS[s.flag]) || "var(--text-dim)" }}>
      {(s.flag && FLAG_LABELS[s.flag]) || s.flag || "—"}
    </span>
  ),
}

const COLUMNS: Column[] = [COL.dot, COL.sym, COL.name, COL.sector, COL.peg, COL.pe, COL.epsYoy, COL.revYoy, COL.mcap, COL.de, FLAG_COLUMN]

type Props = {
  rows: Stock[]
  total: number
  flag: string
  onFlag: (flag: string) => void
  page: number // zero-based
  totalPages: number
  onPage: (page: number) => void
  onSelect: (s: Stock) => void
  selectedSym?: string | null
}

export function Browse({ rows, total, flag, onFlag, page, totalPages, onPage, onSelect, selectedSym }: Props) {
  const { sort, onSort, sortRows, sortAscending } = useSort("peg", "asc")
  const sorted = useMemo(() => sortRows(rows), [rows, sortRows])

  return (
    <div>
      <div className="browse-bar">
        <SegmentedControl aria-label="Filter by flag" value={flag} onValueChange={(v) => v && v !== flag && onFlag(v)}>
          <SegmentedControlIndicator />
          {Object.keys(FLAG_LABELS).map((f) => (
            <SegmentedControlItem key={f} value={f}>{FLAG_LABELS[f]}</SegmentedControlItem>
          ))}
        </SegmentedControl>
        <span className="browse-count">{rows.length} shown · {total.toLocaleString()} matching</span>
      </div>

      <StockTable
        stocks={sorted}
        columns={COLUMNS}
        sort={sort.key}
        sortAscending={sortAscending}
        onSort={onSort}
        onSelect={onSelect}
        selectedSym={selectedSym}
        emptyText="No results — try a different filter or run a scan first."
      />

      {totalPages > 1 && (
        <div className="pager">
          <Pagination aria-label="Pages" total={total} pageSize={PAGE_SIZE} page={page + 1} onPageChange={(p) => onPage(p - 1)}>
            <PaginationList>
              {({ items }) => (
                <>
                  <PaginationItem><PaginationPrevious><span data-slot="visually-hidden">Previous page</span></PaginationPrevious></PaginationItem>
                  {items.map((item, i) => (
                    <PaginationItem key={typeof item === "number" ? item : "gap" + i}>
                      {typeof item === "number" ? <PaginationLink page={item} /> : <PaginationEllipsis />}
                    </PaginationItem>
                  ))}
                  <PaginationItem><PaginationNext><span data-slot="visually-hidden">Next page</span></PaginationNext></PaginationItem>
                </>
              )}
            </PaginationList>
          </Pagination>
          <span className="browse-count">Page {page + 1} of {totalPages}</span>
        </div>
      )}
    </div>
  )
}
