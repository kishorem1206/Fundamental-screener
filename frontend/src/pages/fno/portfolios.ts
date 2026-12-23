/** Draft portfolios: the saved document, changes to it, and sums over its valued positions. */
import { useCallback, useEffect, useRef, useState } from 'react'
import { api, type Doc, type DraftOrder, type LegRight, type Leg, type Portfolio, type Position, type Side, type StrategyDraft, type Underlier, type Values } from './api'
import { shortDay, strike } from './format'

const REFRESH_MS = 15_000
export const newId = () => crypto.randomUUID()

export const contractName = (o: { right: LegRight; strike: number; expiry: string }) =>
  o.right === 'FUT' ? `${shortDay(o.expiry)} future` : `${shortDay(o.expiry)} ${strike(o.strike)} ${o.right}`
export const contractKey = (o: { symbol: string; expiry: string; right: LegRight; strike: number }) => `${o.symbol}|${o.expiry}|${o.right}|${o.strike}`

/** Quantity as lots, or as one odd lot when the exchange changed the lot size in between. */
export const asLots = (shares: number, lot: number) => shares % lot === 0 ? { lots: shares / lot, lot_size: lot } : { lots: 1, lot_size: shares }

export interface Drafts {
  doc: Doc | null; values: Values | null; error: string; clearError: () => void
  change: (edit: (p: Portfolio[]) => Portfolio[]) => void
}

export function useDrafts(showing: boolean, portfolio: string): Drafts {
  const [doc, setDoc] = useState<Doc | null>(null)
  const [values, setValues] = useState<Values | null>(null)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(0)
  const latest = useRef<Doc | null>(null)
  const queue = useRef(Promise.resolve())
  const attempt = useRef(0) // goes up when a save fails, so later saves built on it are dropped

  const read = useCallback(() => api.drafts().then(d => { latest.current = d; setDoc(d); setSaved(d.revision) }), [])
  useEffect(() => { read().catch(e => setError(e.message)) }, [read])

  const change = useCallback((edit: (p: Portfolio[]) => Portfolio[]) => {
    if (!latest.current) return
    const next = { ...latest.current, portfolios: edit(latest.current.portfolios) }
    latest.current = next
    setDoc(next)
    const mine = attempt.current
    queue.current = queue.current.then(async () => {
      if (mine !== attempt.current) return
      try {
        const { revision } = await api.saveDrafts({ ...next, revision: latest.current!.revision })
        latest.current = { ...latest.current!, revision }
        setSaved(revision); setError('')
      } catch (e) {
        attempt.current++
        setError(`That change was not saved. ${(e as Error).message}`)
        await read().catch(() => {})
      }
    })
  }, [read])

  useEffect(() => {
    if (!showing || !doc) return
    const abort = new AbortController()
    let timer = 0
    const load = async () => {
      let live = true
      if (!document.hidden) {
        try {
          const v = await api.draftValues(portfolio, abort.signal)
          setValues(v)
          live = Object.values(v.underlyings).some(u => u.live)
        } catch (e) {
          if (abort.signal.aborted) return
          setError((e as Error).message)
        }
      }
      if (live && !abort.signal.aborted) timer = window.setTimeout(load, REFRESH_MS)
    }
    load()
    return () => { abort.abort(); clearTimeout(timer) }
    // `saved` stands for the document: values are for what the server holds.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [showing, portfolio, saved, !doc])

  return { doc, values, error, clearError: () => setError(''), change }
}

// Changes. Each returns new portfolios and marks the changed one as updated.
export const makeStrategy = (name: string, orders: DraftOrder[] = []): StrategyDraft => ({ id: newId(), name, notes: '', orders })
export const makePortfolio = (name: string, strategies: StrategyDraft[] = []): Portfolio => {
  const now = new Date().toISOString()
  return { id: newId(), name, created: now, updated: now, strategies }
}
export const editPortfolio = (id: string, edit: (p: Portfolio) => Portfolio) => (all: Portfolio[]) =>
  all.map(p => (p.id === id ? { ...edit(p), updated: new Date().toISOString() } : p))
export const editStrategy = (portfolio: string, id: string, edit: (s: StrategyDraft) => StrategyDraft) =>
  editPortfolio(portfolio, p => ({ ...p, strategies: p.strategies.map(s => (s.id === id ? edit(s) : s)) }))
export const copyOf = (p: Portfolio): Portfolio =>
  makePortfolio(`${p.name} copy`.slice(0, 80), p.strategies.map(s => ({ ...s, id: newId(), orders: s.orders.map(o => ({ ...o, id: newId() })) })))

export const ordersFromLegs = (symbol: string, legs: Leg[]): DraftOrder[] => {
  const at = new Date().toISOString()
  return legs.map(l => ({ id: newId(), symbol, right: l.right, strike: l.strike, expiry: l.expiry, side: l.side, lots: l.lots, lot_size: l.lot_size, price: l.entry, at }))
}
/** What it takes to rebuild a position as a leg. */
export type Held = Pick<Position, 'symbol' | 'right' | 'strike' | 'expiry' | 'lot_size' | 'qty' | 'avg' | 'iv'>
export const legsFromPositions = (rows: Held[]): Omit<Leg, 'id'>[] => rows.map(r => ({
  right: r.right, side: (r.qty > 0 ? 'BUY' : 'SELL') as Side, strike: r.strike, expiry: r.expiry, ...asLots(Math.abs(r.qty), r.lot_size), entry: Math.round(r.avg! * 100) / 100, iv: r.iv,
}))
export const isOpen = (r: Position) => r.qty !== 0 && !r.expired

export interface Sum { booked: number; unbooked: number | null; total: number | null; missing: number; delta: number; gamma: number; theta: number; vega: number; charges: number }
/** Positions without a price are left out of unbooked P&L and counted in `missing`. */
export function sum(rows: Position[], afterCharges: boolean): Sum {
  const add = (pick: (r: Position) => number | null) => rows.reduce((a, r) => a + (pick(r) ?? 0), 0)
  const missing = rows.filter(r => r.unbooked == null).length
  const charges = add(r => r.charges)
  const booked = add(r => r.booked) - (afterCharges ? charges : 0)
  const unbooked = missing && missing === rows.filter(r => r.qty).length ? null : add(r => r.unbooked)
  return { booked, unbooked, total: unbooked == null ? null : booked + unbooked, missing, charges,
    delta: add(r => r.delta), gamma: add(r => r.gamma), theta: add(r => r.theta), vega: add(r => r.vega) }
}

export const nearestIv = (u: Underlier) => Object.entries(u.atm_iv).sort(([a], [b]) => a.localeCompare(b)).find(([, v]) => v)?.[1] ?? null
