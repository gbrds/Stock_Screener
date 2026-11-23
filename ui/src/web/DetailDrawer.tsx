import { Drawer, DrawerBackdrop, DrawerClose, DrawerContent, DrawerDescription, DrawerTitle } from "@ui-sdk/react/drawer"
import { useEffect, useState } from "react"
import { fmtMoney } from "../shared/format"
import { StockDetail } from "../shared/StockDetail"
import type { Stock } from "../shared/types"
import { api } from "./api"
import type { HoldingRow } from "./types"

type Props = {
  /** The clicked row; null closes the drawer. A holding row also carries shares and cost. */
  row: Stock | HoldingRow | null
  watchedSyms: string[]
  onClose: () => void
  onAddWatch: (sym: string) => void
}

function DetailBody({ row, watched, onAddWatch }: { row: Stock | HoldingRow; watched: boolean; onAddWatch: (sym: string) => void }) {
  const [detail, setDetail] = useState<Stock | null>(null)
  const [failed, setFailed] = useState(false)

  // The row already has most numbers, but browse rows lack some columns, so read the full record.
  useEffect(() => {
    let live = true
    setDetail(null)
    setFailed(false)
    api.ticker(row.sym).then(
      (d) => live && setDetail(d),
      () => live && setFailed(true),
    )
    return () => { live = false }
  }, [row.sym])

  if (!detail) {
    return (
      <div className="detail">
        <div className="detail-head">
          <div>
            <div className="sym detail-sym">{row.sym}</div>
            <div className="co">{row.name}</div>
          </div>
        </div>
        {failed
          ? <p className="error-text" role="alert">Could not load the details for {row.sym}.</p>
          : <p className="muted" aria-live="polite">Loading…</p>}
      </div>
    )
  }

  const position = "shares" in row && row.shares != null
    ? [{ label: "Shares held", value: String(row.shares) }, ...(row.cost != null ? [{ label: "Avg cost", value: fmtMoney(row.cost) }] : [])]
    : undefined

  return (
    <StockDetail
      stock={detail}
      position={position}
      actions={
        <button type="button" className="btn" onClick={() => onAddWatch(row.sym)}>
          {watched ? "✓ On watchlist" : "+ Add to watchlist"}
        </button>
      }
    />
  )
}

export function DetailDrawer({ row, watchedSyms, onClose, onAddWatch }: Props) {
  return (
    <Drawer open={row !== null} onOpenChange={(open) => !open && onClose()} side="right">
      <DrawerBackdrop />
      <DrawerContent>
        <div className="drawer-bar">
          <DrawerTitle>Stock details</DrawerTitle>
          <DrawerClose>Close</DrawerClose>
        </div>
        <DrawerDescription className="sr-only">Metrics, flag notes and actions for the selected stock.</DrawerDescription>
        {row && <DetailBody key={row.sym} row={row} watched={watchedSyms.includes(row.sym)} onAddWatch={onAddWatch} />}
      </DrawerContent>
    </Drawer>
  )
}
