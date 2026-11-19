import type { Signal } from "./types"

const LABELS: Record<string, string> = {
  BUY_CANDIDATE: "Buy",
  TRAP_DEMOTED: "Trap",
  WATCHLIST: "Watch",
  PASS: "Pass",
  ERROR: "Error",
  UNSCANNED: "Unscanned",
}

export function FlagBadge({ flag, signal }: { flag: string | null; signal: Signal }) {
  const text = flag ? (LABELS[flag] ?? flag) : "Unscanned"
  return (
    <span className={"badge " + signal} title={flag ?? undefined}>
      {text}
    </span>
  )
}
