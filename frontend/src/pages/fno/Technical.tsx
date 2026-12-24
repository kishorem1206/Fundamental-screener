/** Prices meeting a moving average, and candle patterns, across every F&O name. */
import { useExplain } from '../../insights/useExplain'
import { Fragment, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, type Frame, type Screen, type TechHours, type TechRecord, type TechSignal, type Technical } from './api'
import { Many } from './Calendar'
import { useLoad, usable } from './ChainInfo'
import { LineChart } from './charts'
import { Pager, Shortcuts, Star, watched, type Desk, type Go } from './desk'
import { clock, DASH, day, num, pct, shortDay, signedPct, weekday } from './format'
import { icons } from './icons'
import { Basis, Card, Move, Pct } from './ui'

const FRAMES: Record<Frame, [string, string]> = { H: ['hourly', 'candles'], D: ['daily', 'days'], W: ['weekly', 'weeks'], M: ['monthly', 'months'] }
const REFRESH_MS = 60_000

let held: Technical | null = null // shared by the two pages that show signals
export function useTechnical() {
  const [t, setT] = useState(held), [error, setError] = useState('')
  useEffect(() => {
    const abort = new AbortController()
    let timer = 0
    const load = () => {
      if (document.hidden) { timer = window.setTimeout(load, 2000); return }
      api.technical(abort.signal).then(x => { setT(held = x); setError(''); if (x.live) timer = window.setTimeout(load, REFRESH_MS) })
        .catch(e => { if (!abort.signal.aborted) { setError((e as Error).message); timer = window.setTimeout(load, REFRESH_MS) } })
    }
    load()
    return () => { abort.abort(); clearTimeout(timer) }
  }, [])
  return { t, error }
}

/** Sixty-minute candles come from Kite one name at a time, so the list fills up while it loads. */
function useHours(on: boolean) {
  const [h, setH] = useState<TechHours | null>(null), [error, setError] = useState('')
  useEffect(() => {
    if (!on) return
    const abort = new AbortController()
    let timer = 0
    const load = () => api.technicalHours(abort.signal).then(x => { setH(x); setError(x.error ?? ''); timer = window.setTimeout(load, x.loading ? 3000 : REFRESH_MS) }).catch(e => { if (!abort.signal.aborted) setError((e as Error).message) })
    load()
    return () => { abort.abort(); clearTimeout(timer) }
  }, [on])
  return on ? { h, error } : { h: null, error: '' }
}

export const signalId = (s: TechSignal) => [s.symbol, s.frame, s.day, s.kind, s.name].join(' ')
const cap = (x: string) => x[0].toUpperCase() + x.slice(1)
export const SignalName = ({ s }: { s: TechSignal }) => <span className="r signal">{s.kind === 'candle' && <span className={s.side > 0 ? 'up' : 'dn'} title={s.side > 0 ? 'Said to point up' : 'Said to point down'}>{s.side > 0 ? icons.up : icons.down}</span>}
  <b>{s.kind === 'ma' ? `${s.name} ${FRAMES[s.frame][0]} moving average` : s.name}{s.kind === 'candle' && <small> {cap(FRAMES[s.frame][0])}</small>}</b>
  {s.so_far && <span className="tag" title={`This ${s.frame === 'W' ? 'week' : 'month'} is not over, so the signal can still disappear`}>So far</span>}</span>
export const when = (s: TechSignal) => s.day.length > 10 ? `${day(s.day)}, ${clock(s.day).replace(/:\d\d /, ' ')}` : day(s.day)

/** What the signal is, where it happened, and what the price did after earlier ones. */
export function SignalMore({ s }: { s: TechSignal }) {
  const r = useLoad<TechRecord>(signal => api.technicalRecord(s, signal), signalId(s))
  if (!r || typeof r === 'string') return <p className="empty">{r ?? 'Loading…'}</p>
  const [, many] = FRAMES[s.frame], at = r.candles.map(c => c.day), i = at.indexOf(s.day), few = r.times < 10
  const ticks = at.map((d, n) => ({ value: n, label: shortDay(d.slice(0, 10)) })).filter((_, n) => n % Math.ceil(at.length / 8) === 0)
  return <div className="signal-more"><div><LineChart label={`${s.symbol} ${FRAMES[s.frame][0]} closes`} height={220} xs={at.map((_, n) => n)} xTicks={ticks} xFormat={n => day(at[n])} yFormat={v => num(v, v < 1000 ? 1 : 0)} tipFormat={v => num(v)}
    marks={i >= 0 ? [{ value: i, label: 'Signal' }] : undefined}
    series={[{ name: 'close', color: 'var(--s1)', values: r.candles.map(c => c.close) }, ...(r.average ? [{ name: `${s.name} average`, color: 'var(--s7)', values: r.average }] : [])]} /></div>
    <div><p>{r.means}{s.level != null && <>: <b>{num(s.level)}</b>. It closed {s.above ? 'above' : 'below'} it</>}.</p>
      {r.rose == null ? <p>It has not happened before in the prices stored here.</p> : <p>Earlier times it happened to {s.symbol}, the price was higher {r.after} {many} later in <b>{pct(r.rose, 0)}</b> of {r.times} {r.times === 1 ? 'case' : 'cases'}. After any {FRAMES[s.frame][0]} candle at all that was {pct(r.usual, 0)}.</p>}
      <p className="note">{few ? 'So few cases say almost nothing. ' : 'A signal says something only where its figure is well away from the usual one. '}{r.since && `Counted since ${day(r.since.slice(0, 10))}.`}</p></div></div>
}

