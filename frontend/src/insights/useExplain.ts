import { useEffect } from 'react'
import { leave, show, type PageId } from './store'

/** The stocks a list shows, in one order, so that sorting the table is not a change of what it holds. */
export const names = (symbols: string[]) => [...symbols].sort()

/** One line in each page that can be explained: its id, and the choices its figures were made with. Null choices while it is
 *  still loading; a null page where the same component also draws a page without a summary. */
export function useExplain(page: PageId | null, choices: object | null) {
  const json = choices && JSON.stringify(choices)
  useEffect(() => { if (page) show(page, json && JSON.parse(json)) }, [page, json])
  useEffect(() => (page ? () => leave(page) : undefined), [page])
}
