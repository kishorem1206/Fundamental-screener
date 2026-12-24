/** Charts that share one time axis: the interval and period picker, the lines, and the strip with the pointed-at time. */
import { memo, useEffect, useId, useMemo, useRef, useState, useSyncExternalStore, type KeyboardEvent, type PointerEvent, type ReactNode } from 'react'
import { api, type ChartLeg, type Every, type StrategyLine, type TimeCharts } from './api'
import { spaced, stripes, Stripes, ticks, useWidth, type Ref } from './charts'
import { DASH, month, num, shortDay, signedPct } from './format'
import { icons } from './icons'
import { Seg } from './ui'

export type Points = (number | null)[]
export const EVERY: Record<Every, string> = { '1m': '1m', '5m': '5m', '15m': '15m', '30m': '30m', '1h': '1hr', '1d': '1d' }
/** How many points are in view until the period is changed: about one session, or three months of days. */
const USUAL: Record<Every, number> = { '1m': 120, '5m': 75, '15m': 75, '30m': 65, '1h': 70, '1d': 62 }
const FEWEST = 8, LEFT = 56, RIGHT = 28, AXIS = 58, FOOT = 22

/** The part in view. `end` null stays with the newest point as more arrive. */
export interface Span { size: number; end: number | null }
export const usualSpan = (every: Every): Span => ({ size: every === '1d' && innerWidth < 700 ? 22 : USUAL[every], end: null }) // a month of days on a phone, so bars stay readable
export function ends(span: Span, n: number): [number, number] {
  const last = Math.min(span.end ?? n - 1, n - 1)
  return [Math.max(0, last - span.size + 1), Math.max(last, 0)]
}

/** The part of a chart in view, as the Explain panel asks for it. The latest point is left open, so a new minute is not a new choice. */
export const inView = (span: Span, at: string[]) => ({ size: span.size, end: span.end == null || span.end >= at.length - 1 ? null : at[span.end] })

const daily = (iso: string) => iso.length === 10
const time = (iso: string) => { const h = +iso.slice(11, 13); return `${h % 12 || 12}:${iso.slice(14, 16)} ${h < 12 ? 'am' : 'pm'}` }
export const moment = (iso: string) => (daily(iso) ? new Date(iso).toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }) : `${shortDay(iso.slice(0, 10))}, ${time(iso)}`)
const newDay = (at: string[], i: number) => i === 0 || at[i].slice(0, 10) !== at[i - 1].slice(0, 10)

function labels(at: string[], a: number, b: number): Ref[] {
  const all = Array.from({ length: b - a + 1 }, (_, i) => a + i)
  if (!daily(at[a])) return all.map(i => ({ value: i, label: newDay(at, i) ? shortDay(at[i].slice(0, 10)) : time(at[i]) }))
  return b - a < 130 ? all.map(i => ({ value: i, label: shortDay(at[i]) })) : all.filter(i => i === a || at[i].slice(0, 7) !== at[i - 1].slice(0, 7)).map(i => ({ value: i, label: month(at[i]) }))
}

/** The moment pointed at, shared by every chart on a page. Kept outside React state so that only the charts follow the pointer, not the page. */
export interface Hover { get: () => number | null; set: (i: number | null) => void; sub: (f: () => void) => () => void }
export function makeHover(): Hover {
  let at: number | null = null
  const all = new Set<() => void>()
  return { get: () => at, set: i => { if (i !== at) { at = i; all.forEach(f => f()) } }, sub: f => { all.add(f); return () => { all.delete(f) } } }
}
const useHover = (h: Hover) => useSyncExternalStore(h.sub, h.get)

