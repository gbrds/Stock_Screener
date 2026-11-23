// Nav and search icons, ported from static/views.jsx.
import type { ReactNode } from "react"
import type { ViewId } from "./types"

const Ico = ({ children }: { children: ReactNode }) => (
  <svg className="nav-ico" width={17} height={17} viewBox="0 0 24 24" fill="none" stroke="currentColor"
       strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {children}
  </svg>
)

export const ICONS: Record<ViewId, ReactNode> = {
  scan: <Ico><path d="M3 3h7v7H3zM14 3h7v7h-7zM14 14h7v7h-7zM3 14h7v7H3z" /></Ico>,
  watch: <Ico><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7-11-7-11-7z" /><circle cx="12" cy="12" r="3" /></Ico>,
  browse: <Ico><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" /></Ico>,
  holdings: <Ico><path d="M3 3v18h18" /><path d="M7 14l4-4 3 3 5-6" /></Ico>,
  status: <Ico><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></Ico>,
  log: <Ico><path d="M4 4h16v16H4z" /><path d="M8 9h8M8 13h8M8 17h5" /></Ico>,
}

export const SearchIcon = () => (
  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
       strokeLinecap="round" aria-hidden="true">
    <circle cx="11" cy="11" r="7" /><path d="m21 21-4.3-4.3" />
  </svg>
)
