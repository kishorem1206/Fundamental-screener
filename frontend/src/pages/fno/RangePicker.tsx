import { useEffect, useMemo, useState, type CSSProperties, type KeyboardEvent } from 'react'
import { icons } from './icons'
import { useDismiss } from './ui'

export type Range = [from: string, to: string]
const utc = (iso: string) => new Date(iso + 'T00:00:00Z')
const iso = (d: Date) => d.toISOString().slice(0, 10)
export const plusDays = (day: string, n: number) => { const d = utc(day); d.setUTCDate(d.getUTCDate() + n); return iso(d) }
const plusMonths = (month: string, n: number) => { const d = utc(month + '-01'); d.setUTCMonth(d.getUTCMonth() + n); return iso(d).slice(0, 7) }
const say = (day: string, o: Intl.DateTimeFormatOptions) => utc(day).toLocaleDateString('en-GB', { ...o, timeZone: 'UTC' })
const dayMonth = (day: string) => say(day, { day: '2-digit', month: 'short' })
const monthName = (month: string) => say(month + '-01', { month: 'long', year: 'numeric' })
const full = (day: string) => `${say(day, { day: '2-digit', month: 'short', year: 'numeric' })}, ${say(day, { weekday: 'long' })}`
export const rangeText = ([from, to]: Range) => from.slice(0, 4) === to.slice(0, 4) ? `${dayMonth(from)} to ${dayMonth(to)}`
  : `${say(from, { day: '2-digit', month: 'short', year: 'numeric' })} to ${say(to, { day: '2-digit', month: 'short', year: 'numeric' })}`
const PRESETS = [['Last 7 days', 7], ['Last 2 weeks', 14], ['Last 30 days', 30], ['Last 60 days', 60], ['Last year', 366], ['Last 3 years', 1097], ['All stored', 1e4]] as const
const WEEK = ['Su', 'Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa']

/** A button showing the range, opening a month calendar. Only `days`, given oldest first, can be picked. */
export function RangePicker({ label, days, value, usual, onChange }: { label: string; days: string[]; value: Range; usual: Range; onChange: (r: Range) => void }) {
  const [open, setOpen] = useState(false)
  const box = useDismiss(open, () => setOpen(false))
  return <div className="menu ranger" ref={box}>
    <button className="btn" aria-haspopup="dialog" aria-expanded={open} aria-label={`${label}, ${rangeText(value)}`} onClick={() => setOpen(!open)}>{icons.calendar}{rangeText(value)}</button>
    {open && <Panel label={label} days={days} value={value} usual={usual} onApply={r => { onChange(r); setOpen(false) }} />}
  </div>
}

/** One day, with buttons for the trading day before and after it. */
export function DayPicker({ label, days, value, onChange }: { label: string; days: string[]; value: string; onChange: (day: string) => void }) {
  const [open, setOpen] = useState(false)
  const box = useDismiss(open, () => setOpen(false)), i = days.indexOf(value), go = (by: number) => onChange(days[i + by])
  return <div className="day-picker"><div className="menu ranger" ref={box}>
    <button className="btn" aria-haspopup="dialog" aria-expanded={open} aria-label={`${label}, ${full(value)}`} onClick={() => setOpen(!open)}>{icons.calendar}{say(value, { day: '2-digit', month: 'short', year: 'numeric' })}</button>
    {open && <Panel single label={label} days={days} value={[value, value]} usual={[value, value]} onApply={r => { onChange(r[1]); setOpen(false) }} />}</div>
    <button className="btn mini" aria-label="Trading day before" disabled={i <= 0} onClick={() => go(-1)}>‹</button><button className="btn mini" aria-label="Trading day after" disabled={i >= days.length - 1} onClick={() => go(1)}>›</button>
  </div>
}