/** Asks again every 20 seconds while prices are live, and sooner while candles are still coming in. */
export interface ChartAsk { symbol: string; every: Every; years: number; strategies?: SetSpec[]; [more: string]: unknown }
export interface SetSpec { expiry: string | null; legs: ChartLeg[] | null }
const specKey = (s: SetSpec) => JSON.stringify([s.expiry, s.legs])
export function useTimeCharts(ask: ChartAsk) {
  const [got, setGot] = useState<{ d: TimeCharts; ask: ChartAsk } | null>(null)
  const [error, setError] = useState('')
  const body = JSON.stringify(ask)
  useEffect(() => {
    const abort = new AbortController()
    let timer = 0
    const load = async () => {
      let wait = 20_000, again = true
      if (!document.hidden) {
        try {
          const d = await api.timeCharts(JSON.parse(body), abort.signal)
          setGot({ d, ask: JSON.parse(body) }); setError('')
          again = d.live
          if (d.loading) wait = 2500
        } catch (e) {
          if (abort.signal.aborted) return
          setError((e as Error).message)
        }
      }
      if (again && !abort.signal.aborted) timer = window.setTimeout(load, wait)
    }
    timer = window.setTimeout(load, 60) // ticking several boxes asks once
    return () => { abort.abort(); clearTimeout(timer) }
  }, [body])
  const good = got && got.d.symbol === ask.symbol && got.d.every === ask.every ? got : null
  // Looked up by what was asked for, because the list may have changed since.
  const lineOf = useMemo(() => {
    const lines = new Map(good?.ask.strategies?.map((s, i) => [specKey(s), good.d.strategies?.[i] ?? null]))
    return (s: SetSpec): StrategyLine | null => lines.get(specKey(s)) ?? null
  }, [good])
  return { d: good?.d ?? null, asked: good?.ask ?? null, lineOf, error }
}

export interface TimeLine { name: string; color: string; values: Points; dash?: string; strong?: boolean; note?: (i: number) => ReactNode }
interface ChartProps {
  label: string; at: string[]; span: [number, number]; hover: Hover
  lines: TimeLine[]; spot?: { name: string; values: Points; before: Points; shared?: boolean; axis?: boolean }; format: (v: number) => string; tick?: (v: number, step: number) => string
  height?: number; zero?: boolean; waiting?: boolean; empty?: string
}
const known = (v: Points, a: number, b: number) => v.slice(a, b + 1).filter((x): x is number => x != null)
const scale = (values: number[], top: number, bottom: number, zero?: boolean) => {
  let lo = Math.min(...values), hi = Math.max(...values)
  if (zero) { lo = Math.min(lo, 0); hi = Math.max(hi, 0) }
  const pad = (hi - lo) * 0.07 || Math.abs(hi) * 0.01 || 1
  lo -= pad; hi += pad
  return { lo, hi, y: (v: number) => bottom - ((v - lo) / (hi - lo)) * (bottom - top) }
}
type Scale = ReturnType<typeof scale>
/** With zero at the bottom, so that bars stand on the axis, unless some values are below it. */
const onAxis = (values: number[], bottom: number): Scale => {
  const s = scale(values, 8, bottom, true)
  return values.some(v => v < 0) ? s : { lo: 0, hi: s.hi, y: v => bottom - (v / s.hi) * (bottom - 8) }
}
const path = (values: Points, a: number, b: number, x: (i: number) => number, y: (v: number) => number) => {
  let d = '', pen = false
  for (let i = a; i <= b; i++) {
    const v = values[i]
    if (v == null) { pen = false; continue }
    d += `${pen ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}${pen ? '' : 'h0'}`
    pen = true
  }
  return d
}

const RightAxis = ({ s, right, height, format }: { s: Scale; right: number; height: number; format: (v: number, step: number) => string }) => {
  const marks = ticks(s.lo, s.hi, Math.max(3, height / 60)), step = marks.length > 1 ? marks[1] - marks[0] : 1
  return <>{marks.map(t => <g key={t}><line x1={right} x2={right + 5} y1={s.y(t)} y2={s.y(t)} className="axis" /><text x={right + 9} y={s.y(t) + 4}>{format(t, step)}</text></g>)}</>
}

