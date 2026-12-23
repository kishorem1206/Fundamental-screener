import type { Candle, IvDay } from './api'
import { day as dayLong, month as monthOf, named, num, pct, shortDay, signedPct } from './format'
import { useId, useLayoutEffect, useRef, useState, type CSSProperties, type KeyboardEvent, type PointerEvent, type ReactNode } from 'react'

type Values = (number | null)[]
export interface Ref { value: number; label: string }
export interface Series {
  name: string; color: string; values: Values
  area?: boolean // soft fill under the line
  split?: boolean // green above zero, red below, instead of `color`
}
export interface Band { name: string; color: string; lo: Values; hi: Values }

export function ticks(lo: number, hi: number, count: number): number[] {
  if (!(hi > lo)) return [lo]
  const raw = (hi - lo) / Math.max(count, 1)
  const mag = 10 ** Math.floor(Math.log10(raw))
  const step = [1, 2, 2.5, 5, 10].find(m => m * mag >= raw)! * mag
  const out = []
  for (let v = Math.ceil(lo / step) * step; v <= hi + step * 1e-6; v += step) out.push(Math.abs(v) < step * 1e-6 ? 0 : v)
  return out
}

export function useWidth() {
  const ref = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(0)
  useLayoutEffect(() => {
    const el = ref.current!
    setWidth(el.clientWidth)
    const seen = new ResizeObserver(() => setWidth(el.clientWidth))
    seen.observe(el)
    return () => seen.disconnect()
  }, [])
  return [ref, width] as const
}

export interface Key { name: string; color: string; box?: boolean; round?: boolean; striped?: boolean; outline?: boolean }
export const stripes = (color: string) => `repeating-linear-gradient(135deg, ${color} 0 2.5px, color-mix(in srgb, ${color} 32%, transparent) 2.5px 5px)`
export function Legend({ items }: { items: Key[] }) {
  return <ul className="legend">{items.map(s => <li key={s.name}><i className={s.box || s.striped || s.outline ? 'box' : s.round ? 'round' : undefined}
    style={s.outline ? { background: 'none', boxShadow: `inset 0 0 0 1.5px ${s.color}` } : { background: s.striped ? stripes(s.color) : s.color }} />{s.name}</li>)}</ul>
}
export const PROFIT_LOSS = 'linear-gradient(90deg, var(--up) 50%, var(--dn) 50%)'

function Tip({ x, width, children }: { x: number; width: number; children: ReactNode }) {
  const side = x > width / 2 ? { right: width - x + 12 } : { left: x + 12 }
  return <div className="tip" style={side} role="status">{children}</div>
}

/** Vertical reference lines whose labels are stacked so close neighbours never overlap. */
function RefLines({ refs, x, bottom, right }: { refs: Ref[]; x: (v: number) => number; bottom: number; right: number }) {
  const ends: number[] = []
  const placed = [...refs].sort((a, b) => a.value - b.value).map(r => {
    const px = x(r.value)
    const w = r.label.length * 6.6 + 8
    const flip = px + w > right
    const start = flip ? px - w : px
    let row = ends.findIndex(e => e <= start)
    if (row < 0) row = ends.length
    ends[row] = start + w
    return { label: r.label, px, y: 11 + row * 15, flip }
  })
  // Lines first, so no line is ever drawn across a neighbour's label.
  return <>
    {placed.map(r => <line key={r.label} x1={r.px} x2={r.px} y1={r.y - 8} y2={bottom} className="ref" />)}
    {placed.map(r => <text key={r.label} x={r.flip ? r.px - 4 : r.px + 4} y={r.y} textAnchor={r.flip ? 'end' : 'start'} className="ref-label">{r.label}</text>)}
  </>
}

/** Horizontal levels, labelled in the right-hand gutter and pushed apart when close together. */
function Levels({ levels, y, right, top }: { levels: Ref[]; y: (v: number) => number; right: number; top: number }) {
  let last = top - 14
  return <>{[...levels].sort((a, b) => b.value - a.value).map(l => {
    const py = y(l.value)
    last = Math.max(py + 4, last + 14)
    return <g key={l.label}><line x1={LEFT} x2={right} y1={py} y2={py} className="ref" /><text x={right + 8} y={last} className="ref-label">{l.label}</text></g>
  })}</>
}

/** Every label, or every second, third... so that none touch. The last one always stays. */
export function spaced(labels: Ref[], x: (v: number) => number): Ref[] {
  const every = (n: number) => labels.filter((_, i) => (labels.length - 1 - i) % n === 0)
  const clash = (some: Ref[]) => some.some((t, i) => i > 0 && x(t.value) - x(some[i - 1].value) < (t.label.length + some[i - 1].label.length) * 3.1 + 8)
  let n = 1
  while (n < labels.length && clash(every(n))) n++
  return every(n)
}

interface Common {
  xs: number[]; series: Series[]; refs?: Ref[]; height?: number; label: string
  xFormat: (v: number) => string; yFormat: (v: number) => string; tipFormat?: (v: number) => string; tipTitle?: (x: number) => string
}

const LEFT = 52, BOTTOM = 26

function useFrame({ xs, extent, height = 280, zero, head }: { xs: number[]; extent: Values; height?: number; zero?: boolean; head: number }) {
  const [ref, width] = useWidth()
  const [hover, setHover] = useState<number | null>(null)
  const all = extent.filter((v): v is number => v != null)
  let lo = Math.min(...all), hi = Math.max(...all)
  if (zero) { lo = Math.min(lo, 0); hi = Math.max(hi, 0) }
  if (!all.length) { lo = 0; hi = 1 }
  const pad = (hi - lo) * 0.06 || 1
  if (!(zero && lo === 0)) lo -= pad
  if (!(zero && hi === 0)) hi += pad
  const bottom = height - BOTTOM
  const y = (v: number) => bottom - ((v - lo) / (hi - lo)) * (bottom - head)
  const move = (e: KeyboardEvent) => {
    const step = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
    if (!step) return
    e.preventDefault()
    setHover(h => Math.min(Math.max((h ?? Math.floor(xs.length / 2)) + step, 0), xs.length - 1))
  }
  return { ref, width, hover: hover != null && hover < xs.length ? hover : null, setHover, lo, hi, y, bottom, height, head, move }
}