function Panel({ label, days, value, usual, onApply, single }: { label: string; days: string[]; value: Range; usual: Range; onApply: (r: Range) => void; single?: boolean }) {
  const [draft, setDraft] = useState(value)
  const [end, setEnd] = useState<0 | 1>(0) // which end the next click sets
  const [month, setMonth] = useState(value[0].slice(0, 7))
  const [listing, setListing] = useState(false)
  const [at, setAt] = useState(value[0]) // the day the arrow keys are on
  const [moved, setMoved] = useState(false)
  const open = useMemo(() => new Set(days), [days])
  const first = days[0], last = days[days.length - 1]
  const months = useMemo(() => [...new Set(days.map(d => d.slice(0, 7)))].reverse(), [days])
  useEffect(() => { if (moved) document.getElementById('day-' + at)?.focus() }, [at, moved])

  const show = (day: string) => { setMonth(day.slice(0, 7)); setAt(day); setMoved(false); setListing(false) }
  const choose = (day: string) => {
    if (single) { onApply([day, day]); return }
    setAt(day)
    if (end === 0) { setDraft([day, day > draft[1] ? day : draft[1]]); setEnd(1) }
    else if (day < draft[0]) setDraft([day, draft[1]]) // before the start: it is a new start
    else { setDraft([draft[0], day]); setEnd(0) }
  }
  const presets = PRESETS.filter(([, n]) => n <= 60 || n === 1e4 || first < plusDays(last, -n))
  const recent = (n: number): Range => [days.find(d => d > plusDays(last, -n)) ?? last, last]
  const keys = (e: KeyboardEvent) => {
    const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }[e.key]
    if (!step) return
    e.preventDefault()
    let d = plusDays(at, step) // skip over days that cannot be picked
    while (d >= first && d <= last && !open.has(d)) d = plusDays(d, step)
    if (d < first || d > last) return
    setAt(d); setMonth(d.slice(0, 7)); setMoved(true)
  }
  const lead = utc(month + '-01').getUTCDay(), size = +plusDays(plusMonths(month, 1) + '-01', -1).slice(8)
  const cells = Array.from({ length: size }, (_, i) => `${month}-${String(i + 1).padStart(2, '0')}`)
  const tabbable = cells.includes(at) && open.has(at) ? at : cells.find(d => open.has(d))
  return <div className={single ? 'pop range-pop single' : 'pop range-pop'} role="dialog" aria-label={label}>
    {!single && <div className="ends">{(['From', 'To'] as const).map((name, i) => <div key={name}><span className="mut">{name}</span>
      <button className="btn" aria-pressed={end === i} aria-label={`${name}, ${full(draft[i])}`} onClick={() => { setEnd(i as 0 | 1); show(draft[i]) }}>{full(draft[i])}</button></div>)}</div>}
    <div className="cal-body"><div>
      <div className="cal-head"><button className="x" aria-label="Earlier month" disabled={month <= first.slice(0, 7)} onClick={() => { setMonth(plusMonths(month, -1)); setListing(false) }}>‹</button>
        <button className="btn" aria-expanded={listing} onClick={() => setListing(!listing)}>{monthName(month)} ▾</button>
        <button className="x" aria-label="Later month" disabled={month >= last.slice(0, 7)} onClick={() => { setMonth(plusMonths(month, 1)); setListing(false) }}>›</button></div>
      {listing ? <div className="month-list">{months.map(m => <button key={m} aria-current={m === month} onClick={() => { setMonth(m); setListing(false) }}>{monthName(m)}</button>)}</div>
        : <div className="cal" role="group" aria-label={monthName(month)} onKeyDown={keys}>{WEEK.map(w => <span key={w} className="mut" aria-hidden>{w}</span>)}
          {cells.map((d, i) => <button key={d} id={'day-' + d} style={i ? undefined : { gridColumnStart: lead + 1 } as CSSProperties} disabled={!open.has(d)} tabIndex={d === tabbable ? 0 : -1}
            className={d === draft[0] || d === draft[1] ? 'edge' : d > draft[0] && d < draft[1] ? 'in' : undefined} aria-pressed={d === draft[0] || d === draft[1]} aria-label={full(d)} onClick={() => choose(d)}>{i + 1}</button>)}</div>}
    </div>
      {!single && <div className="presets">{presets.map(([name, n]) => { const r = recent(n); return <button key={name} className="btn" aria-pressed={r[0] === draft[0] && r[1] === draft[1]} onClick={() => { setDraft(r); setEnd(0); show(r[0]) }}>{name}</button> })}</div>}</div>
    {!single && <footer><button className="btn" onClick={() => { setDraft(usual); setEnd(0); show(usual[0]) }}>Reset</button><button className="btn dark" onClick={() => onApply(draft)}>Apply</button></footer>}
  </div>
}