/** Everything that stays put while the pointer moves. */
const Still = memo(function Still({ at, a, b, width, height, lines, spot, s, own, format, tick, zero }: {
  at: string[]; a: number; b: number; width: number; height: number; lines: TimeLine[]; spot?: ChartProps['spot']; s: Scale; own: Scale | null
  format: (v: number) => string; tick?: ChartProps['tick']; zero?: boolean
}) {
  const bottom = height - FOOT, right = width - (spot?.axis ? AXIS : RIGHT), x = (i: number) => LEFT + ((i - a) / Math.max(b - a, 1)) * (right - LEFT)
  let opening = daily(at[a]) ? -1 : b
  while (opening >= a && !newDay(at, opening)) opening--
  const marks = ticks(s.lo, s.hi, Math.max(3, height / 60)), step = marks.length > 1 ? marks[1] - marks[0] : 1
  return <>
    {marks.map(t => <g key={t}><line x1={LEFT} x2={right} y1={s.y(t)} y2={s.y(t)} className={zero && t === 0 ? 'axis' : 'grid'} /><text x={LEFT - 8} y={s.y(t) + 4} textAnchor="end">{tick ? tick(t, step) : format(t)}</text></g>)}
    {!daily(at[a]) && at.slice(a + 1, b + 1).map((_, i) => newDay(at, a + 1 + i) && <line key={i} x1={x(a + 1 + i)} x2={x(a + 1 + i)} y1={8} y2={bottom} className="ref" />)}
    {spaced(labels(at, a, b), x).map(t => <text key={t.value} x={x(t.value)} y={height - 5} textAnchor="middle">{t.label}</text>)}
    {spot?.axis && opening >= a && <text x={x(opening) + 4} y={bottom - 6} className="mark">Start of day</text>}
    {spot?.axis && own && <RightAxis s={own} right={right} height={height} format={(v, step) => num(v, step < 1 ? 1 : 0)} />}
    {spot && <path d={path(spot.values, a, b, x, (own ?? s).y)} fill="none" stroke="var(--neutral)" strokeWidth={1.6} strokeDasharray="4 3" strokeLinejoin="round" />}
    {[...lines].sort((p, q) => +!!p.strong - +!!q.strong).map(l => <path key={l.name} d={path(l.values, a, b, x, s.y)} fill="none" stroke={l.color} strokeWidth={l.strong ? 3.2 : 2} strokeDasharray={l.dash} strokeLinejoin="round" strokeLinecap="round" />)}
  </>
})

