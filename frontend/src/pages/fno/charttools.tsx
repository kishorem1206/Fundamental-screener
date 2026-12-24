/** What the Live charts and Straddles pages have in common: settings, the interval in use and the strategy list. */
import { useCallback, useRef, useState, type ReactNode } from 'react'
import type { ChartLeg, Every, Status, StrategyLine, TimeCharts } from './api'
import { icons } from './icons'
import { colorOf, kindOf, MOST, movedBy, MoveNote, nameOf, priceText, SetDialog, setActions, type OptionSet } from './sets'
import { usualSpan, type ChartAsk, type Span } from './timecharts'
import { Confirm, Dialog, Menu, Seg } from './ui'

export type Size = 'short' | 'usual' | 'tall'
export interface Look { size: Size; off: string[]; noSpot: string[] }
const PLAIN: Look = { size: 'usual', off: [], noSpot: [] }
export const HEIGHT: Record<Size, number> = { short: 190, usual: 260, tall: 380 }
const KEY = 'fno:time-charts'

/** Chart size, which charts are shown and which leave out the share price. Kept in this browser. */
export function useLook() {
  const [look, set] = useState<Look>(() => { try { return { ...PLAIN, ...JSON.parse(localStorage.getItem(KEY) ?? '{}') } } catch { return PLAIN } })
  const change = useCallback((next: Partial<Look>) => set(was => {
    const made = { ...was, ...next }
    try { localStorage.setItem(KEY, JSON.stringify(made)) } catch { /* private window */ }
    return made
  }), [])
  return [look, change] as const
}

let kept: { every: Every | null; years: string } = { every: null, years: '1' } // the same on both pages, until reload
/** What charts within the day can use: Kite, or minutes saved from NSE. */
export interface Within { on: boolean; fresh: boolean /* up to the newest day there is */; usual: Every }
const YOUNG = 3 // saved days. Until then a point a day says more, so that is shown first.
export function withinDay(s: Status | null, symbol: string): Within {
  if (s?.kite.connected) return { on: true, fresh: true, usual: '5m' }
  const m = s?.minutes, on = !!m?.symbols.includes(symbol)
  return { on, fresh: on && (m!.last ?? '').slice(0, 10) >= (s!.closes.last ?? ''), usual: on && m!.days >= YOUNG ? '5m' : '1d' }
}
export function useTime(within: Within) {
  const [state, setState] = useState(kept)
  const every: Every = within.on ? state.every ?? within.usual : '1d'
  const [span, setSpan] = useState<Span>(() => usualSpan(every)), was = useRef(every)
  if (was.current !== every) { was.current = every; setSpan(usualSpan(every)) } // Kite connected or dropped
  const put = (next: Partial<typeof kept>) => { kept = { ...kept, ...next }; setState(kept) }
  return { every, years: state.years, span, setSpan, setEvery: (e: Every) => put({ every: e }), setYears: (y: string) => { put({ years: y }); setSpan(s => ({ ...s, end: null })) } }
}
export const specs = (sets: OptionSet[]) => sets.map(s => ({ expiry: s.legs ? null : s.expiry, legs: s.legs }))
export type LineOf = (s: ChartAsk['strategies'] extends (infer T)[] | undefined ? T : never) => StrategyLine | null
export const lineFor = (lineOf: LineOf, s: OptionSet) => lineOf(specs([s])[0])

/** The options of a set today: a moving straddle gives the one it is on now. */
export function legsNow(s: OptionSet, d: TimeCharts | null, line: StrategyLine | null): ChartLeg[] | null {
  if (s.legs) return s.legs
  const at = line ? line.strike.reduce<number>((found, k, i) => (k == null ? found : i), -1) : -1, expiry = s.expiry ?? d?.nearest[at]
  return at < 0 || !expiry ? null : (['CE', 'PE'] as const).map(right => ({ right, strike: line!.strike[at]!, expiry, lots: 1 }))
}

