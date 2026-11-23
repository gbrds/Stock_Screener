import { useMemo } from "react"
import { StockTable } from "../../shared/StockTable"
import type { Stock } from "../../shared/types"
import { SCAN_COLUMNS } from "../columns"
import { useSort } from "../useSort"

type Props = { rows: Stock[]; query: string; onSelect: (s: Stock) => void; selectedSym?: string | null }

export function MarketScan({ rows, query, onSelect, selectedSym }: Props) {
  const { sort, onSort, sortRows, sortAscending } = useSort("peg", "asc")
  const visible = useMemo(() => {
    const q = query.trim().toLowerCase()
    const filtered = !q
      ? rows
      : rows.filter((x) =>
          [x.sym, x.name, x.sector, x.exchange].some((v) => (v ?? "").toLowerCase().includes(q)),
        )
    return sortRows(filtered)
  }, [rows, query, sortRows])

  return (
    <StockTable
      stocks={visible}
      columns={SCAN_COLUMNS}
      sort={sort.key}
      sortAscending={sortAscending}
      onSort={onSort}
      onSelect={onSelect}
      selectedSym={selectedSym}
      emptyText="No candidates yet — run a scan first."
    />
  )
}
