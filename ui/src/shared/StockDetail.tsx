import { Tooltip, TooltipContent, TooltipTrigger } from "@ui-sdk/react/tooltip"
import type { ReactNode } from "react"
import { FlagBadge } from "./FlagBadge"
import { DASH, fmtDate, fmtMcap, fmtMoney, fmtN, fmtPct, fmtVol, signClass } from "./format"
import type { Stock } from "./types"

type Row = { label: string; value: string; tip: string; sign?: number | null }

function sections(s: Stock): [string, Row[]][] {
  return [
    ["Valuation", [
      { label: "PEG", value: fmtN(s.peg), tip: "Trailing P/E divided by EPS CAGR in percent points. Lower means cheaper for the growth." },
      { label: "PEG forward", value: fmtN(s.peg_fwd), tip: "The same ratio using forward P/E (analyst estimates) instead of trailing." },
      { label: "P/E", value: fmtN(s.pe, 1), tip: "Share price divided by trailing twelve-month earnings per share." },
    ]],
    ["Growth", [
      { label: "EPS TTM", value: fmtMoney(s.eps_ttm), tip: "Diluted earnings per share over the last twelve months." },
      { label: "EPS YoY", value: fmtPct(s.eps_yoy), sign: s.eps_yoy, tip: "Latest fiscal-year EPS against the year before. Negative means earnings are rolling over." },
      { label: "EPS CAGR", value: fmtPct(s.eps_cagr), sign: s.eps_cagr, tip: "Compound annual EPS growth across the years of history available. The growth in PEG." },
      { label: "EPS avg YoY", value: fmtPct(s.eps_avg), sign: s.eps_avg, tip: "Mean of the year-over-year EPS growth rates." },
      { label: "Revenue YoY", value: fmtPct(s.rev_yoy), sign: s.rev_yoy, tip: "Revenue growth against the prior year." },
      { label: "Revenue TTM", value: fmtMcap(s.rev_ttm), tip: "Revenue over the last twelve months." },
    ]],
    ["Quality", [
      { label: "FCF conversion", value: fmtN(s.fcf_conv), tip: "Free cash flow divided by net income. Below 0.7 suggests profits that are not turning into cash." },
      { label: "Return on equity", value: fmtPct(s.roe), sign: s.roe, tip: "Net income as a share of shareholders' equity." },
      { label: "Return on assets", value: fmtPct(s.roa), sign: s.roa, tip: "Net income as a share of total assets." },
      { label: "Gross margin", value: fmtPct(s.gross_m), sign: s.gross_m, tip: "Share of revenue left after the direct cost of goods sold." },
      { label: "Operating margin", value: fmtPct(s.op_m), sign: s.op_m, tip: "Share of revenue left after operating costs, before interest and tax." },
      { label: "Free cash flow", value: fmtMcap(s.fcf), tip: "Operating cash flow minus capital spending." },
    ]],
    ["Risk", [
      { label: "Net debt / EBITDA", value: fmtN(s.nd_ebitda), tip: "Years of operating earnings needed to repay net debt. Above 3 is fragile." },
      { label: "Debt / equity", value: fmtN(s.de), tip: "Total debt divided by shareholders' equity." },
      { label: "% from 52w high", value: fmtPct(s.from_high), sign: s.from_high, tip: "Current price against its 52-week high. Negative means below the high." },
    ]],
    ["Meta", [
      { label: "Sector", value: s.sector, tip: "Sector as reported by Yahoo Finance." },
      { label: "Industry", value: s.industry, tip: "Industry as reported by Yahoo Finance." },
      { label: "Exchange", value: s.exchange, tip: "Listing exchange." },
      { label: "Market cap", value: fmtMcap(s.mcap), tip: "Share price times shares outstanding." },
      { label: "Avg volume", value: fmtVol(s.volume), tip: "Average daily share volume; a liquidity check." },
      { label: "Scanned", value: fmtDate(s.scan_date), tip: "Date of the scan these numbers come from." },
    ]],
  ]
}

function Label({ row }: { row: Row }) {
  return (
    <Tooltip>
      <TooltipTrigger render={<span className="k" tabIndex={0} />}>{row.label}</TooltipTrigger>
      <TooltipContent side="left" sideOffset={6}>{row.tip}</TooltipContent>
    </Tooltip>
  )
}

