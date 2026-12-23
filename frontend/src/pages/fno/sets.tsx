/** Sets of options watched over time: straddles, strangles, a straddle that follows the price, or any mix. Kept in this browser. */
import { useCallback, useEffect, useState } from 'react'
import { api, type ChartLeg, type Chain, type Right, type StrategyLine } from './api'
import { DASH, num, shortDay, signed, strike } from './format'
import { Dialog, Seg } from './ui'

export interface OptionSet { id: string; slot: number; expiry: string | null; legs: ChartLeg[] | null; hidden: boolean } // no legs: at the money, moving
export const MOST = 8
export const colorOf = (slot: number) => `var(--s${slot + 1})`

const KEY = 'fno:option-sets'
const readAll = (): Record<string, OptionSet[]> => { try { return JSON.parse(localStorage.getItem(KEY) ?? '{}') } catch { return {} } }
const newId = () => Math.random().toString(36).slice(2, 10)
export const nextSlot = (sets: OptionSet[]) => Array.from({ length: MOST }, (_, i) => i).find(i => !sets.some(s => s.slot === i)) ?? 0

/** The sets of one symbol. Until any are chosen: the moving straddle, and today's at-the-money straddle once it is known. */
export function useSets(symbol: string, first: string | undefined, atm: number | null | undefined) {
  const [all, setAll] = useState(readAll)
  const saved = all[symbol]
  const change = useCallback((next: OptionSet[]) => setAll(() => {
    const made = { ...readAll(), [symbol]: next }
    try { localStorage.setItem(KEY, JSON.stringify(made)) } catch { /* private window: lasts until the page closes */ }
    return made
  }), [symbol])
  const [start, setStart] = useState<{ key: string; sets: OptionSet[] } | null>(null)
  useEffect(() => {
    if (first && atm && start?.key !== symbol) setStart({ key: symbol, sets: [{ id: 'atm', slot: 1, expiry: first, hidden: false, legs: (['CE', 'PE'] as const).map(right => ({ right, strike: atm, expiry: first, lots: 1 })) }] })
  }, [symbol, first, atm, start])
  const [moving] = useState<OptionSet>({ id: 'moving', slot: 0, expiry: null, legs: null, hidden: false })
  return [saved ?? [moving, ...(start?.key === symbol ? start.sets : [])], change] as const
}

export const kindOf = (s: OptionSet): 'Moving' | 'Straddle' | 'Strangle' | 'Custom' => {
  if (!s.legs) return 'Moving'
  const [a, b] = s.legs
  if (s.legs.length !== 2 || a.right === b.right || a.expiry !== b.expiry || a.lots !== 1 || b.lots !== 1) return 'Custom'
  return a.strike === b.strike ? 'Straddle' : 'Strangle'
}
const legText = (l: ChartLeg) => `${strike(l.strike).replace(/,/g, '')} ${l.right}`
const sided = (l: ChartLeg) => `${l.lots > 0 ? 'B' : 'S'} ${Math.abs(l.lots)}×${legText(l)}`
export function nameOf(s: OptionSet, long = false): string {
  if (!s.legs) return s.expiry ? `${shortDay(s.expiry)} moving straddle` : long ? 'Moving ATM straddle, nearest expiry' : 'Moving ATM straddle'
  const when = shortDay(s.legs[0].expiry)
  if (kindOf(s) !== 'Custom') return `${when} ${s.legs.map(legText).join(', ')}`
  const same = s.legs.every(l => l.expiry === s.legs![0].expiry), full = s.legs.map(l => (same ? sided(l) : `${sided(l)} ${shortDay(l.expiry)}`)).join(', ')
  return long || s.legs.length < 2 ? `${when} ${full}` : `${when} ${sided(s.legs[0])} +${s.legs.length - 1} more`
}
export const movedBy = (l: StrategyLine | null | undefined, i: number) => { const p = l?.price[i], b = l?.before[i]; return p == null || b == null ? null : p - b }
export const MoveNote = ({ v }: { v: number | null }) => (v == null ? null : <span className={v >= 0 ? 'up' : 'dn'} title="Since the close before">({signed(v)})</span>)
export const priceText = (l: StrategyLine | null | undefined, i: number) => (l?.price[i] == null ? DASH : num(l.price[i]))