/** Lines over time with their values written above, so nothing covers the chart. The share price has its own unmarked scale unless `shared`. */
export function TimeChart({ label, at, span: [a, b], hover: pointer, lines, spot, format, tick, height = 250, zero, waiting, empty }: ChartProps) {
  const [ref, width] = useWidth(), hover = useHover(pointer), onHover = pointer.set
  const bottom = height - FOOT, right = width - (spot?.axis ? AXIS : RIGHT), i = hover != null && hover >= a && hover <= b ? hover : null, now = i ?? b
  const x = (n: number) => LEFT + ((n - a) / Math.max(b - a, 1)) * (right - LEFT)
  const values = useMemo(() => lines.flatMap(l => known(l.values, a, b)), [lines, a, b]), prices = useMemo(() => (spot ? known(spot.values, a, b) : []), [spot, a, b])
  const s = useMemo(() => (values.length ? scale(spot?.shared ? [...values, ...prices] : values, 8, bottom, zero) : null), [values, prices, spot?.shared, bottom, zero])
  const own = useMemo(() => (prices.length && !spot?.shared ? scale(prices, 8, bottom) : null), [prices, spot?.shared, bottom])
  const find = (e: PointerEvent<SVGSVGElement>) => onHover(Math.min(b, Math.max(a, Math.round(a + ((e.clientX - e.currentTarget.getBoundingClientRect().left - LEFT) / (right - LEFT)) * (b - a)))))
  const move = (e: KeyboardEvent) => {
    const by = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
    if (by) { e.preventDefault(); onHover(Math.min(b, Math.max(a, now + by))) }
  }
  const price = spot?.values[now], was = spot?.before[now]
  return <div className="time-chart">
    <ul className="legend read"><li className="mut">{at.length ? moment(at[now]) : ''}</li>
      {lines.map(l => <li key={l.name}>{l.dash ? <i className="dash" style={{ color: l.color }} /> : <i style={{ background: l.color }} />}{l.name} <b>{l.values[now] == null ? DASH : format(l.values[now]!)}</b>{l.note?.(now)}</li>)}
      {spot && <li><i className="dash" />{spot.name} <b>{num(price)}</b>{price != null && was ? <span className={price >= was ? 'up' : 'dn'}>{signedPct(price / was - 1, 2)}</span> : null}</li>}</ul>
    <div className="chart" ref={ref} style={{ minHeight: height }}>
      {width > 0 && s && !waiting ? <svg width={width} height={height} role="img" aria-label={`${label}. Use the left and right arrow keys to read values.`} tabIndex={0} onKeyDown={move} onPointerMove={find} onPointerDown={find} onPointerLeave={() => onHover(null)} onBlur={() => onHover(null)}>
        <Still at={at} a={a} b={b} width={width} height={height} lines={lines} spot={spot} s={s} own={own} format={format} tick={tick} zero={zero} />
        {i != null && <><line x1={x(i)} x2={x(i)} y1={8} y2={bottom} className="cross" />
          {spot && price != null && <circle cx={x(i)} cy={(own ?? s).y(price)} r={4} fill="var(--neutral)" className="dot" />}
          {lines.map(l => l.values[i] != null && <circle key={l.name} cx={x(i)} cy={s.y(l.values[i]!)} r={4.5} fill={l.color} className="dot" />)}</>}
      </svg> : <p className="empty">{waiting ? 'Loading from Kite…' : empty ?? 'There are no figures for this period.'}</p>}
    </div>
  </div>
}

