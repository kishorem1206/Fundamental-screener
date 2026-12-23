/** The Info window of the option chain: key F&O figures, events, candle patterns, futures and contract details. */
import { useEffect, useState, type ReactNode } from 'react'
import { api, type CalendarData, type Chain, type FutureQuote, type SymbolInfo } from './api'
import { compact, DASH, day, num, pct, rupees, shortDay, signedPct, strike, weekday } from './format'
import type { Past } from './side'
import { basis, Dialog, Move, Pct, Seg } from './ui'

type Tab = 'data' | 'events' | 'patterns' | 'futures' | 'contract'
const TABS: Record<Tab, string> = { data: 'F&O data', events: 'Events', patterns: 'Candlestick patterns', futures: 'Futures prices', contract: 'Contract details' }
type Loaded<T> = T | string | null // a string is the reason it could not be loaded

export function useLoad<T>(ask: (signal: AbortSignal) => Promise<T>, key: string): Loaded<T> {
  const [got, setGot] = useState<Loaded<T>>(null)
  useEffect(() => {
    const abort = new AbortController()
    setGot(null)
    ask(abort.signal).then(setGot).catch(e => { if (!abort.signal.aborted) setGot((e as Error).message) })
    return () => abort.abort()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key])
  return got
}
export const usable = <T,>(x: Loaded<T>) => (x == null || typeof x === 'string' ? null : x)
const Waiting = ({ x }: { x: unknown }) => <p className="empty">{typeof x === 'string' ? x : 'Loading…'}</p>

export default function ChainInfo({ c, h, onClose, onPage }: { c: Chain; h: Past; onClose: () => void; onPage: (p: 'oi' | 'calendar') => void }) {
  const [tab, setTab] = useState<Tab>('data')
  const info = useLoad(s => api.symbolInfo(c.symbol, s), c.symbol), futures = useLoad(s => api.futures(c.symbol, s), c.symbol), dates = useLoad(() => api.calendar(), '')
  const change = c.prev_close ? c.spot - c.prev_close : null
  return <Dialog wide title={`${c.symbol} info`} onClose={onClose}>
    <div className="info-top"><div><div className="r wrap"><span className="price">{num(c.spot)}</span>{change != null && <span className={`chg ${change >= 0 ? 'up' : 'dn'}`}>{signedPct(change / c.prev_close!, 2)}</span>}</div>
      <p className="trio">{([['Open', c.today?.[0]], ['High', c.today?.[1]], ['Low', c.today?.[2]], ['Previous close', c.prev_close]] as const).map(([k, v]) => <span key={k}><small>{k}</small> {num(v)}</span>)}</p></div>
      <dl className="trio"><div><dt>Expiry</dt><dd>{shortDay(c.expiry)} <small>{Math.ceil(c.days) === 1 ? '1 day' : `${Math.ceil(c.days)} days`}</small></dd></div>
        {c.future && <div><dt>Future, {shortDay(c.future.expiry)}</dt><dd>{num(c.future.ltp)}</dd></div>}</dl></div>
    <Seg blue label="Info" value={tab} onChange={setTab} options={(Object.keys(TABS) as Tab[]).map(id => ({ id, label: TABS[id] }))} />
    <div className="info-body">{tab === 'data' ? <Data c={c} h={h} info={usable(info)} futures={usable(futures)} onPain={() => onPage('oi')} />
      : tab === 'events' ? <Events c={c} dates={dates} onAll={() => onPage('calendar')} />
        : tab === 'patterns' ? <Patterns c={c} info={info} />
          : tab === 'futures' ? <Futures c={c} futures={futures} />
            : <Contract c={c} futures={usable(futures)} />}</div>
  </Dialog>
}

/** Today's futures open interest against the close before, and how unusual that is for this symbol. */
export function futuresChange(c: Chain, info: SymbolInfo | null, futures: FutureQuote[] | null) {
  if (!info?.future_oi) return null
  const live = c.live && info.day < c.captured_at.slice(0, 10), now = live ? futures?.reduce((a, f) => a + (f.oi ?? 0), 0) : info.future_oi, was = live ? info.future_oi : info.future_oi_before
  if (!now || !was) return null
  const change = now / was - 1, past = info.future_oi_moves, share = past.filter(m => m < Math.abs(change)).length / (past.length || 1)
  return { change, share, live, word: share >= 0.8 ? 'High' : share >= 0.4 ? 'Medium' : 'Low' }
}

