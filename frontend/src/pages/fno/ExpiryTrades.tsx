/** Where will the index close at expiry? Pick a level on the chart and see a small trade with a limited loss for it. */
import { useExplain } from '../../insights/useExplain'
import { useEffect, useMemo, useState, type KeyboardEvent, type PointerEvent, type ReactNode } from 'react'
import { api, type ChartLeg, type ExpiryIdea, type ExpiryIdeas, type Leg, type Margin, type Payoff } from './api'
import { LineChart, ticks, useWidth } from './charts'
import { compact, DASH, day, num, pct, rupees, shortDay, signedPct, signedRupees, strike, weekday } from './format'
import { icons } from './icons'
import { moment, useTimeCharts } from './timecharts'
import { Above, Card, Dialog, Seg } from './ui'

const SYMBOLS = ['NIFTY', 'BANKNIFTY', 'SENSEX']
type View = 'bullish' | 'bearish' | 'neutral'
const RISK: Record<ExpiryIdea['risk'], string> = { Defensive: 'var(--up-t)', Moderate: 'var(--s4)', Aggressive: 'var(--s2)', YOLO: 'var(--dn-t)' }
const OPEN = 9 * 60 + 15, SESSION = 375, REFRESH = 20_000

function useIdeas() {
  const [got, setGot] = useState<Record<string, ExpiryIdeas>>({}), [error, setError] = useState('')
  useEffect(() => {
    const abort = new AbortController()
    let timer = 0
    const load = async () => {
      let live = true
      if (!document.hidden) {
        const all = await Promise.allSettled(SYMBOLS.map(s => api.expiryIdeas(s, abort.signal)))
        if (abort.signal.aborted) return
        const good = all.flatMap(x => (x.status === 'fulfilled' ? [x.value] : [])), bad = all.find(x => x.status === 'rejected')
        setGot(g => ({ ...g, ...Object.fromEntries(good.map(x => [x.symbol, x])) })); setError(bad ? (bad.reason as Error).message : '')
        live = !good.length || good.some(x => x.live)
      }
      if (live) timer = window.setTimeout(load, REFRESH)
    }
    load()
    return () => { abort.abort(); clearTimeout(timer) }
  }, [])
  return { got, error }
}

const pad = (n: number) => String(n).padStart(2, '0')
function Countdown({ expiry }: { expiry: string }) {
  const end = Date.parse(`${expiry}T15:30:00+05:30`), [now, setNow] = useState(Date.now)
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t) }, [])
  const s = Math.max(0, Math.floor((end - now) / 1000)), h = Math.floor(s / 3600)
  return <span className="time-left">Time left <b>{h >= 48 ? `${Math.floor(h / 24)} days ${h % 24} h` : `${pad(h)}:${pad(Math.floor(s / 60) % 60)}:${pad(s % 60)}`}</b></span>
}