export interface TimeBar { name: string; color: string; values: Points; fills?: ({ color: string; striped?: boolean } | null)[]; note?: (i: number) => ReactNode }
/** Bars for each day with lines over them. `line` has its own marked scale on the right; the share price is marked there only when nothing else is. */
export function TimeBars({ label, at, span: [a, b], hover: pointer, bars, line, spot, format, tick, height = 380, empty }: Omit<ChartProps, 'lines' | 'zero' | 'waiting'> & { bars: TimeBar[]; line?: TimeLine & { format: (v: number) => string } }) {
  const [ref, width] = useWidth(), hover = useHover(pointer), id = useId()
  const bottom = height - FOOT, right = width - AXIS, i = hover != null && hover >= a && hover <= b ? hover : null, now = i ?? b
  const band = (right - LEFT) / (b - a + 1), x = (n: number) => LEFT + band * (n - a + 0.5), wide = Math.min(26, Math.max(0.8, (band * 0.78 - (bars.length - 1)) / bars.length))
  const values = bars.flatMap(s => known(s.values, a, b)), prices = spot ? known(spot.values, a, b) : [], over = line ? known(line.values, a, b) : []
  const s = values.length ? onAxis(values, bottom) : null, own = prices.length ? scale(prices, 8, bottom) : null, beside = over.length ? onAxis(over, bottom) : null
  const marks = s ? ticks(s.lo, s.hi, Math.max(3, height / 60)) : [], step = marks.length > 1 ? marks[1] - marks[0] : 1
  const find = (e: PointerEvent<SVGSVGElement>) => pointer.set(Math.min(b, Math.max(a, a + Math.floor((e.clientX - e.currentTarget.getBoundingClientRect().left - LEFT) / band))))
  const move = (e: KeyboardEvent) => {
    const by = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
    if (by) { e.preventDefault(); pointer.set(Math.min(b, Math.max(a, now + by))) }
  }
  const patterns = [...new Set(bars.flatMap(s => s.fills?.flatMap(f => (f?.striped ? [f.color] : [])) ?? []))], price = spot?.values[now], was = spot?.before[now]
  return <div className="time-chart">
    <ul className="legend read"><li className="mut">{at.length ? moment(at[now]) : ''}</li>
      {bars.map(l => { const f = l.fills?.[now]; return <li key={l.name}><i className="box" style={{ background: f ? (f.striped ? stripes(f.color) : f.color) : l.fills ? 'var(--neutral)' : l.color }} />{l.name} <b>{l.values[now] == null ? DASH : format(l.values[now]!)}</b>{l.note?.(now)}</li> })}
      {line && <li><i style={{ background: line.color }} />{line.name} <b>{line.values[now] == null ? DASH : line.format(line.values[now]!)}</b></li>}
      {spot && <li><i className="dash" />{spot.name} <b>{num(price)}</b>{price != null && was ? <span className={price >= was ? 'up' : 'dn'}>{signedPct(price / was - 1, 2)}</span> : null}</li>}</ul>
    <div className="chart" ref={ref} style={{ minHeight: height }}>
      {width > 0 && s ? <svg width={width} height={height} role="img" aria-label={`${label}. Use the left and right arrow keys to read values.`} tabIndex={0} onKeyDown={move} onPointerMove={find} onPointerDown={find} onPointerLeave={() => pointer.set(null)} onBlur={() => pointer.set(null)}>
        <defs>{patterns.map((c, n) => <Stripes key={c} id={`${id}-${n}`} color={c} />)}</defs>
        {i != null && <rect x={LEFT + band * (i - a)} y={8} width={band} height={bottom - 8} rx={Math.min(6, band / 4)} className="band" />}
        {marks.map(t => <g key={t}><line x1={LEFT} x2={right} y1={s.y(t)} y2={s.y(t)} className={t === 0 ? 'axis' : 'grid'} /><text x={LEFT - 8} y={s.y(t) + 4} textAnchor="end">{tick ? tick(t, step) : format(t)}</text></g>)}
        {spaced(labels(at, a, b), x).map(t => <text key={t.value} x={x(t.value)} y={height - 5} textAnchor="middle">{t.label}</text>)}
        {bars.map((l, j) => <g key={l.name} fill={l.color}>{Array.from({ length: b - a + 1 }, (_, n) => {
          const v = l.values[a + n], f = l.fills?.[a + n]
          if (!v) return null
          return <rect key={n} x={x(a + n) - (bars.length * wide + bars.length - 1) / 2 + j * (wide + 1)} width={wide} y={Math.min(s.y(v), s.y(0))} height={Math.max(1, Math.abs(s.y(v) - s.y(0)))} rx={Math.min(3, wide / 4)}
            fill={f ? (f.striped && wide >= 3 ? `url(#${id}-${patterns.indexOf(f.color)})` : f.color) : l.fills ? 'var(--neutral)' : undefined} />
        })}</g>)}
        {line && beside && <><RightAxis s={beside} right={right} height={height} format={line.format} />{[['var(--card)', 5], [line.color, 2.2]].map(([c, w]) => <path key={c} d={path(line.values, a, b, x, beside.y)} fill="none" stroke={c as string} strokeWidth={w} strokeLinejoin="round" strokeLinecap="round" />)}</>}
        {spot && own && <>{!line && <RightAxis s={own} right={right} height={height} format={(v, by) => num(v, by < 1 ? 1 : 0)} />}
          {[['var(--card)', 4.5], ['var(--text)', 1.8]].map(([c, w]) => <path key={c} d={path(spot.values, a, b, x, own.y)} fill="none" stroke={c as string} strokeWidth={w} strokeDasharray={c === 'var(--text)' ? '5 3' : undefined} strokeLinejoin="round" />)}</>}
        {i != null && <>{line?.values[i] != null && beside && <circle cx={x(i)} cy={beside.y(line.values[i]!)} r={4.5} fill={line.color} className="dot" />}{price != null && own && <circle cx={x(i)} cy={own.y(price)} r={4} fill="var(--text)" className="dot" />}</>}
      </svg> : <p className="empty">{empty ?? 'There are no figures for this period.'}</p>}
    </div>
  </div>
}

