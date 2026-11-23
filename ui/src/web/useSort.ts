import { useCallback, useState } from "react"

type Dir = "asc" | "desc"

/** Client-side column sort, as in the old dashboard: pressing a new column sorts ascending, pressing the
 *  active one flips it. Missing values (null) always sort last, in either direction. */
export function useSort(initialKey: string, initialDir: Dir = "asc") {
  const [sort, setSort] = useState<{ key: string; dir: Dir }>({ key: initialKey, dir: initialDir })

  const onSort = useCallback(
    (key: string) => setSort((s) => (s.key === key ? { key, dir: s.dir === "asc" ? "desc" : "asc" } : { key, dir: "asc" })),
    [],
  )

  const sortRows = useCallback(
    <T extends object>(rows: T[]): T[] => {
      const sign = sort.dir === "asc" ? 1 : -1
      return [...rows].sort((a, b) => {
        const x = (a as Record<string, unknown>)[sort.key]
        const y = (b as Record<string, unknown>)[sort.key]
        if (x == null && y == null) return 0
        if (x == null) return 1
        if (y == null) return -1
        if (typeof x === "string" && typeof y === "string") return sign * x.localeCompare(y)
        return sign * ((x as number) - (y as number))
      })
    },
    [sort],
  )

  return { sort, onSort, sortRows, sortAscending: () => sort.dir === "asc" }
}