const L = 58, T = 10, B = 28, H = 520
function Plot({ d, ideas, idea, onPick, kite, zoom }: { d: ExpiryIdeas; ideas: ExpiryIdea[]; idea: ExpiryIdea | undefined; onPick: (risk: string) => void; kite: boolean; zoom: number }) {
  const [ref, width] = useWidth(), [hover, setHover] = useState<number | null>(null)
  const { d: past } = useTimeCharts({ symbol: d.symbol, every: kite ? '1h' : '1d', years: 1 })
  const p = useMemo(() => {
    const at = past?.at ?? [], held = [...new Set(at.map(t => t.slice(0, 10)))].slice(kite ? -6 : -16), days = [...new Set([...held, ...d.days])].sort()
    const where = (t: string) => { const i = days.indexOf(t.slice(0, 10)); if (i < 0) return null; if (t.length <= 10) return i + 1; const m = +t.slice(11, 13) * 60 + +t.slice(14, 16) - OPEN; return i + Math.min(1, Math.max(0, m / SESSION)) }
    const points = at.flatMap((t, i) => { const x = where(t), y = past!.spot[i]; return x == null || y == null ? [] : [{ t, x, y }] })
    const latest = where(d.live ? d.at : d.at.slice(0, 10))
    if (latest != null && (!points.length || latest > points.at(-1)!.x)) points.push({ t: d.at, x: latest, y: d.price })
    return { days, points }
  }, [past, d, kite])
  const narrow = width < 560, right = width - (narrow ? 66 : 106), n = p.days.length, end = p.days.indexOf(d.expiry) + 1
  const x = (v: number) => L + (v / Math.max(n, 1)) * (right - L)
  const marks = ideas.flatMap(i => [i.low, i.high]).filter((v): v is number => v != null), all = [...p.points.map(q => q.y), ...marks, d.price]
  const reach = Math.max(...all.map(v => Math.abs(v - d.price))) * 1.08 * zoom, y = (v: number) => T + ((d.price + reach - v) / (2 * reach)) * (H - B - T)
  const last = p.points.at(-1), aim = idea && (idea.low != null && idea.high != null ? Math.min(Math.max(d.price, idea.low), idea.high) : idea.low ?? idea.high)!
  const inside = (v: number) => Math.min(Math.max(y(v), T), H - B)
  const band = idea && [idea.high == null ? T : inside(idea.high), idea.low == null ? H - B : inside(idea.low)]
  // Labels beside the chart, pushed apart where levels are close.
  const names = ideas.flatMap(i => (i.low != null && i.high != null ? [{ i, v: i.high, text: strike(i.high) }, { i, v: i.low, text: strike(i.low) }] : [{ i, v: (i.low ?? i.high)!, text: `${i.low != null ? 'Above' : 'Below'} ${strike(i.low ?? i.high)}` }])).filter(q => y(q.v) >= T && y(q.v) <= H - B).sort((a, b) => b.v - a.v)
  let floor = -Infinity
  const placed = names.map(q => { floor = Math.max(y(q.v) + 4, floor + 17); return { ...q, at: floor } })
  const over = Math.max(0, floor - (H - B)), pick = hover != null ? p.points[Math.min(hover, p.points.length - 1)] : null
  const find = (e: PointerEvent<SVGSVGElement>) => { const px = e.clientX - e.currentTarget.getBoundingClientRect().left; if (p.points.length) setHover(px > right ? null : p.points.reduce((m, q, i) => (Math.abs(x(q.x) - px) < Math.abs(x(p.points[m].x) - px) ? i : m), 0)) }
  const move = (e: KeyboardEvent) => { const by = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0; if (by && p.points.length) { e.preventDefault(); setHover(Math.min(Math.max((hover ?? p.points.length) + by, 0), p.points.length - 1)) } }
  const every = Math.max(1, Math.ceil((narrow ? 46 : 58) / ((right - L) / Math.max(n, 1))))
  return <div className="chart expiry-chart" ref={ref}>
    {width > 0 && <svg width={width} height={H} role="img" aria-label={`${d.symbol} until expiry on ${day(d.expiry)}${idea ? `, with the level ${idea.name}` : ''}`} tabIndex={0} onPointerMove={find} onPointerLeave={() => setHover(null)} onKeyDown={move} onBlur={() => setHover(null)}>
      <defs><clipPath id="expiry-plot"><rect x={L} y={T} width={Math.max(0, right - L)} height={H - B - T} /></clipPath></defs>
      {ticks(d.price - reach, d.price + reach, 8).map(t => <g key={t}><line x1={L} x2={right} y1={y(t)} y2={y(t)} className="grid" /><text x={L - 8} y={y(t) + 4} textAnchor="end">{num(t, 0)}</text></g>)}
      {p.days.map((t, i) => <g key={t}><line x1={x(i)} x2={x(i)} y1={T} y2={H - B} className="grid" />{(n - 1 - i) % every === 0 && <text x={x(i + 0.5)} y={H - 9} textAnchor="middle">{shortDay(t)}</text>}</g>)}
      {band && <rect x={L} width={right - L} y={band[0]} height={Math.max(0, band[1] - band[0])} fill="var(--blue)" opacity={0.13} />}
      <g clipPath="url(#expiry-plot)">
        {idea && [idea.low, idea.high].map(v => v != null && <line key={v} x1={L} x2={right} y1={y(v)} y2={y(v)} stroke="var(--blue)" strokeWidth={2} />)}
        <line x1={L} x2={right} y1={y(d.price)} y2={y(d.price)} stroke="var(--soft)" strokeDasharray="2 4" strokeWidth={1.6} />
        <path d={p.points.map((q, i) => `${i ? 'L' : 'M'}${x(q.x).toFixed(1)} ${y(q.y).toFixed(1)}`).join('')} fill="none" stroke="var(--text)" strokeWidth={2} strokeLinejoin="round" />
        {last && aim != null && end > last.x && <line x1={x(last.x)} y1={y(d.price)} x2={x(end)} y2={y(aim)} stroke="var(--blue)" strokeWidth={2} strokeDasharray="7 5" />}
        {last && <circle cx={x(last.x)} cy={y(d.price)} r={4.5} fill="var(--blue)" className="dot" />}
        {pick && <><line x1={x(pick.x)} x2={x(pick.x)} y1={T} y2={H - B} className="ref" /><circle cx={x(pick.x)} cy={y(pick.y)} r={4.5} fill="var(--text)" className="dot" /></>}
      </g>
      <line x1={x(end)} x2={x(end)} y1={T} y2={H - B} stroke="var(--text)" strokeWidth={1.6} strokeDasharray="4 4" />
      <text x={x(end) - 6} y={H - B - 8} textAnchor="end" className="ref-label">Expiry</text>
      <text x={L + 6} y={y(d.price) - 7} className="ref-label">{d.symbol} {d.live ? 'now' : 'at the close'} {num(d.price)}</text>
      {placed.map(q => { const on = q.i.risk === idea?.risk; return <g key={q.i.risk + q.v} className="level" onClick={() => onPick(q.i.risk)}><circle cx={right + 9} cy={q.at - over - 4} r={3.5} fill={RISK[q.i.risk]} /><text x={right + 17} y={q.at - over} className={on ? 'on' : undefined}>{narrow ? strike(q.v) : q.text}</text></g> })}
    </svg>}
    {pick && <div className="tip" role="status" style={x(pick.x) > width / 2 ? { right: width - x(pick.x) + 12 } : { left: x(pick.x) + 12 }}><b>{moment(pick.t)}</b><span>Price {num(pick.y)}</span></div>}
  </div>
}