/** The whole period as a small price line, with a window that can be dragged or resized. */
function Overview({ at, spot, span, onSpan }: { at: string[]; spot: Points; span: [number, number]; onSpan: (s: Span) => void }) {
  const [ref, width] = useWidth()
  const hold = useRef<{ part: 'from' | 'to' | 'all'; x: number; span: [number, number] } | null>(null)
  const n = at.length, [a, b] = span, H = 40, x = (i: number) => (i / Math.max(n - 1, 1)) * width
  const line = useMemo(() => { const v = known(spot, 0, n - 1); if (!v.length || !width) return ''; const s = scale(v, 3, H - 3); return path(spot, 0, n - 1, i => (i / Math.max(n - 1, 1)) * width, s.y) }, [spot, n, width])
  const put = (from: number, to: number) => onSpan({ size: to - from + 1, end: to >= n - 1 ? null : to })
  const drag = (e: PointerEvent) => {
    const h = hold.current
    if (!h) return
    const by = Math.round(((e.clientX - h.x) / width) * (n - 1)), [from, to] = h.span
    if (h.part === 'from') put(Math.max(0, Math.min(from + by, to - FEWEST + 1)), to)
    else if (h.part === 'to') put(from, Math.min(n - 1, Math.max(to + by, from + FEWEST - 1)))
    else { const by2 = Math.max(-from, Math.min(by, n - 1 - to)); put(from + by2, to + by2) }
  }
  const grab = (part: 'from' | 'to' | 'all') => (e: PointerEvent<HTMLElement>) => { e.stopPropagation(); e.currentTarget.setPointerCapture(e.pointerId); hold.current = { part, x: e.clientX, span } }
  const keys = (part: 'from' | 'to') => (e: KeyboardEvent) => {
    const by = ({ ArrowLeft: -1, ArrowRight: 1, PageUp: 20, PageDown: -20 } as Record<string, number>)[e.key]
    if (!by) return
    e.preventDefault()
    if (part === 'from') put(Math.max(0, Math.min(a + by, b - FEWEST + 1)), b); else put(a, Math.min(n - 1, Math.max(b + by, a + FEWEST - 1)))
  }
  const handle = (part: 'from' | 'to', i: number) => <span className="handle" role="slider" tabIndex={0} aria-label={part === 'from' ? 'Start of the period in view' : 'End of the period in view'} aria-valuemin={0} aria-valuemax={n - 1} aria-valuenow={i} aria-valuetext={moment(at[i])}
    style={{ left: x(i) }} onPointerDown={grab(part)} onPointerMove={drag} onPointerUp={() => { hold.current = null }} onKeyDown={keys(part)} />
  return <div className="overview" ref={ref}>
    <svg width={width} height={H} aria-hidden onPointerDown={e => { const mid = Math.round(((e.clientX - e.currentTarget.getBoundingClientRect().left) / width) * (n - 1)), size = b - a + 1, from = Math.max(0, Math.min(mid - (size >> 1), n - size)); put(from, from + size - 1) }}><path d={line} fill="none" stroke="var(--soft)" strokeWidth={1.2} /></svg>
    {width > 0 && n > 0 && <><span className="pane" style={{ left: x(a), width: Math.max(x(b) - x(a), 2) }} onPointerDown={grab('all')} onPointerMove={drag} onPointerUp={() => { hold.current = null }} />{handle('from', a)}{handle('to', b)}</>}
  </div>
}

