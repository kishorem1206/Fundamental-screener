/** Watchlists, notes, groups of positions and P&L typed in by hand. Kept on this computer. */
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { api, type DeskDoc, type WatchItem } from './api'
import { icons } from './icons'
import { newId } from './portfolios'
import { Menu } from './ui'

export interface Desk { doc: DeskDoc | null; error: string; change: (edit: (d: DeskDoc) => DeskDoc) => void }

export function useDesk(): Desk {
  const [doc, setDoc] = useState<DeskDoc | null>(null), [error, setError] = useState('')
  const latest = useRef<DeskDoc | null>(null), queue = useRef(Promise.resolve()), attempt = useRef(0)
  const read = useCallback(() => api.desk().then(d => { latest.current = d; setDoc(d) }), [])
  useEffect(() => { read().catch(e => setError(e.message)) }, [read])
  const change = useCallback((edit: (d: DeskDoc) => DeskDoc) => {
    if (!latest.current) return
    const next = edit(latest.current), mine = attempt.current
    latest.current = next
    setDoc(next)
    queue.current = queue.current.then(async () => {
      if (mine !== attempt.current) return // built on a change that was not saved
      try {
        const { revision } = await api.saveDesk({ ...next, revision: latest.current!.revision })
        latest.current = { ...latest.current!, revision }
        setError('')
      } catch (e) {
        attempt.current++
        setError(`That change was not saved. ${(e as Error).message}`)
        await read().catch(() => {})
      }
    })
  }, [read])
  return { doc, error, change }
}

const isName = (i: WatchItem, symbol: string) => i.symbol === symbol && !i.legs.length
export const watched = (d: Desk, symbol: string) => !!d.doc?.lists.some(l => l.items.some(i => isName(i, symbol)))
/** A star adds the name to the list used last, and takes it off every list. */
export const toggleWatch = (d: Desk, symbol: string) => { const on = watched(d, symbol); d.change(x => ({ ...x, lists: x.lists.map((l, n) => on ? { ...l, items: l.items.filter(i => !isName(i, symbol)) } : n === x.last ? { ...l, items: [...l.items, { id: newId(), symbol, name: '', legs: [] }] } : l) })) }

export function Star({ desk, symbol, text }: { desk: Desk; symbol: string; text?: boolean }) {
  const on = watched(desk, symbol), label = on ? `Take ${symbol} off the watchlist` : `Add ${symbol} to the watchlist`
  return <button className={text ? 'btn' : `x star${on ? ' on' : ''}`} aria-pressed={on} disabled={!desk.doc} title={label} aria-label={text ? undefined : label} onClick={() => toggleWatch(desk, symbol)}>{icons.star}{text && (on ? 'In watchlist' : 'Add to watchlist')}</button>
}

export type Place = 'overview' | 'stockdata' | 'chain' | 'oi' | 'strategy' | 'ivchart' | 'livecharts' | 'wizard'
export type Go = (symbol: string, place: Place) => void
export const PLACES: [Place, string][] = [['stockdata', 'Stock data'], ['overview', 'Price chart'], ['chain', 'Option chain'], ['oi', 'Open interest'], ['strategy', 'Strategy builder'], ['ivchart', 'IV chart'], ['livecharts', 'Live charts']]
/** Where to look at one symbol next. */
export const Shortcuts = ({ symbol, onGo, desk }: { symbol: string; onGo: Go; desk: Desk }) =>
  <Menu label={`Open ${symbol} in`} items={[...PLACES.map(([id, label]) => ({ label, go: () => onGo(symbol, id) })), { label: watched(desk, symbol) ? 'Take off the watchlist' : 'Add to the watchlist', go: () => toggleWatch(desk, symbol) }]} />

/** The same places as small buttons over a table row while it is pointed at. A keyboard or a finger uses the menu. */
export const Quick = ({ symbol, onGo, desk }: { symbol: string; onGo: Go; desk: Desk }) => {
  const to = (id: Place, label: string, icon: ReactNode) => <button className="btn mini" tabIndex={-1} title={label} aria-label={`${label} of ${symbol}`} onClick={() => onGo(symbol, id)}>{icon}</button>, on = watched(desk, symbol)
  return <span className="quick">{to('overview', 'Price chart', icons.chart)}{to('chain', 'Option chain', icons.chain)}{to('oi', 'Open interest', icons.oi)}
    <button className="btn mini" tabIndex={-1} aria-pressed={on} title={on ? 'Take off the watchlist' : 'Add to the watchlist'} aria-label={`${on ? 'Take' : 'Add'} ${symbol} ${on ? 'off' : 'to'} the watchlist`} onClick={() => toggleWatch(desk, symbol)}>{icons.star}</button>{to('livecharts', 'Live charts', icons.volatility)}</span>
}

export function Pager({ page, pages, size, sizes = [20, 50, 100], onPage, onSize }: { page: number; pages: number; size: number; sizes?: number[]; onPage: (n: number) => void; onSize: (n: number) => void }) {
  const step = (to: number, label: string, sign: string) => <button className="x" disabled={to < 1 || to > pages || to === page} aria-label={label} onClick={() => onPage(to)}>{sign}</button>
  return <div className="pager wrap"><label className="check">Show<select className="input" value={size} onChange={e => onSize(+e.target.value)}>{sizes.map(n => <option key={n} value={n}>{n} rows</option>)}</select></label>
    {step(1, 'First page', '«')}{step(page - 1, 'Page before', '‹')}<label className="check">Page<input className="input page-no" type="number" min={1} max={pages} value={page} onChange={e => { const n = e.target.valueAsNumber; if (n >= 1 && n <= pages) onPage(n) }} /></label><span>of {pages}</span>{step(page + 1, 'Next page', '›')}{step(pages, 'Last page', '»')}</div>
}
