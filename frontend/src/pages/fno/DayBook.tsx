/** The day's orders, stop-loss orders and alerts of the Kite account. Everything here is read; nothing can be placed or changed. */
import { useExplain } from '../../insights/useExplain'
import { NeedsLogin } from './broker'
import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, CHARGE_PARTS, type AlertSide, type BookInstrument, type DayOrder, type KiteAlert, type StopOrder } from './api'
import { clock, DASH, day, num, rupees, shortDay, signedPct, strike } from './format'
import { contractName } from './portfolios'
import { Card, Dialog, Seg } from './ui'

const REFRESH_MS = 10_000
type Tab = 'all' | 'open' | 'done' | 'stops' | 'exits'
const TABS: Record<Tab, string> = { all: 'All orders', open: 'Open', done: 'Executed', stops: 'Stop-loss', exits: 'Conditional exits' }
const STATES: Record<DayOrder['state'], [string, string]> = { done: ['Complete', 'up'], open: ['Open', ''], waiting: ['Waiting for trigger', ''], cancelled: ['Cancelled', ''], rejected: ['Rejected', 'dn'] }
const STOPS: Record<string, string> = { active: 'Active', triggered: 'Triggered', disabled: 'Needs you', expired: 'Expired', cancelled: 'Cancelled by Kite', rejected: 'Rejected', deleted: 'Deleted' }
const KINDS: Record<string, string> = { MARKET: 'Market', LIMIT: 'Limit', SL: 'Stop-loss limit', 'SL-M': 'Stop-loss market' }