/** Annual EPS as inline-SVG bars, oldest year on the left, the latest on the right. No chart library. */
export function EpsChart({ history }: { history: (number | null)[] }) {
  const years = [...history].reverse() // stored newest first
  const present = years.filter((v): v is number => v != null)
  const W = 280, H = 96, top = 14, bottom = 16
  if (!present.length) return null
  const max = Math.max(...present, 0)
  const min = Math.min(...present, 0)
  const span = max - min || 1
  const y = (v: number) => top + ((max - v) / span) * (H - top - bottom)
  const zero = y(0)
  const slot = W / years.length
  const bar = Math.min(28, slot * 0.6)
  const summary = years.map((v) => (v == null ? "missing" : v.toFixed(2))).join(", ")
  return (
    <svg className="eps-chart" viewBox={`0 0 ${W} ${H}`} role="img"
         aria-label={`Annual EPS, oldest to latest: ${summary}`}>
      <line x1="0" x2={W} y1={zero} y2={zero} className="eps-axis" />
      {years.map((v, i) => {
        const cx = slot * i + slot / 2
        const age = years.length - 1 - i
        const label = age === 0 ? "latest" : `-${age}y`
        if (v == null) {
          return (
            <g key={i}>
              <text x={cx} y={zero - 4} textAnchor="middle" className="eps-val">{DASH}</text>
              <text x={cx} y={H - 3} textAnchor="middle" className="eps-lbl">{label}</text>
            </g>
          )
        }
        const yv = y(v)
        const barTop = Math.min(yv, zero)
        const h = Math.max(Math.abs(zero - yv), 1)
        return (
          <g key={i}>
            <rect x={cx - bar / 2} y={barTop} width={bar} height={h} rx="2" className={v >= 0 ? "eps-pos" : "eps-neg"} />
            <text x={cx} y={v >= 0 ? barTop - 3 : barTop + h + 9} textAnchor="middle" className="eps-val">{v.toFixed(2)}</text>
            <text x={cx} y={H - 3} textAnchor="middle" className="eps-lbl">{label}</text>
          </g>
        )
      })}
    </svg>
  )
}

export function StockDetail({ stock: s, position, actions }: {
  stock: Stock
  /** Holdings context (shares, cost), shown as a "Position" section ahead of the metrics. */
  position?: { label: string; value: string }[]
  actions?: ReactNode
}) {
  const trapped = s.trap_flag === 1 || s.signal === "trap"
  return (
    <div className="detail">
      <div className="detail-head">
        <div>
          <div className="sym detail-sym">{s.sym}</div>
          <div className="co">{s.name}</div>
        </div>
        <FlagBadge flag={s.flag} signal={s.signal} />
      </div>

      {trapped && (
        <div className="trap-banner" role="note">
          <div className="trap-title">⚠ TRAP VETO</div>
          <div>{s.trap_reason || "Demoted: recent earnings are rolling over."}</div>
        </div>
      )}

      {position && position.length > 0 && (
        <section>
          <h3 className="section-title">Position</h3>
          {position.map((p) => (
            <div className="kv" key={p.label}>
              <span className="k plain">{p.label}</span>
              <span className="v">{p.value}</span>
            </div>
          ))}
        </section>
      )}

      {sections(s).map(([title, rows]) => (
        <section key={title}>
          <h3 className="section-title">{title}</h3>
          {rows.map((r) => (
            <div className="kv" key={r.label}>
              <Label row={r} />
              <span className={"v " + signClass(r.sign)}>{r.value}</span>
            </div>
          ))}
        </section>
      ))}

      {s.eps_history && s.eps_history.some((v) => v != null) && (
        <section>
          <h3 className="section-title">Annual EPS</h3>
          <EpsChart history={s.eps_history} />
        </section>
      )}

      {s.notes && (
        <section className="notes">
          <h3 className="section-title">Notes</h3>
          <p>{s.notes}</p>
        </section>
      )}

      {actions && <div className="detail-actions">{actions}</div>}
    </div>
  )
}