const lotsOf = (d: ExpiryIdeas, i: ExpiryIdea): Leg[] => i.legs.map((l, n) => ({ id: n, right: l.right, side: l.side, strike: l.strike, expiry: d.expiry, lots: 1, lot_size: l.lot_size, entry: l.price, iv: l.iv }))
const nameOfLeg = (l: ExpiryIdea['legs'][number]) => `${l.side === 'BUY' ? 'Buy' : 'Sell'} ${strike(l.strike)} ${l.right}`

function Details({ d, idea, kite, onBuilder, onClose }: { d: ExpiryIdeas; idea: ExpiryIdea; kite: boolean; onBuilder: (legs: ChartLeg[]) => void; onClose: () => void }) {
  const [r, setR] = useState<Payoff | string | null>(null), [margin, setMargin] = useState<Margin | string | null>(null), [copied, setCopied] = useState('')
  const [held] = useState({ d, idea }) // stays as it was opened while prices refresh
  useEffect(() => {
    const abort = new AbortController(), legs = lotsOf(held.d, held.idea), bad = (set: (x: string) => void) => (e: Error) => { if (!abort.signal.aborted) set(e.message) }
    api.payoff({ symbol: held.d.symbol, spot: held.d.price, now: held.d.at, atm_iv: held.d.iv, forwards: { [held.d.expiry]: held.d.forward }, legs: legs.map(({ id: _, ...l }) => l) }, abort.signal).then(setR).catch(bad(setR))
    if (kite) api.margin(held.d.symbol, legs, abort.signal).then(setMargin).catch(bad(setMargin)); else setMargin('Log in to Kite to see it')
    return () => abort.abort()
  }, [held, kite])
  const good = r && typeof r !== 'string' ? r : null, copy = () => navigator.clipboard.writeText(idea.legs.map(l => `${l.side} 1 lot (${l.lot_size}) ${d.symbol} ${shortDay(d.expiry)} ${strike(l.strike)} ${l.right} at ${num(l.price)}`).join('\n')).then(() => 'Copied', () => 'Copying was blocked').then(setCopied)
  const rows: [string, ReactNode, string?][] = [['Most you can make', <span className="up">{rupees(held.idea.profit)}</span>, 'Before charges'], ['Most you can lose', <span className="dn">{rupees(held.idea.loss)}</span>, 'Before charges'],
    [held.idea.premium! >= 0 ? 'You pay' : 'You receive', rupees(Math.abs(held.idea.premium!)), 'Premium for one lot'], ['Chance of profit', good ? pct(good.prob_profit, 0) : DASH, 'At expiry, from today’s volatility. An estimate, not a forecast.'],
    ['Break-even', good?.breakevens.length ? good.breakevens.map(b => num(b, 0)).join(' and ') : DASH], ['Charges, in and out', good ? rupees(good.entry_charges + good.exit_charges) : DASH, 'Brokerage, STT, exchange fees, GST and stamp duty'],
    ['Margin to place it', margin && typeof margin !== 'string' ? rupees(margin.initial) : <small>{margin ?? DASH}</small>, 'What the broker blocks while the trades go in']]
  return <Dialog wide title={`${held.d.symbol}: ${held.idea.name}`} onClose={onClose}>
    <p className="mut">{held.idea.risk}, expiry {weekday(held.d.expiry)}. One lot of each trade, {held.d.live ? 'at the prices of the moment you opened this' : `at the closing prices of ${day(held.d.at)}`}.</p>
    <ul className="levels">{held.idea.legs.map(l => <li key={l.right + l.strike}><span className="grow">{nameOfLeg(l)} <span className="mut">1 lot of {l.lot_size}</span></span><b>{num(l.price)}</b></li>)}</ul>
    <dl className="facts three">{rows.map(([k, v, hint]) => <div key={k} title={hint}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
    {typeof r === 'string' && <p className="error" role="alert">{r}</p>}
    {good && <><h3 className="mut">Profit or loss at expiry, after charges</h3><LineChart label="Profit or loss at expiry" height={220} zero xs={good.curve.map(p => p.underlying)} refs={[{ value: held.d.price, label: `Now ${num(held.d.price, 0)}` }]}
      series={[{ name: 'At expiry', color: 'var(--s1)', values: good.curve.map(p => p.at_expiry) }]} xFormat={v => num(v, 0)} yFormat={compact} tipFormat={v => signedRupees(v)} /></>}
    <div className="r wrap end"><button className="btn" onClick={copy} title="A list to type into your broker’s app. This app cannot place orders.">{icons.copy}<span role="status">{copied || 'Copy orders'}</span></button>
      <button className="btn dark" onClick={() => { onClose(); onBuilder(held.idea.legs.map(l => ({ right: l.right, strike: l.strike, expiry: held.d.expiry, lots: l.side === 'BUY' ? 1 : -1 }))) }}>Open in Strategy</button></div>
  </Dialog>
}

export default function ExpiryTrades({ kite, account, notice, onBuilder }: { kite: boolean; account: boolean; notice: ReactNode; onBuilder: (symbol: string, legs: ChartLeg[]) => void }) {
  const { got, error } = useIdeas(), [chosen, setChosen] = useState(''), [view, setView] = useState<View>('bullish'), [risk, setRisk] = useState<string>('YOLO'), [zoom, setZoom] = useState(1), [open, setOpen] = useState(false)
  const known = SYMBOLS.flatMap(s => got[s] ?? []), soonest = [...known].sort((a, b) => a.expiry.localeCompare(b.expiry))[0], symbol = got[chosen] ? chosen : soonest?.symbol ?? '', d = got[symbol]
  const ideas = d?.ideas[view] ?? [], idea = ideas.find(i => i.risk === risk) ?? ideas.at(-1), early = d && (d.at.slice(0, 10) < d.opens), ordered = view === 'bullish' ? [...ideas].reverse() : ideas
  useExplain('fno.expirytrades', d && idea ? { symbol, view, risk: idea.risk } : null)
  return <main className="full charts-page">
    {error && <div className="notice bad" role="alert"><span>{error}</span></div>}{notice}
    <Above><div className="r wrap between expiry-bar"><h2>Where will {symbol || 'the index'} close at expiry?</h2>
      <Seg blue label="Your view" value={view} onChange={setView} options={[{ id: 'bullish', label: 'Bullish' }, { id: 'bearish', label: 'Bearish' }, { id: 'neutral', label: 'Neutral' }]} />
      <span className="r"><button className="btn" aria-label="Zoom out" disabled={zoom >= 3} onClick={() => setZoom(zoom * 1.4)}>−</button><button className="btn" aria-label="Zoom in" disabled={zoom <= 0.3} onClick={() => setZoom(zoom / 1.4)}>+</button></span></div></Above>
    {!d ? <Card><p className="empty">{error ? 'No prices to show yet.' : 'Loading expiry trades…'}</p></Card> : <div className="expiry-page">
      <Card label="Index" className="expiry-list"><ul>{[...known].sort((a, b) => a.expiry.localeCompare(b.expiry)).map(x => <li key={x.symbol}><button aria-pressed={x.symbol === symbol} onClick={() => setChosen(x.symbol)}>
        <b>{x.symbol}</b><span className="tag">Expiry {new Date(x.expiry).toLocaleDateString('en-IN', { weekday: 'long', timeZone: 'UTC' })}, {shortDay(x.expiry)}</span>
        <span>{num(x.price)} {x.prev_close && <span className={x.price >= x.prev_close ? 'up' : 'dn'}>{signedPct(x.price / x.prev_close - 1, 2)}</span>}</span></button></li>)}</ul></Card>
      <Card label="Chart" right={<Countdown expiry={d.expiry} />} title={`${d.symbol}, ${weekday(d.expiry)} expiry`} sub={kite ? 'Hourly prices of the last six sessions' : 'Daily closes. Hourly prices need Kite’s market-data plan.'}><Plot key={d.symbol} d={d} ideas={ideas} idea={idea} onPick={setRisk} kite={kite} zoom={zoom} /></Card>
      <Card title="Pick a level" className="expiry-ideas"><ul>{ordered.map(i => { const on = i.risk === idea?.risk; return <li key={i.risk} className={on ? 'on' : undefined} style={{ borderLeftColor: RISK[i.risk] }}>
        <button aria-pressed={on} onClick={() => setRisk(i.risk)}><b>{i.name}</b><span className="mut">{i.risk}</span></button>
        {on && (i.legs.length ? <><dl className="facts"><div title="If the index closes at expiry past the level, before charges"><dt>Profit</dt><dd className="up">{rupees(i.profit)}</dd></div><div title="The most this can lose, before charges"><dt>Max loss</dt><dd className="dn">{rupees(i.loss)}</dd></div>
          <div title="For one lot. The broker may also block a margin: see the details."><dt>{i.premium! >= 0 ? 'You pay' : 'You get'}</dt><dd>{rupees(Math.abs(i.premium!))}</dd></div></dl>
          <p className="mut">{i.legs.map(nameOfLeg).join(', ')}</p><button className="btn dark" onClick={() => setOpen(true)}>See details</button></> : <p className="mut">One of the options needed has no usable price now.</p>)}</li> })}</ul>
        {early && <p className="note">These prices still hold several days of time value. Sensibull starts to offer these trades three trading days before expiry, from {weekday(d.opens)}.</p>}
        <p className="note">Full profit needs a close {view === 'neutral' ? 'inside the range' : view === 'bullish' ? 'above the level' : 'below the level'} at expiry. Bolder levels pay more and win less often.</p></Card></div>}
    <p className="note foot">Analysis only. This app can’t place orders. Not investment advice.</p>
    {open && d && idea && idea.legs.length > 0 && <Details d={d} idea={idea} kite={account} onBuilder={legs => onBuilder(symbol, legs)} onClose={() => setOpen(false)} />}
  </main>
}