const chains = new Map<string, Promise<Chain>>()
/** The chain of an expiry, for its strikes and lot size. */
export const chainOf = (symbol: string, expiry: string) => {
  const key = symbol + expiry
  if (!chains.has(key)) { const p = api.chain(symbol, expiry, new AbortController().signal); p.catch(() => chains.delete(key)); chains.set(key, p) }
  return chains.get(key)!
}
/** Every strike listed in any of these expiries, and today's strike at the money in the first. */
export function useStrikes(symbol: string, expiries: string[]) {
  const [got, setGot] = useState<{ key: string; strikes: number[]; atm: number } | null>(null), key = [symbol, ...expiries].join(' ')
  useEffect(() => {
    const [name, ...wanted] = key.split(' ')
    if (!wanted.length) return
    let on = true
    Promise.allSettled(wanted.map(e => chainOf(name, e))).then(all => {
      const chains = all.flatMap(x => (x.status === 'fulfilled' ? [x.value] : []))
      if (on) setGot({ key, strikes: [...new Set(chains.flatMap(c => c.rows.map(r => r.strike)))].sort((a, b) => a - b), atm: chains[0]?.atm_strike ?? 0 })
    })
    return () => { on = false }
  }, [key])
  return got?.key === key ? got : null
}

function StrikeSelect({ symbol, expiry, value, onChange, label }: { symbol: string; expiry: string; value: number; onChange: (v: number) => void; label: string }) {
  const s = useStrikes(symbol, [expiry])
  useEffect(() => { if (s && s.strikes.length && !s.strikes.includes(value)) onChange(s.strikes.reduce((a, k) => (Math.abs(k - (value || s.atm)) < Math.abs(a - (value || s.atm)) ? k : a))) }, [s, value, onChange])
  return <select className="input" aria-label={label} value={value} onChange={e => onChange(+e.target.value)} disabled={!s}>{!s ? <option value={value}>Loading…</option> : s.strikes.map(k => <option key={k} value={k}>{strike(k)}{k === s.atm ? ' (ATM)' : ''}</option>)}</select>
}

