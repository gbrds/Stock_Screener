import { App, applyDocumentTheme } from "@modelcontextprotocol/ext-apps"
import { useSyncExternalStore } from "react"
import type { Stock, StockList } from "../shared/types"

export type ToolResult = Awaited<ReturnType<App["callServerTool"]>>

export type Parsed =
  | { kind: "list"; list: StockList }
  | { kind: "detail"; stock: Stock }
  | { kind: "error"; message: string }
  | { kind: "other"; text: string; structured: Record<string, unknown> | null }

type HostState = {
  status: "connecting" | "connected" | "failed"
  error: string | null
  /** The tool result the host pushed (screen_stocks or get_stock). `seq` changes on every push. */
  incoming: { seq: number; parsed: Parsed } | null
}

const textOf = (r: { content?: unknown[] }): string => {
  const first = (r.content ?? []).find((c) => (c as { type?: string }).type === "text") as { text?: string } | undefined
  return first?.text ?? ""
}

/** Works out which tool a result came from by the shape of its structuredContent. */
export function parseResult(r: ToolResult): Parsed {
  if (r.isError) return { kind: "error", message: textOf(r) || "The tool call failed." }
  const s = r.structuredContent as Record<string, unknown> | undefined
  if (s && Array.isArray(s.stocks)) return { kind: "list", list: s as unknown as StockList }
  if (s && typeof s.sym === "string") return { kind: "detail", stock: s as unknown as Stock }
  return { kind: "other", text: textOf(r), structured: s ?? null }
}

// All wiring is at module level so every listener is registered BEFORE connect(), and a tool result that
// arrives before React mounts is not lost (the Phase 0 spike used the same shape).
const app = new App({ name: "stock-screener", version: "1.0.0" })

let state: HostState = { status: "connecting", error: null, incoming: null }
let seq = 0
const subs = new Set<() => void>()
const set = (next: Partial<HostState>) => {
  state = { ...state, ...next }
  subs.forEach((f) => f())
}

const syncTheme = () => {
  const theme = app.getHostContext()?.theme
  if (theme) applyDocumentTheme(theme)
}

app.addEventListener("toolresult", (r) => set({ incoming: { seq: ++seq, parsed: parseResult(r) } }))
app.addEventListener("hostcontextchanged", syncTheme)
app.connect().then(
  () => {
    syncTheme()
    set({ status: "connected" })
  },
  (e) => set({ status: "failed", error: String(e) }),
)

export function useHost(): HostState {
  return useSyncExternalStore(
    (f) => {
      subs.add(f)
      return () => subs.delete(f)
    },
    () => state,
  )
}

/** Calls a server tool through the host. Throws an Error carrying the tool's own message when it fails. */
export async function callTool(name: string, args: Record<string, unknown>): Promise<Parsed> {
  const parsed = parseResult(await app.callServerTool({ name, arguments: args }))
  if (parsed.kind === "error") throw new Error(parsed.message)
  return parsed
}

/** Proposes a prompt in the chat. In Claude Desktop this fills the input box; the user presses Enter. */
export async function proposeMessage(text: string): Promise<{ declined: boolean }> {
  const r = await app.sendMessage({ role: "user", content: [{ type: "text", text }] })
  return { declined: r.isError === true }
}
