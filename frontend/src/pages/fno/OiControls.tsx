/** The choices shared by the open interest charts: expiries, strike range and the moments compared. */
import { useMemo, useState, type CSSProperties } from 'react'
import { DASH, shortDay, strike } from './format'

const DAY = 864e5
const AROUND = [5, 10, 15, 20, 25], FIRST = 6
/** Every strike, or some each side of the money, or a range set by hand. */
export type Reach = { each: number | null; min?: number; max?: number }
export const USUAL: Reach = { each: 10 }

export function inReach(strikes: number[], atm: number | null, r: Reach): number[] {
  if (r.min != null || r.max != null) return strikes.filter(k => k >= (r.min ?? -Infinity) && k <= (r.max ?? Infinity))
  if (r.each == null || atm == null) return strikes
  const i = strikes.reduce((best, k, j) => (Math.abs(k - atm) < Math.abs(strikes[best] - atm) ? j : best), 0)
  return strikes.slice(Math.max(0, i - r.each), i + r.each + 1)
}

const daysText = (n: number) => (n === 0 ? 'today' : `${Math.abs(n)} ${Math.abs(n) === 1 ? 'day' : 'days'}${n < 0 ? ' ago' : ''}`)
const today = () => new Date(Date.now() + 5.5 * 36e5).toISOString().slice(0, 10) // in India
export function Expiries({ all, picked, onPick }: { all: string[]; picked: string[]; onPick: (e: string[]) => void }) {
  const [more, setMore] = useState(false)
  const weekly = (e: string) => all.some(x => x > e && x.slice(0, 7) === e.slice(0, 7)), days = (e: string) => Math.round((Date.parse(e) - Date.parse(today())) / DAY)
  const shown = more ? all : all.filter((e, i) => i < FIRST || picked.includes(e))
  return <fieldset className="ctl-group"><legend>Expiries included</legend>
    {shown.map(e => <label key={e} className="check"><input type="checkbox" checked={picked.includes(e)} disabled={picked.length === 1 && picked[0] === e} onChange={() => onPick(picked.includes(e) ? picked.filter(x => x !== e) : [...picked, e].sort())} />
      {shortDay(e)} <span className="mut">({daysText(days(e))})</span>{weekly(e) && <span className="tag" title="Weekly expiry">W</span>}</label>)}
    {all.length > FIRST && <button className="link" onClick={() => setMore(!more)}>{more ? 'Show fewer' : `Show all ${all.length}`}</button>}
  </fieldset>
}

export function StrikeRange({ strikes, atm, reach, onReach }: { strikes: number[]; atm: number | null; reach: Reach; onReach: (r: Reach) => void }) {
  const shown = inReach(strikes, atm, reach), lo = shown[0], hi = shown.at(-1), custom = reach.min != null || reach.max != null
  const end = (name: string, now: number | undefined, set: (k: number) => Reach, ok: (k: number) => boolean) => {
    const i = strikes.indexOf(now!), go = (by: number) => { const k = strikes[i + by]; if (k != null && ok(k)) onReach(set(k)) }
    return <div><span className="mut">{name}</span><span className="step"><button aria-label={`Lower ${name.toLowerCase()} strike`} onClick={() => go(-1)}>−</button>
      <select className="input bare" aria-label={`${name} strike`} value={now ?? ''} onChange={e => onReach(set(+e.target.value))}>{strikes.filter(ok).map(k => <option key={k} value={k}>{strike(k)}</option>)}</select>
      <button aria-label={`Higher ${name.toLowerCase()} strike`} onClick={() => go(1)}>+</button></span></div>
  }
  return <fieldset className="ctl-group"><legend>Strike range</legend><button className="link reset" onClick={() => onReach(USUAL)}>Reset</button>
    {lo == null ? <p className="mut">{DASH}</p> : <div className="ends">{end('Min', lo, k => ({ each: null, min: k, max: hi }), k => k <= hi!)}{end('Max', hi, k => ({ each: null, min: lo, max: k }), k => k >= lo)}</div>}
    <span className="mut">Strikes above and below ATM</span>
    <div className="r wrap"><button className="btn mini" aria-pressed={!custom && reach.each == null} onClick={() => onReach({ each: null })}>Show all</button>
      {AROUND.map(n => <button key={n} className="btn mini" aria-pressed={!custom && reach.each === n} onClick={() => onReach({ each: n })}>{n}</button>)}</div>
  </fieldset>
}

const clockOf = (iso: string) => new Date(iso).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Kolkata' }).toUpperCase()
const LASTS: [string, number][] = [['Last 5 mins', 5], ['Last 10 mins', 10], ['Last 15 mins', 15], ['Last 30 mins', 30], ['Last 1 hr', 60], ['Last 2 hrs', 120], ['Last 3 hrs', 180]]
/** Two moments of a day. No start is the close before, and no end is now. */
export interface Between { start: string | null; end: string | null }
export const FULL_DAY: Between = { start: null, end: null }

export function DaySlider({ at, value, onChange }: { at: string[]; value: Between; onChange: (b: Between) => void }) {
  const n = at.length, a = value.start == null ? 0 : Math.max(at.indexOf(value.start) + 1, 0), b = value.end == null ? n : Math.max(at.indexOf(value.end) + 1, 1)
  const set = (x: number, y: number) => onChange({ start: x <= 0 ? null : at[x - 1], end: y >= n ? null : at[y - 1] })
  const label = (i: number) => (i === 0 ? '9:15 AM' : clockOf(at[i - 1])), hint = (i: number) => (i === 0 ? '9:15 AM, from the close before' : clockOf(at[i - 1]))
  const back = useMemo(() => LASTS.map(([, m]) => { const t = Date.parse(at[n - 1]) - m * 6e4; return at.reduce((k, x, j) => (Date.parse(x) <= t ? j + 1 : k), 0) }), [at, n])
  return <div className="day-slider">
    <div className="r"><b>{label(a)}</b><div className="two-ends" style={{ '--a': `${(a / n) * 100}%`, '--b': `${(b / n) * 100}%` } as CSSProperties}>
      <input type="range" min={0} max={n} value={a} aria-label="From" aria-valuetext={hint(a)} onChange={e => set(Math.min(+e.target.value, b - 1), b)} />
      <input type="range" min={0} max={n} value={b} aria-label="To" aria-valuetext={hint(b)} onChange={e => set(a, Math.max(+e.target.value, a + 1))} /></div><b>{label(b)}</b></div>
    <div className="r wrap">{LASTS.map(([name], i) => <button key={name} className="btn mini" disabled={back[i] <= 0} aria-pressed={b === n && a === back[i] && a > 0} onClick={() => set(back[i], n)}>{name}</button>)}
      <button className="btn mini" aria-pressed={a === 0 && b === n} onClick={() => onChange(FULL_DAY)}>Full day</button></div>
  </div>
}