const Values = ({ series, i, format }: { series: Series[]; i: number; format: (v: number) => string }) => <>{series.map(s => s.values[i] != null &&
  <span key={s.name}><i style={{ background: s.split ? (s.values[i]! >= 0 ? 'var(--up)' : 'var(--dn)') : s.color }} /><strong>{format(s.values[i]!)}</strong> {s.name}</span>)}</>

/** Pale bars standing on the floor of a line chart, on a scale of their own. */
export interface Columns { gap: number; colors: string[]; at: { x: number; values: number[] }[] }
export function LineChart(p: Common & { zero?: boolean; marks?: Ref[]; shade?: [number, number]; band?: Band; levels?: Ref[]; gutter?: number; xTicks?: Ref[]; tipExtra?: (i: number) => ReactNode; columns?: Columns }) {
  const { xs, series, band, gutter = 22 } = p
  const f = useFrame({ ...p, head: p.refs?.length ? 42 : 12, extent: [...series.flatMap(s => s.values), ...(band ? [...band.lo, ...band.hi] : [])] })
  const id = useId()
  const x0 = xs[0], x1 = xs[xs.length - 1], right = f.width - gutter
  const x = (v: number) => LEFT + ((v - x0) / (x1 - x0 || 1)) * (right - LEFT)
  const find = (e: PointerEvent<SVGSVGElement>) => {
    const px = e.clientX - e.currentTarget.getBoundingClientRect().left
    let best = 0
    xs.forEach((v, i) => { if (Math.abs(x(v) - px) < Math.abs(x(xs[best]) - px)) best = i })
    f.setHover(best)
  }
  const columns = (p.columns?.at ?? []).filter(c => c.x >= x0 && c.x <= x1), tallest = Math.max(1, ...columns.flatMap(c => c.values)), each = Math.min(12, Math.max(1, (((right - LEFT) / (x1 - x0 || 1)) * (p.columns?.gap ?? 0) * 0.7) / (p.columns?.colors.length ?? 1)))
  const points = (values: Values) => values.flatMap((v, i) => v == null ? [] : [[x(xs[i]), f.y(v)] as const])
  const path = (values: Values) => {
    let pen = false
    return values.map((v, i) => {
      if (v == null) { pen = false; return '' }
      const c = `${pen ? 'L' : 'M'}${x(xs[i]).toFixed(1)} ${f.y(v).toFixed(1)}`
      pen = true
      return c
    }).join('')
  }
  const closed = (values: Values, base: number) => {
    const pts = points(values)
    return pts.length ? `M${pts[0][0]} ${base}L${pts.map(q => q.join(' ')).join('L')}L${pts[pts.length - 1][0]} ${base}Z` : ''
  }
  const zeroY = Math.min(Math.max(f.y(0), f.head), f.bottom)
  const halves = [['up', 0, zeroY], ['dn', zeroY, f.height - zeroY]] as const
  return <div className="chart" ref={f.ref}>
    {f.width > 0 && <svg width={f.width} height={f.height} role="img" aria-label={p.label} tabIndex={0} onKeyDown={f.move}
      onPointerMove={find} onPointerLeave={() => f.setHover(null)} onBlur={() => f.setHover(null)}>
      {ticks(f.lo, f.hi, 5).map(t => <g key={t}>
        <line x1={LEFT} x2={right} y1={f.y(t)} y2={f.y(t)} className={p.zero && t === 0 ? 'axis' : 'grid'} />
        <text x={LEFT - 8} y={f.y(t) + 4} textAnchor="end">{p.yFormat(t)}</text>
      </g>)}
      {spaced(p.xTicks ?? ticks(x0, x1, Math.max(3, f.width / 95)).map(t => ({ value: t, label: p.xFormat(t) })), x).map(t =>
        <text key={t.value} x={x(t.value)} y={f.height - 8} textAnchor="middle">{t.label}</text>)}
      {p.shade && <rect x={x(Math.max(p.shade[0], x0))} width={Math.max(0, x(Math.min(p.shade[1], x1)) - x(Math.max(p.shade[0], x0)))} y={f.head} height={f.bottom - f.head} className="shade" />}
      {columns.map(c => <g key={c.x} opacity={0.38}>{c.values.map((v, j) => v > 0 && <rect key={j} x={x(c.x) + (j - c.values.length / 2) * each} width={Math.max(each - 1, 1)} y={f.bottom - (v / tallest) * (f.bottom - f.head) * 0.6} height={(v / tallest) * (f.bottom - f.head) * 0.6} fill={p.columns!.colors[j]} />)}</g>)}
      {p.marks?.filter(m => m.value >= x0 && m.value <= x1).map(m => <line key={m.label} x1={x(m.value)} x2={x(m.value)} y1={f.head} y2={f.bottom} className="grid" />)}
      <RefLines refs={(p.refs ?? []).filter(r => r.value >= x0 && r.value <= x1)} x={x} bottom={f.bottom} right={right} />
      <Levels levels={(p.levels ?? []).filter(l => l.value >= f.lo && l.value <= f.hi)} y={f.y} right={right} top={f.head} />
      {band && <path d={`M${[...points(band.hi), ...points(band.lo).reverse()].map(q => q.join(' ')).join('L')}Z`} fill={band.color} opacity={0.16} />}
      {series.map(s => s.split ? halves.map(([tone, top, h]) => <g key={s.name + tone} clipPath={`url(#${id}${tone})`}>
        <clipPath id={id + tone}><rect x={0} y={top} width={f.width} height={Math.max(h, 0)} /></clipPath>
        <path d={closed(s.values, zeroY)} fill={`var(--${tone})`} opacity={0.14} />
        <path d={path(s.values)} fill="none" stroke={`var(--${tone})`} strokeWidth={2.5} strokeLinejoin="round" />
      </g>) : <g key={s.name}>
        {s.area && <><defs><linearGradient id={id + 'fade'} x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor={s.color} stopOpacity={0.22} /><stop offset="1" stopColor={s.color} stopOpacity={0} /></linearGradient></defs>
          <path d={closed(s.values, f.bottom)} fill={`url(#${id}fade)`} /></>}
        <path d={path(s.values)} fill="none" stroke={s.color} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" /></g>)}
      {p.marks?.filter(m => m.value >= x0 && m.value <= x1).map(m => <text key={m.label} x={x(m.value)} y={f.bottom - 6} textAnchor="middle" className="mark">{m.label}</text>)}
      {f.hover != null && <>
        <line x1={x(xs[f.hover])} x2={x(xs[f.hover])} y1={f.head} y2={f.bottom} className="cross" />
        {series.map(s => s.values[f.hover!] != null &&
          <circle key={s.name} cx={x(xs[f.hover!])} cy={f.y(s.values[f.hover!]!)} r={4.5} className="dot"
            fill={s.split ? (s.values[f.hover!]! >= 0 ? 'var(--up)' : 'var(--dn)') : s.color} />)}
      </>}
    </svg>}
    {f.hover != null && <Tip x={x(xs[f.hover])} width={f.width}>
      <b>{(p.tipTitle ?? p.xFormat)(xs[f.hover])}</b>
      <Values series={series} i={f.hover} format={p.tipFormat ?? p.yFormat} />
      {band?.lo[f.hover] != null && <span><i style={{ background: band.color, opacity: .4 }} /><strong>{p.yFormat(band.lo[f.hover]!)} to {p.yFormat(band.hi[f.hover]!)}</strong> {band.name}</span>}
      {p.tipExtra?.(f.hover)}
    </Tip>}
  </div>
}

/** Candles with Bollinger Bands. Marks point the way a signal went, at the candle it closed on. */
export function CandleChart({ candles, marks, label }: { candles: Candle[]; marks: { at: string; side: number; text: string }[]; label: string }) {
  const xs = candles.map((_, i) => i)
  const f = useFrame({ xs, height: 380, head: 14, extent: candles.flatMap(c => [c.high, c.low, c.upper, c.lower]) })
  const right = f.width - 12, step = (right - LEFT) / candles.length, body = Math.max(1, Math.min(9, step * 0.64))
  const x = (i: number) => LEFT + step * (i + 0.5)
  const line = (k: 'mid' | 'upper' | 'lower') => candles.flatMap((c, i) => c[k] == null ? [] : [`${x(i).toFixed(1)} ${f.y(c[k]).toFixed(1)}`])
  const when = (i: number) => candles[i].t.slice(11, 16)
  const newDay = (i: number) => i === 0 || candles[i].t.slice(0, 10) !== candles[i - 1].t.slice(0, 10)
  const hours = candles.flatMap((c, i) => newDay(i) ? [{ value: i, label: dayName(c.t) }] : c.t.slice(14, 16) === '00' ? [{ value: i, label: when(i) }] : [])
  const byEnd = new Map(marks.map(m => [m.at, m]))
  const find = (e: PointerEvent<SVGSVGElement>) => {
    const i = Math.floor((e.clientX - e.currentTarget.getBoundingClientRect().left - LEFT) / step)
    f.setHover(i >= 0 && i < candles.length ? i : null)
  }
  const h = f.hover == null ? null : candles[f.hover]
  return <><Legend items={[{ name: 'Up candle', color: 'var(--up)', box: true }, { name: 'Down candle', color: 'var(--dn)', box: true }, { name: 'Bollinger Bands (20, 2)', color: 'var(--neutral)' }, { name: 'Signal, pointing its way', color: 'var(--blue)', box: true }]} />
    <div className="chart" ref={f.ref}>
      {f.width > 0 && <svg width={f.width} height={f.height} role="img" aria-label={label} tabIndex={0} onKeyDown={f.move} onPointerMove={find} onPointerLeave={() => f.setHover(null)} onBlur={() => f.setHover(null)}>
        {ticks(f.lo, f.hi, 6).map(t => <g key={t}><line x1={LEFT} x2={right} y1={f.y(t)} y2={f.y(t)} className="grid" /><text x={LEFT - 8} y={f.y(t) + 4} textAnchor="end">{num(t, f.hi - f.lo < 10 ? 1 : 0)}</text></g>)}
        {spaced(hours, x).map(t => <text key={t.value} x={x(t.value)} y={f.height - 8} textAnchor="middle">{t.label}</text>)}
        {candles.map((c, i) => i > 0 && newDay(i) && <line key={c.t} x1={x(i) - step / 2} x2={x(i) - step / 2} y1={f.head} y2={f.bottom} className="ref" />)}
        <path d={`M${[...line('upper'), ...line('lower').reverse()].join('L')}Z`} fill="var(--neutral)" opacity={0.1} />
        {(['upper', 'mid', 'lower'] as const).map(k => <path key={k} d={`M${line(k).join('L')}`} fill="none" stroke="var(--neutral)" strokeWidth={k === 'mid' ? 1 : 1.5} strokeDasharray={k === 'mid' ? '3 3' : undefined} />)}
        {candles.map((c, i) => {
          const top = f.y(Math.max(c.open, c.close)), low = f.y(Math.min(c.open, c.close))
          return <g key={c.t} fill={c.close >= c.open ? 'var(--up)' : 'var(--dn)'}><rect x={x(i) - 0.5} width={1} y={f.y(c.high)} height={Math.max(f.y(c.low) - f.y(c.high), 1)} /><rect x={x(i) - body / 2} width={body} y={top} height={Math.max(low - top, 1)} rx={Math.min(1, body / 4)} /></g>
        })}
        {candles.map((c, i) => {
          const m = byEnd.get(c.end)
          if (!m) return null
          const y = m.side > 0 ? Math.min(f.y(c.low) + 8, f.bottom - 12) : Math.max(f.y(c.high) - 8, 12), d = m.side * 11
          return <path key={c.t} d={`M${x(i)} ${y}l7 ${d}h-14Z`} fill="var(--blue)" className="dot" strokeLinejoin="round" />
        })}
        {f.hover != null && <line x1={x(f.hover)} x2={x(f.hover)} y1={f.head} y2={f.bottom} className="cross" opacity={0.5} />}
      </svg>}
      {h && f.hover != null && <Tip x={x(f.hover)} width={f.width}><b>{dayName(h.t)}, {when(f.hover)} to {h.end.slice(11, 16)}</b>
        <span><strong>{num(h.close)}</strong> close, {num(h.open)} open</span><span><strong>{num(h.low)} to {num(h.high)}</strong> range</span>
        {h.upper != null && <span><strong>{num(h.lower)} to {num(h.upper)}</strong> bands</span>}
        {byEnd.has(h.end) && <span><i style={{ background: 'var(--blue)' }} />{byEnd.get(h.end)!.text}</span>}</Tip>}
    </div></>
}
const dayName = (iso: string) => shortDay(iso.slice(0, 10))

/** Daily, weekly or monthly candles. `profile` draws open interest from the right edge, each strike at its own price. */
export function DayCandles({ candles, label, height = 460, profile }: { candles: [day: string, open: number, high: number, low: number, close: number][]; label: string; height?: number; profile?: { strike: number; ce: number; pe: number }[] }) {
  const f = useFrame({ xs: candles.map((_, i) => i), height, head: 14, extent: candles.flatMap(c => [c[2], c[3]]) }), scale = 62
  const right = f.width - scale, step = (right - LEFT_EDGE) / candles.length, body = Math.max(1, Math.min(11, step * 0.66)), x = (i: number) => LEFT_EDGE + step * (i + 0.5)
  const find = (e: PointerEvent<SVGSVGElement>) => { const i = Math.floor((e.clientX - e.currentTarget.getBoundingClientRect().left - LEFT_EDGE) / step); f.setHover(i >= 0 && i < candles.length ? i : null) }
  const years = candles.length > 1 && +candles[candles.length - 1][0].slice(0, 4) - +candles[0][0].slice(0, 4) >= 2, part = years ? 4 : 7
  const starts = candles.flatMap((c, i) => i > 0 && c[0].slice(0, part) !== candles[i - 1][0].slice(0, part) ? [{ value: i, label: years ? c[0].slice(0, 4) : named(c[0], { month: 'short', ...(c[0].slice(5, 7) === '01' && { year: 'numeric' }) }) }] : [])
  const months = starts.length > 1 ? starts : candles.flatMap((c, i) => i % Math.max(1, Math.ceil(candles.length / 6)) === 0 ? [{ value: i, label: dayName(c[0]) }] : [])
  const bars = (profile ?? []).filter(p => p.strike > f.lo && p.strike < f.hi), top = Math.max(1, ...bars.flatMap(p => [p.ce, p.pe])), reach = (right - LEFT_EDGE) * 0.3
  const gap = bars.length > 1 ? Math.min(...bars.slice(1).map((p, i) => f.y(bars[i].strike) - f.y(p.strike))) : 8, thick = Math.max(1, Math.min(5, gap * 0.4))
  const last = candles[candles.length - 1], h = f.hover == null ? null : candles[f.hover], before = f.hover ? candles[f.hover - 1] : null, d = last[4] < 1000 && f.hi - f.lo < 10 ? 1 : 0
  return <div className="chart" ref={f.ref}>{f.width > 0 && <svg width={f.width} height={f.height} role="img" aria-label={label} tabIndex={0} onKeyDown={f.move} onPointerMove={find} onPointerLeave={() => f.setHover(null)} onBlur={() => f.setHover(null)}>
    {ticks(f.lo, f.hi, 7).map(t => <g key={t}><line x1={LEFT_EDGE} x2={right} y1={f.y(t)} y2={f.y(t)} className="grid" /><text x={right + 8} y={f.y(t) + 4}>{num(t, d)}</text></g>)}
    {spaced(months, x).map(t => <text key={t.value} x={x(t.value)} y={f.height - 8} textAnchor="middle">{t.label}</text>)}
    {bars.map(p => <g key={p.strike} opacity={0.45}><rect x={right - (p.ce / top) * reach} width={(p.ce / top) * reach} y={f.y(p.strike) - thick - 0.5} height={thick} fill="var(--dn)" /><rect x={right - (p.pe / top) * reach} width={(p.pe / top) * reach} y={f.y(p.strike) + 0.5} height={thick} fill="var(--up)" /></g>)}
    {candles.map((c, i) => { const [day, o, hi, lo, cl] = c, y = f.y(Math.max(o, cl)); return <g key={day} fill={cl >= o ? 'var(--up)' : 'var(--dn)'}><rect x={x(i) - 0.5} width={1} y={f.y(hi)} height={Math.max(f.y(lo) - f.y(hi), 1)} /><rect x={x(i) - body / 2} width={body} y={y} height={Math.max(f.y(Math.min(o, cl)) - y, 1)} rx={Math.min(1, body / 4)} /></g> })}
    <line x1={LEFT_EDGE} x2={right} y1={f.y(last[4])} y2={f.y(last[4])} stroke="var(--blue)" strokeDasharray="2 4" /><rect x={right + 2} y={f.y(last[4]) - 10} width={scale - 4} height={20} rx={6} fill="var(--active-bg)" /><text x={right + 7} y={f.y(last[4]) + 4} style={{ fill: 'var(--active-fg)' }}>{num(last[4], d)}</text>
    {f.hover != null && <line x1={x(f.hover)} x2={x(f.hover)} y1={f.head} y2={f.bottom} className="cross" opacity={0.5} />}</svg>}
    {h && f.hover != null && <Tip x={x(f.hover)} width={f.width}><b>{dayLong(h[0])}</b><span><strong>{num(h[4])}</strong> close{before && <>, {signedPct(h[4] / before[4] - 1, 2)}</>}</span><span><strong>{num(h[1])}</strong> open</span><span><strong>{num(h[3])} to {num(h[2])}</strong> range</span></Tip>}</div>
}
const LEFT_EDGE = 4

/** Slanted stripes, for figures that were added. Used as `url(#id)`. */
export const Stripes = ({ id, color }: { id: string; color: string }) =>
  <pattern id={id} width={7} height={7} patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width={7} height={7} fill={color} opacity={0.32} /><rect width={3.5} height={7} fill={color} /></pattern>

/** With `before`, one list per series, the part of a bar that was added is striped and what is gone is outlined. */
export function GroupedBars(p: Common & { behind?: Series[]; before?: Values[]; hold?: Values /* also kept within the scale */; tipExtra?: (i: number) => ReactNode }) {
  const { xs, series } = p
  const f = useFrame({ ...p, zero: true, head: p.refs?.length ? 42 : 12, extent: [...[...series, ...(p.behind ?? [])].flatMap(s => s.values), ...(p.before ?? []).flat(), ...(p.hold ?? [])] })
  const id = useId(), right = f.width - 12
  const band = (right - LEFT) / xs.length
  const bar = Math.min(18, Math.max(1, (band * 0.76 - 2 * (series.length - 1)) / series.length))
  const mid = (i: number) => LEFT + band * (i + 0.5)
  const between = (v: number) => { // place a price between the two strikes around it
    let i = xs.findIndex(k => k >= v)
    if (i < 0) i = xs.length - 1
    return i === 0 ? mid(0) : mid(i - 1) + ((v - xs[i - 1]) / (xs[i] - xs[i - 1])) * band
  }
  const every = Math.max(1, Math.ceil(62 / band))
  const shape = (v: number, left: number) => {
    const zero = f.y(0), end = f.y(v), r = Math.min(4, bar / 2, Math.abs(end - zero)), dir = v >= 0 ? 1 : -1
    return `M${left} ${zero}V${end + dir * r}Q${left} ${end} ${left + r} ${end}H${left + bar - r}Q${left + bar} ${end} ${left + bar} ${end + dir * r}V${zero}Z`
  }
  const find = (e: PointerEvent<SVGSVGElement>) => {
    const i = Math.floor((e.clientX - e.currentTarget.getBoundingClientRect().left - LEFT) / band)
    f.setHover(i >= 0 && i < xs.length ? i : null)
  }
  return <div className="chart" ref={f.ref}>
    {f.width > 0 && <svg width={f.width} height={f.height} role="img" aria-label={p.label} tabIndex={0} onKeyDown={f.move}
      onPointerMove={find} onPointerLeave={() => f.setHover(null)} onBlur={() => f.setHover(null)}>
      {f.hover != null && <rect x={LEFT + band * f.hover} y={f.head} width={band} height={f.bottom - f.head} rx={6} className="band" />}
      {ticks(f.lo, f.hi, 5).map(t => <g key={t}>
        <line x1={LEFT} x2={right} y1={f.y(t)} y2={f.y(t)} className={t === 0 ? 'axis' : 'grid'} />
        <text x={LEFT - 8} y={f.y(t) + 4} textAnchor="end">{p.yFormat(t)}</text>
      </g>)}
      {xs.map((k, i) => i % every === 0 && <text key={k} x={mid(i)} y={f.height - 8} textAnchor="middle">{p.xFormat(k)}</text>)}
      {(p.behind ?? []).map((s, j) => <g key={s.name} fill={s.color} opacity={0.28}>{s.values.map((v, i) => v ? <path key={xs[i]}
        d={shape(v, mid(i) - (series.length * bar + 2 * (series.length - 1)) / 2 + j * (bar + 2))} /> : null)}</g>)}
      {series.map((s, j) => <g key={s.name} fill={s.color}>{p.before && <Stripes id={`${id}-${j}`} color={s.color} />}{s.values.map((v, i) => {
        const left = mid(i) - (series.length * bar + 2 * (series.length - 1)) / 2 + j * (bar + 2), was = p.before?.[j][i]
        if (was == null || v == null || was === v) return v ? <path key={xs[i]} d={shape(v, left)} /> : null
        const kept = Math.min(v, was), top = f.y(Math.max(v, was)), height = f.y(kept) - top
        return <g key={xs[i]}>{kept > 0 && <rect x={left} width={bar} y={f.y(kept)} height={f.y(0) - f.y(kept)} />}
          {v > was ? <rect x={left} width={bar} y={top} height={height} fill={`url(#${id}-${j})`} /> : height > 1.5 && <rect x={left + 0.5} width={Math.max(bar - 1, 1)} y={top + 0.5} height={height - 0.5} fill="none" stroke={s.color} />}</g>
      })}</g>)}
      <RefLines refs={(p.refs ?? []).filter(r => r.value >= xs[0] && r.value <= xs[xs.length - 1])} x={between} bottom={f.bottom} right={right} />
    </svg>}
    {f.hover != null && <Tip x={mid(f.hover)} width={f.width}>
      <b>{(p.tipTitle ?? p.xFormat)(xs[f.hover])}</b>
      <Values series={series} i={f.hover} format={p.tipFormat ?? p.yFormat} />
      {p.tipExtra?.(f.hover)}
    </Tip>}
  </div>
}

export function Spark({ values, width = 84, height = 26 }: { values: number[]; width?: number; height?: number }) {
  const lo = Math.min(...values), hi = Math.max(...values)
  const d = values.map((v, i) => `${i ? 'L' : 'M'}${((i / (values.length - 1)) * (width - 2) + 1).toFixed(1)} ${(height - 2 - ((v - lo) / (hi - lo || 1)) * (height - 4)).toFixed(1)}`).join('')
  return <svg className="spark" width={width} height={height} aria-hidden><path d={d} fill="none" strokeWidth={1.6} strokeLinejoin="round"
    stroke={values[values.length - 1] >= values[0] ? 'var(--up)' : 'var(--dn)'} /></svg>
}

export interface RangeRow { id: string; name: ReactNode; sub: string; title: string; points: { color: string; at: number; lo: number; hi: number }[] }
/** One row per group: a dot for the average and a line for its likely range, on a shared scale. */
export function Ranges({ rows, format, short, unit, selected, onPick }: {
  rows: RangeRow[]; format: (v: number) => string; short: (v: number) => string; unit: string; selected?: string; onPick?: (id: string) => void
}) {
  const ends = rows.flatMap(r => r.points.flatMap(p => [p.lo, p.hi]))
  const lo = Math.min(0, ...ends) * 1.05, hi = Math.max(0, ...ends) * 1.05 || 1
  const at = (v: number) => `${((v - lo) / (hi - lo)) * 100}%`
  const marks = ticks(lo, hi, 6)
  const lines = marks.map(t => <i key={t} className={t === 0 ? 'zero' : 'tick'} style={{ left: at(t) }} />)
  const row = (r: RangeRow) => <><span>{r.name}<small>{r.sub}</small></span>
    <span className={`track n${r.points.length}`} title={r.title}>{lines}{r.points.map((p, i) => <span key={i} style={{ '--c': p.color } as CSSProperties}>
      <i className="span" style={{ left: at(p.lo), width: `${((p.hi - p.lo) / (hi - lo)) * 100}%` }} /><i className="point" style={{ left: at(p.at) }} /></span>)}</span><b>{format(r.points[0].at)}</b></>
  return <div className="ranges">
    {rows.map(r => onPick ? <button key={r.id} className="range" aria-pressed={r.id === selected} onClick={() => onPick(r.id)}>{row(r)}</button> : <div key={r.id} className="range">{row(r)}</div>)}
    <div className="range scale"><span>{unit}</span><span className="track">{marks.map(t => <em key={t} style={{ left: at(t) }}>{short(t)}</em>)}</span><b /></div>
  </div>
}

export function Ring({ share, children }: { share: number | null; children: ReactNode }) {
  const R = 46.5, C = 2 * Math.PI * R
  return <div className="ring"><svg width={104} height={104} aria-hidden>
    <circle cx={52} cy={52} r={R} fill="none" stroke="var(--hero-track)" strokeWidth={11} />
    {share != null && share > 0 && <circle cx={52} cy={52} r={R} fill="none" stroke="#4cb8ff" strokeWidth={11} strokeLinecap="round" strokeDasharray={`${share * C} ${C}`} />}
  </svg><b>{children}</b></div>
}

/** Daily price on the right-hand scale with ATM IV over it on the left. Days sit at their calendar date, so closed days leave gaps. */
export function IvPriceChart({ symbol, days, candles: wanted }: { symbol: string; days: IvDay[]; candles: boolean }) {
  const at = days.map(d => Date.parse(d.day) / 864e5), first = at[0], span = at[at.length - 1] - first + 1
  const f = useFrame({ xs: at, height: 420, head: 26, extent: days.flatMap(d => wanted && d.high != null ? [d.high, d.low] : [d.close]) })
  const ivs = days.flatMap(d => d.iv == null ? [] : [d.iv]), low = ivs.length ? Math.min(...ivs) : 0, high = ivs.length ? Math.max(...ivs) : 1
  const pad = (high - low) * 0.08 || 0.01, lo = Math.max(0, low - pad), hi = high + pad
  const yIv = (v: number) => f.bottom - ((v - lo) / (hi - lo)) * (f.bottom - f.head)
  const right = f.width - 58, step = (right - LEFT) / span, body = Math.max(1, Math.min(12, step * 0.62))
  const candles = wanted && step >= 1.5, fridays = step >= 2.4 // closer than this they would only smear together
  const place = (n: number) => LEFT + step * (n - first + 0.5), x = (i: number) => place(at[i])
  const path = (value: (d: IvDay) => number | null, y: (v: number) => number) => {
    let pen = false // h0 leaves a dot where a day has no neighbour to join to
    return days.map((d, i) => { const v = value(d); if (v == null) { pen = false; return '' } const s = `${pen ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}${pen ? '' : 'h0'}`; pen = true; return s }).join('')
  }
  const iso = (n: number) => new Date(n * 864e5).toISOString().slice(0, 10), every = [1, 2, 5, 10].find(n => step * n >= 52)
  const dates: Ref[] = every ? Array.from({ length: Math.ceil(span / every) }, (_, i) => ({ value: first + i * every, label: shortDay(iso(first + i * every)) }))
    : Array.from({ length: span }, (_, i) => first + i).filter(n => iso(n).endsWith('-01')).map(n => ({ value: n, label: monthOf(iso(n)) }))
  const find = (e: PointerEvent<SVGSVGElement>) => {
    const px = e.clientX - e.currentTarget.getBoundingClientRect().left
    f.setHover(at.reduce((best, _, i) => Math.abs(x(i) - px) < Math.abs(x(best) - px) ? i : best, 0))
  }
  const h = f.hover == null ? null : days[f.hover], before = f.hover ? days[f.hover - 1] : null
  const price = (v: number) => num(v, f.hi - f.lo < 10 ? 1 : 0)
  return <><Legend items={[...(candles ? [{ name: `${symbol} up day`, color: 'var(--up)', box: true }, { name: `${symbol} down day`, color: 'var(--dn)', box: true }] : [{ name: symbol, color: 'var(--s1)' }]),
    { name: 'ATM IV', color: 'var(--iv)' }, ...(fridays ? [{ name: 'Friday', color: 'var(--iv)', round: true }] : [])]} />
    <div className="chart" ref={f.ref}>
      {f.width > 0 && <svg width={f.width} height={f.height} role="img" aria-label={`${symbol} daily price and at-the-money volatility`} tabIndex={0} onKeyDown={f.move} onPointerMove={find} onPointerLeave={() => f.setHover(null)} onBlur={() => f.setHover(null)}>
        <text x={0} y={11} className="ref-label">ATM IV</text><text x={f.width} y={11} textAnchor="end" className="ref-label">{symbol}</text>
        {ticks(f.lo, f.hi, 6).map(t => <g key={t}><line x1={LEFT} x2={right} y1={f.y(t)} y2={f.y(t)} className="grid" /><text x={right + 8} y={f.y(t) + 4}>{price(t)}</text></g>)}
        {ivs.length > 0 && ticks(lo, hi, 6).map(t => <g key={t}><line x1={LEFT - 5} x2={LEFT} y1={yIv(t)} y2={yIv(t)} className="axis" /><text x={LEFT - 9} y={yIv(t) + 4} textAnchor="end">{pct(t, hi - lo < 0.04 ? 1 : 0)}</text></g>)}
        {spaced(dates, place).map(t => <text key={t.value} x={place(t.value)} y={f.height - 8} textAnchor="middle">{t.label}</text>)}
        {h && f.hover != null && <line x1={x(f.hover)} x2={x(f.hover)} y1={f.head} y2={f.bottom} className="cross" opacity={0.5} />}
        {candles ? days.map((d, i) => {
          if (d.open == null || d.high == null || d.low == null) return null
          const top = f.y(Math.max(d.open, d.close)), end = f.y(Math.min(d.open, d.close))
          return <g key={d.day} fill={d.close >= d.open ? 'var(--up)' : 'var(--dn)'}><rect x={x(i) - 0.5} width={1} y={f.y(d.high)} height={Math.max(f.y(d.low) - f.y(d.high), 1)} /><rect x={x(i) - body / 2} width={body} y={top} height={Math.max(end - top, 1)} rx={Math.min(1.5, body / 4)} /></g>
        }) : <path d={path(d => d.close, f.y)} fill="none" stroke="var(--s1)" strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />}
        {[['var(--card)', 5], ['var(--iv)', 2]].map(([c, w]) => <path key={c} d={path(d => d.iv, yIv)} fill="none" stroke={c as string} strokeWidth={w} strokeLinejoin="round" strokeLinecap="round" />)}
        {fridays && days.map((d, i) => d.iv != null && new Date(d.day).getUTCDay() === 5 && <circle key={d.day} cx={x(i)} cy={yIv(d.iv)} r={step < 5 ? 3 : 4.5} fill="var(--iv)" className="dot" />)}
        {h && f.hover != null && <>{!candles && <circle cx={x(f.hover)} cy={f.y(h.close)} r={4.5} fill="var(--s1)" className="dot" />}{h.iv != null && <circle cx={x(f.hover)} cy={yIv(h.iv)} r={5.5} fill="var(--iv)" className="dot" />}</>}
      </svg>}
      {h && f.hover != null && <Tip x={x(f.hover)} width={f.width}><b>{new Date(h.day).toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })}</b>
        <span><i style={{ background: 'var(--iv)' }} /><strong>{pct(h.iv)}</strong> ATM IV</span>{h.expiry && <span className="mut">from the {shortDay(h.expiry)} expiry</span>}
        <span><strong>{num(h.close)}</strong> close{before && ` (${signedPct(h.close / before.close - 1, 2)})`}</span>
        {h.open != null && <><span><strong>{num(h.open)}</strong> open</span><span><strong>{num(h.high)}</strong> high</span><span><strong>{num(h.low)}</strong> low</span></>}</Tip>}
    </div>{wanted && !candles && f.width > 0 && <p className="note">These dates are too close together for candles, so the closing price is drawn as a line.</p>}</>
}