type Mode = 'straddle' | 'strangle' | 'moving' | 'custom'
const MODES: Record<Mode, string> = { straddle: 'Straddle', strangle: 'Strangle', moving: 'Moving ATM straddle', custom: 'Custom' }
export function SetDialog({ symbol, expiries, atm, edit, onSave, onClose }: { symbol: string; expiries: string[]; atm: number; edit?: OptionSet; onSave: (s: Pick<OptionSet, 'expiry' | 'legs'>) => void; onClose: () => void }) {
  const kind = edit && kindOf(edit), had = edit?.legs ?? []
  const [mode, setMode] = useState<Mode>(kind === 'Moving' ? 'moving' : kind === 'Strangle' ? 'strangle' : kind === 'Custom' ? 'custom' : 'straddle')
  const [expiry, setExpiry] = useState(had[0]?.expiry ?? edit?.expiry ?? expiries[0]), [auto, setAuto] = useState(edit ? !edit.legs && !edit.expiry : true)
  const [ce, setCe] = useState(had.find(l => l.right === 'CE')?.strike ?? atm), [pe, setPe] = useState(had.find(l => l.right === 'PE')?.strike ?? atm)
  const [legs, setLegs] = useState<ChartLeg[]>(had.length ? had : [{ right: 'CE', strike: atm, expiry: expiries[0], lots: 1 }, { right: 'PE', strike: atm, expiry: expiries[0], lots: 1 }])
  const s = useStrikes(symbol, [expiry])
  const pick = (m: Mode) => { // a strangle starts one strike out on each side
    if (m === 'strangle' && ce === pe && s?.strikes.length) { const i = s.strikes.indexOf(ce); setCe(s.strikes[Math.min(i + 1, s.strikes.length - 1)]); setPe(s.strikes[Math.max(i - 1, 0)]) }
    setMode(m)
  }
  const put = (i: number, change: Partial<ChartLeg>) => setLegs(l => l.map((x, j) => (j === i ? { ...x, ...change } : x)))
  const both = (a: number, b: number): ChartLeg[] => [{ right: 'CE', strike: a, expiry, lots: 1 }, { right: 'PE', strike: b, expiry, lots: 1 }]
  const good = mode !== 'custom' || (legs.length > 0 && legs.every(l => Number.isInteger(l.lots) && l.lots !== 0 && Math.abs(l.lots) <= 100 && l.strike > 0))
  const save = () => onSave(mode === 'moving' ? { expiry: auto ? null : expiry, legs: null } : { expiry: null, legs: mode === 'straddle' ? both(ce, ce) : mode === 'strangle' ? both(ce, pe) : legs })
  const listed = [...new Set([...expiries, ...had.map(l => l.expiry)])].sort()
  const when = <label className="field"><span>Expiry</span><select className="input" value={mode === 'moving' && auto ? '' : expiry} onChange={e => { setAuto(!e.target.value); if (e.target.value) setExpiry(e.target.value) }}>{mode === 'moving' && <option value="">Nearest, moving on as each ends</option>}{listed.map(e => <option key={e} value={e}>{shortDay(e)}</option>)}</select></label>
  return <Dialog wide title={edit ? 'Edit strategy' : 'Add strategy'} onClose={onClose} foot={<><span className="grow" /><button className="btn" onClick={onClose}>Cancel</button><button className="btn dark" disabled={!good} onClick={save}>{edit ? 'Save' : 'Add'}</button></>}>
    <Seg blue label="Kind" value={mode} onChange={pick} options={(Object.keys(MODES) as Mode[]).map(id => ({ id, label: MODES[id] }))} />
    {mode !== 'custom' ? <div className="form">{when}
      {mode === 'straddle' && <label className="field"><span>Strike of the CE and the PE</span><StrikeSelect symbol={symbol} expiry={expiry} value={ce} onChange={setCe} label="Strike" /></label>}
      {mode === 'strangle' && <><label className="field"><span>CE strike</span><StrikeSelect symbol={symbol} expiry={expiry} value={ce} onChange={setCe} label="CE strike" /></label>
        <label className="field"><span>PE strike</span><StrikeSelect symbol={symbol} expiry={expiry} value={pe} onChange={setPe} label="PE strike" /></label></>}
      {mode === 'moving' && <p className="note">At every point this is the CE and the PE at the strike that was at the money then. It shows what an ATM straddle cost through the day, not the profit of one trade.</p>}
    </div> : <><ul className="set-legs">{legs.map((l, i) => <li key={i}>
      <button className={`bs ${l.lots >= 0 ? 'buy' : 'sell'}`} aria-pressed aria-label={`${l.lots >= 0 ? 'Bought' : 'Sold'}. Switch side`} onClick={() => put(i, { lots: -l.lots })}>{l.lots >= 0 ? 'B' : 'S'}</button>
      <input className="input" type="number" min={1} max={100} aria-label="Lots" value={Math.abs(l.lots) || ''} onChange={e => put(i, { lots: (l.lots < 0 ? -1 : 1) * Math.abs(Math.trunc(e.target.valueAsNumber || 0)) })} />
      <select className="input" aria-label="Expiry" value={l.expiry} onChange={e => put(i, { expiry: e.target.value })}>{listed.map(e => <option key={e} value={e}>{shortDay(e)}</option>)}</select>
      <StrikeSelect symbol={symbol} expiry={l.expiry} value={l.strike} onChange={v => put(i, { strike: v })} label="Strike" />
      <select className="input" aria-label="Type" value={l.right} onChange={e => put(i, { right: e.target.value as Right })}><option>CE</option><option>PE</option></select>
      <button className="x" aria-label="Remove" disabled={legs.length === 1} onClick={() => setLegs(legs.filter((_, j) => j !== i))}>×</button></li>)}</ul>
      <button className="btn" disabled={legs.length >= 8} onClick={() => setLegs([...legs, { ...legs[legs.length - 1], right: legs[legs.length - 1].right === 'CE' ? 'PE' : 'CE' }])}>Add another option</button>
      <p className="note">Bought options add to the price and sold ones take away, each counted once per lot.</p></>}
  </Dialog>
}

/** What to do with the list: every page that shows it offers the same. */
export function setActions(sets: OptionSet[], change: (s: OptionSet[]) => void) {
  return {
    add: (s: Pick<OptionSet, 'expiry' | 'legs'>) => { const made = { ...s, id: newId(), slot: nextSlot(sets), hidden: false }; change([...sets, made]); return made.id },
    edit: (id: string, s: Partial<OptionSet>) => change(sets.map(x => (x.id === id ? { ...x, ...s } : x))),
    remove: (id: string) => change(sets.filter(x => x.id !== id)),
    clear: () => change([]),
  }
}
