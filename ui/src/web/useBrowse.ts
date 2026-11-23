import { useCallback, useEffect, useRef, useState } from "react"
import type { Stock } from "../shared/types"
import { api } from "./api"

export const PAGE_SIZE = 100
const SEARCH_DEBOUNCE_MS = 400

/** Server-side paging for Browse All. Fetches when `enabled` (the view is open) and whenever the flag, the
 *  debounced search text or the page changes; changing the flag or the search text goes back to page 1. */
export function useBrowse(enabled: boolean, query: string) {
  const [rows, setRows] = useState<Stock[]>([])
  const [total, setTotal] = useState(0)
  const [flag, setFlagState] = useState("ALL")

  const [debounced, setDebounced] = useState(query)
  useEffect(() => {
    const id = setTimeout(() => setDebounced(query), SEARCH_DEBOUNCE_MS)
    return () => clearTimeout(id)
  }, [query])

  // The page belongs to the (flag, search) pair it was chosen under; under any other pair it is page 0.
  const key = flag + "|" + debounced
  const [chosen, setChosen] = useState({ page: 0, key })
  const page = chosen.key === key ? chosen.page : 0
  const setPage = (p: number) => setChosen({ page: p, key })

  const latest = useRef(0)
  const refresh = useCallback(() => {
    const id = ++latest.current
    api.browse({ flag, q: debounced, limit: PAGE_SIZE, offset: page * PAGE_SIZE })
      .then((d) => {
        if (id !== latest.current) return // a newer request superseded this one
        setRows(d.rows)
        setTotal(d.total)
      })
      .catch(() => {})
  }, [flag, debounced, page])

  useEffect(() => {
    if (enabled) refresh()
  }, [enabled, refresh])

  return {
    rows, total, flag, setFlag: setFlagState, page, setPage, refresh,
    totalPages: Math.max(1, Math.ceil(total / PAGE_SIZE)),
  }
}