function Data({ c, h, info, futures, onPain }: { c: Chain; h: Past; info: SymbolInfo | null; futures: FutureQuote[] | null; onPain: () => void }) {
  const oi = futuresChange(c, info, futures), lot = c.rows.flatMap(r => [r.call, r.put]).find(v => v)?.lot_size ?? info?.lot, s = h?.standing
  const rows: [string, ReactNode, string][] = [
    ['Futures OI change', oi ? <>{signedPct(oi.change)} <small>{oi.word}, {basis(oi.live)}</small></> : DASH, oi ? `All expiries together, since the close before. Bigger than on ${pct(oi.share, 0)} of the past year’s days.` : 'All expiries together, since the close before'],
    ['ATM strike', strike(c.atm_strike), 'The strike nearest the futures price'],
    ['PCR', num(c.pcr_oi), 'PE open interest divided by CE open interest, for this expiry'],
    ['Lot size', lot ? num(lot, 0) : DASH, 'Shares in one lot'],
    ['ATM IV', <>{pct(c.atm_iv)} {c.atm_iv_change != null && <small><Move v={c.atm_iv_change * 100} d={1} /></small>}</>, 'Volatility priced into the ATM strike, and its change in points since the previous close'],
    ['Max pain', <button className="name" onClick={onPain}>{strike(c.max_pain)}</button>, 'The expiry price at which option buyers together collect the least. Press to see open interest.'],
    ['Profit or loss per 1 point', lot ? rupees(lot) : DASH, 'For one lot of the future'],
    ['IV percentile', s ? num(s.percentile * 100, 0) : DASH, 'Share of the past year’s days with a lower 30-day IV'],
    ['India VIX', <>{num(c.vix)} {c.vix != null && c.vix_prev != null && <small><Move v={c.vix - c.vix_prev} /></small>}</>, 'Expected movement of NIFTY over the next 30 days, as a yearly percentage'],
  ]
  return <dl className="facts three">{rows.map(([k, v, hint]) => <div key={k} title={hint}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
}

function Events({ c, dates, onAll }: { c: Chain; dates: Loaded<CalendarData>; onAll: () => void }) {
  const d = usable(dates)
  const today = new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' })
  if (!d) return <Waiting x={dates} />
  const rows = [
    ...c.expiries.slice(0, 4).map(e => ({ day: e, name: 'Options expiry', detail: '', kind: 'Expiry' })),
    ...d.stocks.filter(s => s.symbol === c.symbol && s.day >= today).map(s => ({ day: s.day, name: s.kind, detail: s.detail, kind: 'Company' })),
    ...d.holidays.filter(x => x.country === 'IN' && x.day >= today).slice(0, 3).map(x => ({ day: x.day, name: x.name, detail: 'NSE and BSE are closed', kind: 'Holiday' })),
    ...d.economy.filter(e => e.impact === 'High' && !e.actual && e.at.slice(0, 10) >= today).slice(0, c.kind === 'index' ? 8 : 3).map(e => ({ day: e.at.slice(0, 10), name: e.name, detail: [{ IN: 'India', US: 'US', CN: 'China' }[e.country], e.period].filter(Boolean).join(', '), kind: 'Economy' })),
  ].sort((a, b) => a.day.localeCompare(b.day))
  return <><ul className="levels">{rows.map((r, i) => <li key={i}><span className="when">{weekday(r.day)}</span><span className="grow">{r.name}{r.detail && <small> {r.detail}</small>}</span><span className="tag">{r.kind}</span></li>)}</ul>
    {c.kind === 'stock' && !rows.some(r => r.kind === 'Company') && <p className="note">No results, dividend or similar date is announced for {c.symbol} yet.</p>}
    <div className="r end"><button className="btn" onClick={onAll}>Open the calendar</button></div></>
}

function Patterns({ c, info }: { c: Chain; info: Loaded<SymbolInfo> }) {
  const p = usable(info)?.patterns
  if (!p) return <Waiting x={info} />
  if (!p.found.length) return <p className="empty">None of the well-known patterns appeared in the last 30 sessions.</p>
  return <><div className="scroll"><table className="plain"><thead><tr><th scope="col">Day</th><th scope="col" className="l">Pattern</th><th scope="col" className="l">Said to point</th><th scope="col">Rose over the next {p.after} days</th></tr></thead>
    <tbody>{p.found.map(f => <tr key={f.day}><th scope="row">{weekday(f.day)}</th><td className="l wrap-cell"><b>{f.name}</b><small> {f.means}</small></td>
      <td className="l"><span className={`tag ${f.side > 0 ? 'up' : f.side < 0 ? 'dn' : ''}`}>{f.side > 0 ? 'Up' : f.side < 0 ? 'Down' : 'Neither way'}</span></td>
      <td>{f.rose == null ? DASH : <>{pct(f.rose, 0)} <small>of {f.times} times</small></>}</td></tr>)}</tbody></table></div>
    <p className="note">From daily candles of the last 30 sessions. The last column is what {c.symbol} really did after the same pattern since {p.since && day(p.since)}. After any day at all it rose {pct(p.usual, 0)} of the time, so a pattern says something only where its figure is well away from that, over many times.</p></>
}

function Futures({ c, futures }: { c: Chain; futures: Loaded<FutureQuote[]> }) {
  const f = usable(futures)
  if (!f) return <Waiting x={futures} />
  return <><div className="scroll"><table className="plain"><thead><tr><th scope="col">Expiry</th><th scope="col">Price</th><th scope="col">Change</th><th scope="col">Above the price now</th><th scope="col">Open interest</th><th scope="col">Lot size</th></tr></thead>
    <tbody>{f.map(x => <tr key={x.expiry}><th scope="row">{day(x.expiry)}</th><td>{num(x.ltp)}</td><td>{x.prev_close ? <Pct v={x.ltp / x.prev_close - 1} d={2} /> : DASH}</td>
      <td>{num(x.ltp - c.spot)} <small>{signedPct(x.ltp / c.spot - 1, 2)}</small></td><td>{compact(x.oi)}</td><td>{num(x.lot_size, 0)}</td></tr>)}</tbody></table></div>
    {!c.live && <p className="note">Closing files are kept for the nearest future only, with the open interest of all expiries. Log in to Kite for every expiry.</p>}</>
}

function Contract({ c, futures }: { c: Chain; futures: FutureQuote[] | null }) {
  const lot = c.rows.flatMap(r => [r.call, r.put]).find(v => v)?.lot_size, i = c.rows.findIndex(r => r.strike === c.atm_strike)
  const gap = c.rows[i + 1] ? c.rows[i + 1].strike - c.atm_strike : null, index = c.kind === 'index'
  const rows: [string, ReactNode][] = [
    ['Exchange', c.symbol === 'SENSEX' ? 'BSE' : 'NSE'], ['Lot size', lot ? `${num(lot, 0)} shares` : DASH], ['Value of one lot now', lot ? rupees(lot * c.spot) : DASH],
    ['Gap between strikes, near the money', gap ? strike(gap) : DASH], ['Smallest price step', '₹0.05'], ['Type', 'European: can only be exercised at expiry'],
    ['Settlement', index ? 'In cash, against the closing value on expiry day' : 'In shares: options in the money at expiry must be delivered or taken'],
    ['Trading hours', '9:15 am to 3:30 pm, Monday to Friday'], ['Option expiries', c.expiries.slice(0, 8).map(shortDay).join(', ') + (c.expiries.length > 8 ? ` and ${c.expiries.length - 8} more` : '')],
    ...(futures && futures.length > 1 ? [['Futures expiries', futures.map(f => shortDay(f.expiry)).join(', ')] as [string, string]] : []),
  ]
  return <ul className="levels details">{rows.map(([k, v]) => <li key={k}><span className="mut">{k}</span><b className="grow">{v}</b></li>)}</ul>
}