/** The name's option figures, from the screener, and where to go next. */
export function SignalFigures({ symbol, onGo, onIdeas }: { symbol: string; onGo: Go; onIdeas: (symbol: string) => void }) {
  const got = useLoad<Screen>(s => api.screener(s), ''), r = usable(got)?.rows.find(x => x.symbol === symbol), wait = got == null ? '…' : DASH
  const facts: [string, ReactNode, string][] = [['PCR', r ? num(r.near_pcr) : wait, 'PE open interest divided by CE open interest, over the nearest expiries'], ['Daily volume', r ? r.sector === 'Index' ? DASH : r.volume_ratio == null ? DASH : `${num(r.volume_ratio, 2)}x` : wait, 'Shares traded in the day against the daily average of the last 200 days'],
    ['Futures OI change', r ? <>{signedPct(r.oi_change)} <Basis live={r.oi_live} /></> : wait, 'The first three futures together, since the close before'], ['ATM IV', r ? <>{pct(r.atm_iv)} {r.atm_iv_change != null && <small>(<Move v={r.atm_iv_change * 100} d={1} />)</small>}</> : wait, 'Volatility priced into the strike nearest the money, and its change in points'],
    ['IVP', r ? r.ivp == null ? DASH : num(r.ivp * 100, 0) : wait, 'Share of the past year’s days with a lower volatility'], ['Results', r ? r.sector === 'Index' ? 'N/A' : r.result ? day(r.result) : 'Not announced' : wait, 'Next results day']]
  return <><dl className="facts three six">{facts.map(([k, v, hint]) => <div key={k} title={hint}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
    <div className="r wrap"><button className="btn" onClick={() => onGo(symbol, 'chain')}>{icons.chain}Option chain</button><button className="btn" onClick={() => onIdeas(symbol)}>{icons.study}Strategies</button><button className="btn" onClick={() => onGo(symbol, 'strategy')}>{icons.strategy}Builder</button><button className="btn" onClick={() => onGo(symbol, 'oi')}>{icons.oi}Open interest</button></div></>
}

const FIFTY = 'NIFTY50'
const none = { frames: ['D'] as Frame[], ma: true, candles: true, up: true, down: true, more: false, watch: false, stocks: [] as string[], sectors: [] as string[] }
let kept = { f: none, size: 20 }

export default function TechnicalPage({ kite, notice, desk, onGo, onIdeas }: { kite: boolean; notice: ReactNode; desk: Desk; onGo: Go; onIdeas: (symbol: string) => void }) {
  const { t, error } = useTechnical(), [{ f, size }, setState] = useState(kept), [page, setPage] = useState(1), [open, setOpen] = useState('')
  const set = (c: Partial<typeof none>) => { setState(kept = { ...kept, f: { ...f, ...c } }); setPage(1) }
  const hourly = f.frames.includes('H') && kite, hours = useHours(hourly)
  const chosen = (x: string) => (!f.stocks.length || f.stocks.includes(x)) && (!f.sectors.length || f.sectors.includes(t?.symbols[x]?.sector ?? '') || (!!t?.symbols[x]?.nifty50 && f.sectors.includes(FIFTY))) && (!f.watch || watched(desk, x))
  const rows = useMemo(() => [...(t?.rows ?? []), ...(hours.h?.rows ?? [])].filter(s => f.frames.includes(s.frame) && (s.kind === 'ma' ? f.ma : f.candles && (s.side > 0 ? f.up : f.down)) && (!s.more || f.more) && chosen(s.symbol))
    .sort((a, b) => b.day.localeCompare(a.day) || a.symbol.localeCompare(b.symbol)), [t, hours.h, f, desk]) // eslint-disable-line react-hooks/exhaustive-deps
  const opened = rows.find(s => signalId(s) === open), some = t && (f.stocks.length || f.sectors.length || f.watch)
  useExplain('fno.technical', t && { frames: (['H', 'D', 'W', 'M'] as const).filter(x => f.frames.includes(x) && (x !== 'H' || kite)), ma: f.ma, candles: f.candles, up: f.up, down: f.down, more: f.more, watch: f.watch,
    symbols: some ? Object.keys(t.symbols).filter(chosen).sort() : null, opened: opened ? { symbol: opened.symbol, frame: opened.frame, kind: opened.kind, name: opened.name } : null })
  if (!t) return <main className="full"><Card><p className="empty">{error || 'Looking through the candles of every F&O name…'}</p></Card></main>
  const pages = Math.max(1, Math.ceil(rows.length / size)), at = Math.min(page, pages)
  const box = (label: string, on: boolean, go: (v: boolean) => void, hint?: string, off = false) => <label className="check" title={hint}><input type="checkbox" checked={on} disabled={off} onChange={e => go(e.target.checked)} />{label}</label>
  const names = Object.keys(t.symbols).sort(), sectors = [...(names.some(n => t.symbols[n].nifty50) ? [FIFTY] : []), ...[...new Set(names.map(n => t.symbols[n].sector))].sort()]
  const frame = (id: Frame) => box(cap(FRAMES[id][0]), f.frames.includes(id), v => set({ frames: v ? [...f.frames, id] : f.frames.filter(x => x !== id) }), id === 'H' && !kite ? 'Hourly candles need a Kite login with the market-data plan' : undefined, id === 'H' && !kite)
  const problems = [error, t.note, hours.error].filter(Boolean)
  return <main className="full">{notice}{problems.length > 0 && <div className="notice bad" role="alert"><span>{problems.join(' ')}</span></div>}
    <Card title="Technical signals" sub={`Moving averages touched and candle patterns formed, up to ${t.live ? 'today' : t.day ? weekday(t.day) : 'the last close'}. ${num(rows.length, 0)} found.`}>
      <div className="filters"><div role="group" aria-label="Candle length">{(['H', 'D', 'W', 'M'] as const).map(id => <Fragment key={id}>{frame(id)}</Fragment>)}</div>
        <div role="group" aria-label="Kind">{box('Moving averages', f.ma, v => set({ ma: v }), 'The price range of the candle held the average of the last 50, 100 or 200 closes')}{box('Candles', f.candles, v => set({ candles: v }))}</div>
        <div role="group" aria-label="Candle direction">{box('Bullish', f.up, v => set({ up: v }), 'Candle patterns said to point up', !f.candles)}{box('Bearish', f.down, v => set({ down: v }), 'Candle patterns said to point down', !f.candles)}{box('More patterns', f.more, v => set({ more: v }), 'Other well-known patterns, and every pattern of an index. Sensibull does not list these', !f.candles)}</div>
        <div><Many label="Stocks" all={names} on={f.stocks} set={v => set({ stocks: v })} /><Many label="Sectors" all={sectors} on={f.sectors} set={v => set({ sectors: v })} />{box('My watchlist', f.watch, v => set({ watch: v }))}<button className="btn" onClick={() => set(none)}>Reset</button></div></div>
      {hourly && hours.h?.loading && <p className="note" role="status">Reading hourly candles from Kite: {hours.h.loading.done} of {hours.h.loading.total} names.</p>}
      {!rows.length ? <p className="empty">Nothing matches these filters.</p> : <><div className="scroll"><table className="plain signals"><thead><tr><th scope="col">Date</th><th scope="col" className="l">Signal</th><th scope="col" className="l">Underlying</th><th scope="col">Price</th><th scope="col">Change</th><th scope="col">More</th></tr></thead>
        <tbody>{rows.slice((at - 1) * size, at * size).map(s => { const id = signalId(s), x = t.symbols[s.symbol], on = open === id
          return <Fragment key={id}><tr><th scope="row">{when(s)}</th><td className="l"><SignalName s={s} /></td><td className="l"><span className="r"><Star desk={desk} symbol={s.symbol} /><button className="name" onClick={() => onGo(s.symbol, 'stockdata')}>{s.symbol}</button><Shortcuts symbol={s.symbol} onGo={onGo} desk={desk} /></span></td>
            <td>{x ? num(x.price) : DASH}</td><td><Pct v={x?.change} d={2} /></td><td><button className="btn mini" aria-expanded={on} aria-label={`${on ? 'Show less' : 'Show more'} about ${s.symbol}, ${s.name}`} onClick={() => setOpen(on ? '' : id)}>{on ? 'Show less' : 'Show more'}</button></td></tr>
            {on && <tr className="opened"><td colSpan={6}><div className="stack"><SignalFigures symbol={s.symbol} onGo={onGo} onIdeas={onIdeas} /><SignalMore s={s} /></div></td></tr>}</Fragment> })}</tbody></table></div>
        <Pager page={at} pages={pages} size={size} onPage={setPage} onSize={n => { setState(kept = { ...kept, size: n }); setPage(1) }} /></>}
      <p className="note">A signal is only a description of past prices. Open “Show more” to see what the price really did after earlier ones. Weekly and monthly signals carry the date of the last day traded in that week or month.{t.live && ' Today’s candle is not finished, so its signals can still disappear.'}</p>
    </Card>
    <p className="note foot">Analysis only. This app can’t place orders. Not investment advice.</p></main>
}