export function TimeNav({ every, onEvery, within, d, span, onSpan, years, onYears, children }: {
  every: Every; onEvery: (e: Every) => void; within: boolean; d: TimeCharts | null; span: Span; onSpan: (s: Span) => void; years: string; onYears: (y: string) => void; children: ReactNode
}) {
  const at = d?.at ?? [], n = at.length, shown = ends(span, n)
  const today = useMemo(() => (n ? at.filter(t => t.slice(0, 10) === at[n - 1].slice(0, 10)).length : 0), [at, n])
  return <div className="time-nav">
    <div className="seg" role="group" aria-label="One point every">{(Object.keys(EVERY) as Every[]).map(e => <button key={e} aria-pressed={e === every} disabled={e !== '1d' && !within} title={e !== '1d' && !within ? 'Within the day, prices come from Kite’s market-data plan, or for NIFTY and BANKNIFTY from saved minutes' : undefined} onClick={() => onEvery(e)}>{EVERY[e]}</button>)}</div>
    {every === '1d' ? <Seg label="How far back" value={years} onChange={onYears} options={[{ id: '1', label: '1Y' }, { id: '3', label: '3Y' }, { id: '5', label: '5Y' }]} />
      : <button className="btn" aria-pressed={!!n && span.end == null && span.size === today} title="Only the latest session" onClick={() => onSpan({ size: today, end: null })}>Intraday</button>}
    <button className="btn" title="Show the whole period" disabled={!n} onClick={() => onSpan({ size: n, end: null })}>All</button>
    {n > 0 && <Overview at={at} spot={d!.spot} span={shown} onSpan={onSpan} />}
    {children}
  </div>
}

/** Stays at the bottom of the page: steps back and forth, and names the time pointed at. */
export function TimeStrip({ d, span, onSpan, hover }: { d: TimeCharts; span: Span; onSpan: (s: Span) => void; hover: Hover }) {
  const pointed = useHover(hover), n = d.at.length, [a, b] = ends(span, n), by = Math.max(1, Math.round((b - a + 1) / 2))
  const go = (to: number) => onSpan({ ...span, size: b - a + 1, end: to >= n - 1 ? null : Math.max(to, b - a) })
  return <div className="time-strip"><button className="x" aria-label="Earlier" disabled={a === 0} onClick={() => go(b - by)}>‹</button>
    <span className="mut from">{moment(d.at[a])}</span><b role="status">{moment(d.at[pointed != null && pointed < n ? pointed : b])}</b><span className="mut to">{moment(d.at[b])}</span>
    <button className="x" aria-label="Later" disabled={b === n - 1} onClick={() => go(b + by)}>›</button>
    <button className="btn" disabled={b === n - 1} onClick={() => onSpan({ ...span, end: null })}>{icons.latest}Latest</button></div>
}

export function Loading({ d, error }: { d: TimeCharts | null; error: string }) {
  if (error) return <div className="notice bad" role="alert"><span>{error}</span></div>
  if (d?.error) return <div className="notice bad" role="alert"><span>{d.error} Trying again.</span></div>
  if (!d?.loading) return null
  const { done, total, seconds } = d.loading
  return <div className="notice" role="status"><span><b>Loading {done} of {total} contracts from Kite</b>, about {seconds > 90 ? `${Math.round(seconds / 60)} minutes` : `${Math.max(seconds, 5)} seconds`} left. Kite gives three a second. Charts appear as soon as theirs are in.</span></div>
}

/** Only as many decimals as the marks need. */
export const plain = (v: number, step: number) => num(v, Math.min(4, Math.max(0, Math.ceil(-Math.log10(step) - 1e-9))) + (step === 2.5 || step === 0.25 ? 1 : 0))
/** Crore and lakh with enough decimals that neighbouring marks differ. */
export const big = (v: number, step?: number) => {
  const size = Math.abs(v), [unit, name] = size >= 1e7 ? [1e7, 'Cr'] : size >= 1e5 ? [1e5, 'L'] : [1, '']
  if (unit === 1) return num(v, 0)
  const d = step ? Math.min(4, Math.max(0, Math.ceil(-Math.log10(step / unit) - 1e-9))) : 2
  return num(v / unit, d) + name
}