/** Bars around zero with a line in its own panel above, both on the same dates. `picked` is owned by the caller. */
export function BarsUnderLine({ labels, line, bars, lineFormat, barFormat, picked, onPick, label, axis = 'Net bought or sold, ₹ crore' }: {
  axis?: string; labels: string[]; line: Series; bars: Series[]; lineFormat: (v: number) => string; barFormat: (v: number) => string
  picked: number | null; onPick: (i: number | null) => void; label: string
}) {
  const [ref, width] = useWidth()
  const TOP = 22, SPLIT = 122, HEAD = 158, height = 392, bottom = height - BOTTOM, right = width - 12
  const known = (v: Values) => v.filter((x): x is number => x != null)
  const closes = known(line.values), flows = [0, ...bars.flatMap(b => known(b.values))]
  const scale = (values: number[], from: number, to: number) => {
    const lo = Math.min(...values), hi = Math.max(...values), pad = (hi - lo) * 0.08 || 1
    return { lo: lo - pad, hi: hi + pad, y: (v: number) => from - ((v - lo + pad) / (hi - lo + 2 * pad)) * (from - to) }
  }
  const a = scale(closes.length ? closes : [0, 1], SPLIT, TOP), b = scale(flows, bottom, HEAD)
  const band = (right - LEFT) / Math.max(labels.length, 1), mid = (i: number) => LEFT + band * (i + 0.5)
  const bar = Math.min(16, Math.max(1, (band * 0.76 - 2 * (bars.length - 1)) / bars.length)), every = Math.max(1, Math.ceil(54 / band))
  let pen = false
  const path = line.values.map((v, i) => { if (v == null) { pen = false; return '' } const s = `${pen ? 'L' : 'M'}${mid(i)} ${a.y(v)}`; pen = true; return s }).join('')
  const find = (e: PointerEvent<SVGSVGElement>) => {
    const i = Math.floor((e.clientX - e.currentTarget.getBoundingClientRect().left - LEFT) / band)
    onPick(i >= 0 && i < labels.length ? i : null)
  }
  const move = (e: KeyboardEvent) => {
    const step = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
    if (!step) return
    e.preventDefault()
    onPick(Math.min(Math.max((picked ?? labels.length - 1) + step, 0), labels.length - 1))
  }
  const grid = (s: typeof a, n: number, format: (v: number) => string) => ticks(s.lo, s.hi, n).map(t => <g key={t}>
    <line x1={LEFT} x2={right} y1={s.y(t)} y2={s.y(t)} className={t === 0 ? 'axis' : 'grid'} /><text x={LEFT - 8} y={s.y(t) + 4} textAnchor="end">{format(t)}</text></g>)
  return <div className="chart" ref={ref}>{width > 0 && <svg width={width} height={height} role="img" aria-label={label} tabIndex={0} onKeyDown={move} onPointerMove={find} onPointerLeave={() => onPick(null)}>
    {picked != null && <rect x={LEFT + band * picked} y={TOP} width={band} height={bottom - TOP} rx={6} className="band" />}
    <text x={LEFT} y={10} className="ref-label">{line.name}</text><text x={LEFT} y={HEAD - 10} className="ref-label">{axis}</text>
    {grid(a, 3, lineFormat)}{grid(b, 6, barFormat)}
    {labels.map((l, i) => (labels.length - 1 - i) % every === 0 && <text key={i} x={mid(i)} y={height - 8} textAnchor="middle">{l}</text>)}
    {bars.map((s, j) => <g key={s.name} fill={s.color}>{s.values.map((v, i) => v ? <rect key={i} x={mid(i) - (bars.length * bar + 2 * (bars.length - 1)) / 2 + j * (bar + 2)}
      width={bar} y={Math.min(b.y(v), b.y(0))} height={Math.max(1, Math.abs(b.y(v) - b.y(0)))} rx={Math.min(3, bar / 3)} /> : null)}</g>)}
    <path d={path} fill="none" stroke={line.color} strokeWidth={2} strokeLinejoin="round" />
    {picked != null && line.values[picked] != null && <circle cx={mid(picked)} cy={a.y(line.values[picked]!)} r={4.5} fill={line.color} className="dot" />}
  </svg>}</div>
}

