import { useMemo } from "react"
import { fmtMoney } from "../../shared/format"
import { StockTable, type Column } from "../../shared/StockTable"
import { COL } from "../columns"
import type { HoldingRow } from "../types"
import { useSort } from "../useSort"

type Props = {
  rows: HoldingRow[]
  query: string
  onSelect: (s: HoldingRow) => void
  selectedSym?: string | null
  onDelete: (row: HoldingRow) => void
}

export function Holdings({ rows, query, onSelect, selectedSym, onDelete }: Props) {
  const { sort, onSort, sortRows, sortAscending } = useSort("sym", "asc")

  const columns = useMemo<Column<HoldingRow>[]>(() => [
    COL.sym, COL.name, COL.sector,
    { label: "Shares", sort: "shares", render: (s) => s.shares },
    { label: "Avg Cost", sort: "cost", render: (s) => fmtMoney(s.cost) },
    COL.peg, COL.pe, COL.epsTtm, COL.epsYoy, COL.revYoy, COL.de,
    { label: "Signal", render: (s) => <span className={"badge " + (s.status || "none")}>{s.status || "none"}</span> },
    {
      label: "Remove", hideLabel: true,
      render: (s) => (
        <button type="button" className="row-x" title="Remove holding" aria-label={`Remove ${s.sym} holding`}
                onClick={(e) => { e.stopPropagation(); onDelete(s) }}>×</button>
      ),
    },
  ], [onDelete])

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase()
    const filtered = !q ? rows : rows.filter((x) => [x.sym, x.name, x.sector].some((v) => (v ?? "").toLowerCase().includes(q)))
    return sortRows(filtered)
  }, [rows, query, sortRows])

  return (
    <StockTable
      stocks={visible}
      columns={columns}
      rowKey={(s) => s.id}
      sort={sort.key}
      sortAscending={sortAscending}
      onSort={onSort}
      onSelect={onSelect}
      selectedSym={selectedSym}
      emptyText="No holdings recorded yet."
    />
  )
}