export interface SetListProps {
  symbol: string; sets: OptionSet[]; change: (s: OptionSet[]) => void; d: TimeCharts | null; lineOf: LineOf
  onBuilder: (legs: ChartLeg[]) => void; picked?: string; onPick?: (id: string) => void; children?: ReactNode
}
/** The strategies being watched, each with its colour, latest price, show or hide, and a menu. */
export function SetList({ symbol, sets, change, d, lineOf, onBuilder, picked, onPick, children }: SetListProps) {
  const [form, setForm] = useState<{ edit?: OptionSet } | null>(null), [clearing, setClearing] = useState(false)
  const act = setActions(sets, change), last = (d?.at.length ?? 0) - 1
  const listed = d?.expiries ?? []
  return <>
    <ul className="sets">{children}{sets.map(s => {
      const line = lineFor(lineOf, s), legs = legsNow(s, d, line), kind = kindOf(s), over = !!d && (s.legs?.some(l => !listed.includes(l.expiry)) || (!!s.expiry && !listed.includes(s.expiry)))
      const text = <><b title={nameOf(s, true)}>{nameOf(s)}</b><small>{over ? 'Expired' : <>{priceText(line, last)} <MoveNote v={movedBy(line, last)} /></>}</small></>
      return <li key={s.id} className={[s.hidden && 'off', picked === s.id && 'on'].filter(Boolean).join(' ')}><i style={{ background: colorOf(s.slot) }} />
        {onPick ? <button className="what" aria-pressed={picked === s.id} onClick={() => onPick(s.id)}>{text}</button> : <span className="what">{text}</span>}
        {kind !== 'Moving' && <span className="tag">{kind}</span>}
        <button className="x" aria-pressed={!s.hidden} aria-label={`Show ${nameOf(s)}`} title={s.hidden ? 'Show' : 'Hide'} onClick={() => act.edit(s.id, { hidden: !s.hidden })}>{s.hidden ? icons.hidden : icons.eye}</button>
        <Menu label={`More for ${nameOf(s)}`} items={[
          { label: 'Edit', go: () => setForm({ edit: s }) },
          ...(sets.length < MOST ? [{ label: 'Duplicate', go: () => { act.add({ expiry: s.expiry, legs: s.legs }) } }] : []),
          ...(legs && !over ? [{ label: 'Open in Strategy', go: () => onBuilder(legs) }] : []),
          { label: 'Remove', bad: true, go: () => act.remove(s.id) }]} /></li>
    })}</ul>
    {!sets.length && <p className="note">No strategies yet. Add a straddle, a strangle or your own mix.</p>}
    <div className="r wrap"><button className="btn dark grow" disabled={!d?.atm || sets.length >= MOST} title={sets.length >= MOST ? `Up to ${MOST} at a time` : undefined} onClick={() => setForm({})}>{icons.plus}Add strategy</button>
      <button className="btn" disabled={!sets.length} onClick={() => setClearing(true)}>Clear all</button></div>
    {form && d?.atm && <SetDialog symbol={symbol} expiries={listed} atm={d.atm} edit={form.edit} onClose={() => setForm(null)}
      onSave={s => { if (form.edit) act.edit(form.edit.id, s); else { const id = act.add(s); onPick?.(id) } setForm(null) }} />}
    {clearing && <Confirm title="Clear every strategy?" action="Clear all" onClose={() => setClearing(false)} onYes={() => { act.clear(); setClearing(false) }}>This empties the {symbol} list on both the Live charts and the Straddles page.</Confirm>}
  </>
}

export function LookDialog({ look, change, charts, onClose }: { look: Look; change: (l: Partial<Look>) => void; charts: Record<string, string>; onClose: () => void }) {
  const ids = Object.keys(charts), flip = (list: string[], id: string) => (list.includes(id) ? list.filter(x => x !== id) : [...list, id])
  return <Dialog title="Chart settings" onClose={onClose} foot={<><button className="btn" onClick={() => change(PLAIN)}>Reset</button><span className="grow" /><button className="btn dark" onClick={onClose}>Done</button></>}>
    <div className="form look"><div className="field"><span>Chart height</span><Seg blue label="Chart height" value={look.size} onChange={size => change({ size })} options={[{ id: 'short', label: 'Short' }, { id: 'usual', label: 'Usual' }, { id: 'tall', label: 'Tall' }]} /></div>
      {ids.length > 0 && <table className="plain"><thead><tr><th scope="col">Chart</th><th scope="col">Show</th><th scope="col">With the price line</th></tr></thead><tbody>{ids.map(id => <tr key={id}><th scope="row">{charts[id]}</th>
        <td><input type="checkbox" aria-label={`Show ${charts[id]}`} checked={!look.off.includes(id)} onChange={() => change({ off: flip(look.off, id) })} /></td>
        <td><input type="checkbox" aria-label={`Price line on ${charts[id]}`} checked={!look.noSpot.includes(id)} onChange={() => change({ noSpot: flip(look.noSpot, id) })} /></td></tr>)}</tbody></table>}</div>
  </Dialog>
}