/** Reads again while the page is on screen. */
function useKite<T>(on: boolean, ask: (s: AbortSignal) => Promise<T>, key: string) {
  const [got, setGot] = useState<{ v: T; at: string } | null>(null), [error, setError] = useState('')
  useEffect(() => {
    if (!on) return
    const abort = new AbortController()
    let timer = 0
    const load = () => {
      if (document.hidden) { timer = window.setTimeout(load, 2000); return }
      ask(abort.signal).then(v => { setGot({ v, at: new Date().toISOString() }); setError('') }).catch(e => { if (!abort.signal.aborted) setError((e as Error).message) })
        .finally(() => { if (!abort.signal.aborted) timer = window.setTimeout(load, REFRESH_MS) })
    }
    load()
    return () => { abort.abort(); clearTimeout(timer) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [on, key])
  return { got, error }
}

const nameOf = (x: BookInstrument) => (x.right && x.expiry ? `${x.symbol} ${contractName({ right: x.right, strike: x.strike ?? 0, expiry: x.expiry })}` : x.symbol)
const Sided = ({ side }: { side: string }) => <span className={`tag ${side === 'BUY' ? 'up' : 'dn'}`}>{side}</span>
const has = (q: string, ...texts: (string | null)[]) => { const t = texts.join(' ').toLowerCase().replace(/,/g, ''); return q.toLowerCase().replace(/,/g, '').split(/\s+/).every(w => t.includes(w)) }
const finds = (q: string, x: BookInstrument) => has(q, nameOf(x), x.exchange)

function Orders({ rows, empty }: { rows: DayOrder[]; empty: string }) {
  if (!rows.length) return <p className="empty">{empty}</p>
  return <div className="scroll"><table className="plain day-book"><thead><tr><th scope="col" className="l">Time</th><th scope="col" className="l">Instrument</th><th scope="col">LTP</th><th scope="col">Qty</th><th scope="col">Price</th><th scope="col">Status</th></tr></thead>
    <tbody>{rows.map(r => <tr key={r.id} className={r.state === 'cancelled' || r.state === 'rejected' ? 'closed' : undefined}><td className="l">{r.at ? clock(r.at) : DASH}</td>
      <th scope="row" className="l"><Sided side={r.side} /> <span className="tag product">{r.product}</span> {nameOf(r)}{r.message && <small className="why">{r.message}</small>}</th><td>{num(r.last)}</td>
      <td title="Filled and wanted, in shares">{num(r.filled, 0)}/{num(r.quantity, 0)}{r.lot_size && r.quantity % r.lot_size === 0 ? <small> {r.quantity / r.lot_size} {r.quantity === r.lot_size ? 'lot' : 'lots'}</small> : null}</td>
      <td title={KINDS[r.kind] ?? r.kind}>{r.average ? num(r.average) : r.price ? num(r.price) : 'Market'}{r.trigger && r.state !== 'done' ? <small> trigger {num(r.trigger)}</small> : null}</td>
      <td><span className={`tag ${STATES[r.state][1]}`}>{r.state === 'open' && r.filled ? 'Partly filled' : STATES[r.state][0]}</span></td></tr>)}</tbody></table></div>
}

function Stops({ rows }: { rows: StopOrder[] }) {
  if (!rows.length) return <p className="empty">Kite holds no such orders for you.</p>
  return <div className="scroll"><table className="plain day-book"><thead><tr><th scope="col" className="l">Set on</th><th scope="col" className="l">Instrument</th><th scope="col">LTP</th><th scope="col">Triggers at</th><th scope="col" className="l">Then</th><th scope="col">Until</th><th scope="col">Status</th></tr></thead>
    <tbody>{rows.map(r => <tr key={r.id} className={r.status === 'active' ? undefined : 'closed'}><td className="l">{r.at ? shortDay(r.at) : DASH}</td><th scope="row" className="l">{nameOf(r)}</th><td>{num(r.last)}</td>
      <td>{r.triggers.map((t, i) => <div key={i}>{num(t)}{r.last && r.status === 'active' ? <small title="How far the last price is from it"> {signedPct(t / r.last - 1)}</small> : null}</div>)}</td>
      <td className="l">{r.legs.map((l, i) => <div key={i}><Sided side={l.side} /> {num(l.quantity, 0)} at {l.price ? num(l.price) : 'market'}{l.message && <small className="why">{l.message}</small>}</div>)}</td><td>{r.until ? day(r.until) : DASH}</td>
      <td><span className={`tag ${r.status === 'active' ? 'up' : r.status === 'rejected' || r.status === 'disabled' ? 'dn' : ''}`}>{STOPS[r.status] ?? r.status}</span></td></tr>)}</tbody></table></div>
}

const OPS: Record<string, string> = { '>=': 'is at or above', '<=': 'is at or below', '>': 'is above', '<': 'is below', '==': 'is' }
const measure = (s: AlertSide) => `${s.symbol} ${s.of === 'LastTradedPrice' ? 'price' : s.of.replace(/([a-z])([A-Z])/g, '$1 $2').toLowerCase()}`
const condition = (a: KiteAlert) => `${measure(a.left)} ${OPS[a.operator] ?? a.operator} ${a.right ? measure(a.right) : strike(a.value)}`

function Exits({ rows, q }: { rows: KiteAlert[]; q: string }) {
  const [only, setOnly] = useState<'all' | 'on' | 'off'>('all'), [chosen, setChosen] = useState('')
  const shown = rows.filter(a => (only === 'all' || a.enabled === (only === 'on')) && has(q, a.name, a.left.symbol)), a = shown.find(x => x.id === chosen)
  return <div className="exits"><div><Seg label="Which alerts" value={only} onChange={setOnly} options={[{ id: 'all', label: 'Show all' }, { id: 'on', label: 'Enabled' }, { id: 'off', label: 'Disabled' }]} />
    {!shown.length ? <p className="empty">{rows.length ? 'None of your alerts fits.' : 'You have no alerts in Kite.'}</p> : <ul className="picklist exit-list">{shown.map(x => <li key={x.id} className={x.id === chosen ? 'on' : undefined}><button className="grow" aria-pressed={x.id === chosen} onClick={() => setChosen(x.id)}>{x.name}<small>{condition(x)}</small></button>
      <span className="tag">{x.acts ? 'Places orders' : 'Alert only'}</span><span className={`tag ${x.enabled ? 'up' : ''}`}>{x.enabled ? 'Enabled' : 'Disabled'}</span></li>)}</ul>}</div>
    {!a ? <p className="empty">Choose one to see its condition and orders.</p> : <div className="stack exit-one"><h3>{a.name}</h3><p>{a.acts ? 'Kite places the orders below when' : 'Kite tells you when'} <b>{condition(a)}</b>.</p>
      <dl className="facts">{([['Status', a.enabled ? 'Enabled' : 'Disabled'], ['Times it came true', num(a.count, 0)], ['Made on', a.at ? day(a.at) : DASH], ['Last changed', a.changed ? day(a.changed) : DASH]] as [string, ReactNode][]).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      {a.why && <p className="note">Kite’s reason for switching it off: {a.why}</p>}
      {a.legs.length ? <ul className="levels">{a.legs.map((l, i) => <li key={i}><Sided side={l.side} /><span className="tag product">{l.product}</span><span className="grow">{nameOf(l)} <span className="mut">{num(l.quantity, 0)} shares</span></span><b>{l.price ? num(l.price) : 'Market'}</b></li>)}</ul> : <p className="note">It places no orders.</p>}
      <p className="note">Change or remove it in Kite.</p></div>}</div>
}

function Charges({ rows, onClose }: { rows: DayOrder[]; onClose: () => void }) {
  const paid = rows.filter(r => r.parts), others = rows.filter(r => r.filled && !r.parts).length, parts = Object.keys(CHARGE_PARTS) as (keyof typeof CHARGE_PARTS)[], of = (r: DayOrder) => parts.reduce((a, k) => a + r.parts![k], 0)
  return <Dialog title="Charges today" onClose={onClose}>{!paid.length ? <p className="empty">No option or futures order was filled today.</p> : <><dl className="bill">{parts.map(k => <div key={k}><dt>{CHARGE_PARTS[k]}</dt><dd>{rupees(paid.reduce((a, r) => a + r.parts![k], 0), 2)}</dd></div>)}<div className="total"><dt>Total charges</dt><dd>{rupees(paid.reduce((a, r) => a + of(r), 0), 2)}</dd></div></dl>
    <h3>By order</h3><table className="plain"><thead><tr><th scope="col" className="l">Order</th><th scope="col">Charges</th></tr></thead><tbody>{paid.map(r => <tr key={r.id}><th scope="row" className="l"><Sided side={r.side} /> {nameOf(r)}</th><td>{rupees(of(r), 2)}</td></tr>)}</tbody></table></>}
    <p className="note">Worked out for each filled order at today’s rates{others > 0 && `. ${others} filled ${others === 1 ? 'order' : 'orders'} in shares or other markets ${others === 1 ? 'is' : 'are'} not counted`}. Your contract note has the final figure.</p></Dialog>
}

export default function DayBook({ kite, configured }: { kite: boolean; configured: boolean }) {
  const [tab, setTab] = useState<Tab>('all'), [q, setQ] = useState(''), [charges, setCharges] = useState(false)
  const book = useKite(kite, api.dayBook, 'book'), stops = useKite(kite && tab === 'stops', api.stops, 'stops'), alerts = useKite(kite && tab === 'exits', api.alerts, 'alerts')
  const rows = useMemo(() => (book.got?.v.rows ?? []).filter(r => finds(q, r)), [book.got, q])
  useExplain('fno.my.orders', kite && book.got ? {} : null)
  if (!kite) return <main className="full"><Card title="Orders" sub="Today’s orders, stop-loss orders and alerts of your Kite account."><NeedsLogin configured={configured} what="orders" /><p className="note">The app only reads them. It can’t place, change or cancel anything, and it keeps no copy.</p></Card></main>
  const now = tab === 'stops' ? stops : tab === 'exits' ? alerts : book, errors = [...new Set([book.error, now.error].filter(Boolean))], waiting = <p className="empty">{now.error || 'Reading from Kite…'}</p>
  const open = rows.filter(r => r.state === 'open' || r.state === 'waiting'), stopRows = rows.filter(r => r.kind.startsWith('SL'))
  return <main className="full">{errors.length > 0 && <div className="notice bad" role="alert"><span>{errors.join(' ')}</span></div>}
    <Card label="Orders"><div className="r wrap between book-bar"><Seg blue label="Orders" value={tab} onChange={setTab} options={(Object.keys(TABS) as Tab[]).map(id => ({ id, label: TABS[id] }))} />
      <span className="r"><input className="input" type="search" value={q} onChange={e => setQ(e.target.value)} placeholder="Search" aria-label="Search orders" /><button className="btn" disabled={!book.got} onClick={() => setCharges(true)}>Charges</button></span></div>
      {!now.got ? waiting : tab === 'all' ? <Orders rows={rows} empty={q ? 'No order fits.' : 'You have placed no orders today.'} /> : tab === 'open' ? <Orders rows={open} empty={q ? 'No order fits.' : 'No order is waiting.'} /> : tab === 'done' ? <Orders rows={rows.filter(r => r.filled > 0)} empty={q ? 'No order fits.' : 'Nothing was filled today.'} />
        : tab === 'stops' ? <><h3 className="sub-head">Held by Kite until a price is reached (GTT)</h3><Stops rows={(stops.got?.v ?? []).filter(r => finds(q, r))} /><h3 className="sub-head">Stop-loss orders placed today</h3><Orders rows={stopRows} empty="None today." /></>
        : <Exits rows={alerts.got?.v ?? []} q={q} />}</Card>
    <p className="note foot">Read from Kite{now.got && ` at ${clock(now.got.at)}`}. Kite gives today’s orders only, and nothing is kept on this computer. To place, change or cancel one, use Kite. This app can’t.</p>
    {charges && book.got && <Charges rows={book.got.v.rows} onClose={() => setCharges(false)} />}</main>
}