/** Two lines on their own scales, one above the other on the same moments, read together. */
export function TwoPanels({ label, titles, ticks: xTicks, top, bottom }: { label: string; titles: string[]; ticks: Ref[]; top: Series; bottom: Series }) {
  const [ref, width] = useWidth()
  const [hover, setHover] = useState<number | null>(null)
  const n = titles.length, right = width - 14, x = (i: number) => LEFT + (i / Math.max(n - 1, 1)) * (right - LEFT)
  const panel = (s: Series, from: number, to: number) => {
    const known = s.values.filter((v): v is number => v != null), lo = Math.min(...known), hi = Math.max(...known), pad = (hi - lo) * 0.08 || 1
    const y = (v: number) => from - ((v - lo + pad) / (hi - lo + 2 * pad)) * (from - to)
    let pen = false
    const d = s.values.map((v, i) => { if (v == null) { pen = false; return '' } const c = `${pen ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`; pen = true; return c }).join('')
    return <g><text x={LEFT} y={to - 9} className="ref-label">{s.name}</text>
      {known.length > 0 && ticks(lo - pad, hi + pad, 4).map(t => <g key={t}><line x1={LEFT} x2={right} y1={y(t)} y2={y(t)} className="grid" /><text x={LEFT - 8} y={y(t) + 4} textAnchor="end">{num(t, hi - lo < 8 ? 1 : 0)}</text></g>)}
      <path d={d} fill="none" stroke={s.color} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
      {hover != null && s.values[hover] != null && <circle cx={x(hover)} cy={y(s.values[hover]!)} r={4.5} fill={s.color} className="dot" />}</g>
  }
  const move = (e: KeyboardEvent) => {
    const step = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
    if (!step) return
    e.preventDefault(); setHover(h => Math.min(Math.max((h ?? n - 1) + step, 0), n - 1))
  }
  return <div className="chart" ref={ref}>{width > 0 && <svg width={width} height={346} role="img" aria-label={label} tabIndex={0} onKeyDown={move} onPointerLeave={() => setHover(null)} onBlur={() => setHover(null)}
    onPointerMove={e => setHover(Math.min(n - 1, Math.max(0, Math.round(((e.clientX - e.currentTarget.getBoundingClientRect().left - LEFT) / (right - LEFT)) * (n - 1)))))}>
    {hover != null && <line x1={x(hover)} x2={x(hover)} y1={20} y2={320} className="cross" opacity={0.5} />}
    {panel(top, 160, 22)}{panel(bottom, 320, 196)}
    {spaced(xTicks, x).map(t => <text key={t.value} x={x(t.value)} y={338} textAnchor="middle">{t.label}</text>)}</svg>}
    {hover != null && <Tip x={x(hover)} width={width}><b>{titles[hover]}</b><Values series={[top, bottom]} i={hover} format={v => num(v)} /></Tip>}</div>
}
