/** Draft portfolios: pretend trades grouped into strategies, and strategies into portfolios. */
import { useExplain } from '../../insights/useExplain'
import { useEffect, useMemo, useState, type ReactNode } from 'react'
import AddOrders from './AddOrders'
import { api, type Chain, type DraftOrder, type Payoff, type Portfolio, type Position, type StrategyDraft, type Underlier, type Underlying, type Values } from './api'
import { asLots, contractKey, contractName, copyOf, editPortfolio, editStrategy, isOpen, legsFromPositions, makePortfolio, makeStrategy, nearestIv, newId, sum, type Drafts, type Sum } from './portfolios'
import { clock, DASH, day, exposure, num, rupees, shortDay, signedPct, signedRupees } from './format'
import { icons } from './icons'
import { Levels } from './side'
import { Above, AskName, Card, Confirm, Dialog, Menu, Pct, Seg } from './ui'

const NONE: Position[] = []
const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`
export const Money = ({ v }: { v: number | null }) => {
  const r = v == null ? null : Math.round(v)
  return <span className={!r ? undefined : r > 0 ? 'up' : 'dn'}>{r == null ? DASH : signedRupees(r)}</span>
}
export const Trio = ({ s }: { s: Sum }) => <dl className="trio">{([['Total P&L', s.total], ['Unbooked', s.unbooked], ['Booked', s.booked]] as const).map(([k, v]) => <div key={k}><dt>{k}</dt><dd><Money v={v} /></dd></div>)}</dl>

/** Everything starts ticked, so only what was unticked is remembered. */
export function useTicks() {
  const [off, setOff] = useState<ReadonlySet<string>>(new Set())
  const set = (ids: string[], on: boolean) => setOff(o => { const n = new Set(o); ids.forEach(i => (on ? n.delete(i) : n.add(i))); return n })
  return { on: (id: string) => !off.has(id), set }
}
export type Ticks = ReturnType<typeof useTicks>
export function Tick({ ids, ticks, label }: { ids: string[]; ticks: Ticks; label: string }) {
  const n = ids.filter(ticks.on).length
  return <input type="checkbox" aria-label={label} checked={ids.length > 0 && n === ids.length} disabled={!ids.length} ref={el => { if (el) el.indeterminate = n > 0 && n < ids.length }} onChange={e => ticks.set(ids, e.target.checked)} />
}
const tickId = (s: StrategyDraft, r: Position) => `${s.id}|${r.key}`

export function useStored(key: string, first: boolean) {
  const [v, setV] = useState(() => (localStorage.getItem('fno:' + key) ?? String(first)) === 'true')
  return [v, (next: boolean) => { localStorage.setItem('fno:' + key, String(next)); setV(next) }] as const
}

/** Break-even and limits for the ticked open positions, after charges like everywhere else in the app unless told otherwise. */
export function useFacts(symbol: string, u: Underlier | undefined, rows: Position[], more?: { charged: boolean; booked: number }) {
  const [state, setState] = useState<{ body: string; r?: Payoff; error?: string }>({ body: '' })
  const body = u && rows.length ? JSON.stringify({ symbol, spot: u.spot, now: u.captured_at, atm_iv: nearestIv(u), forwards: u.forwards, ...more,
    legs: legsFromPositions(rows).map(l => ({ ...l, lots: 1, lot_size: l.lots * l.lot_size })) }) : ''
  useEffect(() => {
    if (!body) return
    const abort = new AbortController()
    api.payoff(JSON.parse(body), abort.signal).then(r => setState({ body, r })).catch(e => { if (!abort.signal.aborted) setState({ body, error: e.message }) })
    return () => abort.abort()
  }, [body])
  return body ? state : { body: '' }
}

export function Info({ symbol, onClose }: { symbol: string; onClose: () => void }) {
  const [c, setC] = useState<Chain | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    const abort = new AbortController()
    api.expiries(symbol, abort.signal).then(e => api.chain(symbol, e[0], abort.signal)).then(setC).catch(e => { if (!abort.signal.aborted) setError(e.message) })
    return () => abort.abort()
  }, [symbol])
  const lot = c?.rows.map(r => r.call ?? r.put).find(Boolean)?.lot_size
  return <Dialog title={symbol} onClose={onClose}>{!c ? <p className="empty">{error || 'Loading…'}</p> : <>
    <dl className="facts">{([['Lot size', num(lot, 0)], ['Next expiry', day(c.expiry)], ['Volatility at the money', c.atm_iv == null ? DASH : `${num(c.atm_iv * 100, 1)}%`], ['PCR by OI', num(c.pcr_oi)]] as const).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
    <Levels c={c} /></>}</Dialog>
}

const forInput = (iso: string) => { const d = new Date(iso); return new Date(d.getTime() - d.getTimezoneOffset() * 60_000).toISOString().slice(0, 16) }

function EditOrders({ orders, onSave, onClose }: { orders: DraftOrder[]; onSave: (kept: DraftOrder[]) => void; onClose: () => void }) {
  const [rows, setRows] = useState(orders)
  const edit = (id: string, change: Partial<DraftOrder>) => setRows(rows.map(o => (o.id === id ? { ...o, ...change } : o)))
  const valid = rows.every(o => Number.isInteger(o.lots) && o.lots >= 1 && o.price >= 0)
  return <Dialog wide title="Edit orders" onClose={onClose} foot={<><span className="grow" /><button className="btn" onClick={onClose}>Cancel</button><button className="btn dark" disabled={!valid} onClick={() => onSave(rows)}>Save</button></>}>
    <ul className="legs editor">{rows.map(o => {
      const name = `${o.symbol} ${contractName(o)}`
      return <li key={o.id}><button className={`side ${o.side === 'SELL' ? 'sell' : ''}`} onClick={() => edit(o.id, { side: o.side === 'BUY' ? 'SELL' : 'BUY' })} aria-label={`${o.side === 'BUY' ? 'Buy' : 'Sell'} ${name}. Switch side`}>{o.side === 'BUY' ? 'Buy' : 'Sell'}</button>
        <span><b>{name}</b><small>lot of {o.lot_size}</small></span>
        <label>Lots<input type="number" min={1} step={1} value={Number.isNaN(o.lots) ? '' : o.lots} onChange={e => edit(o.id, { lots: e.target.valueAsNumber })} /></label>
        <label>Price ₹<input type="number" min={0} step={0.05} value={Number.isNaN(o.price) ? '' : o.price} onChange={e => edit(o.id, { price: e.target.valueAsNumber })} /></label>
        <label className="when"><input type="datetime-local" aria-label={`When ${name} was placed`} min="2024-11-01T00:00" defaultValue={forInput(o.at)} onChange={e => { if (e.target.value) edit(o.id, { at: new Date(e.target.value).toISOString() }) }} /></label>
        <button className="x" onClick={() => setRows(rows.filter(x => x.id !== o.id))} aria-label={`Remove this ${name} order`}>×</button></li>
    })}</ul>
    {!rows.length && <p className="empty">Saving will delete every order that was here.</p>}
    {!valid && <p className="error" role="alert">Lots must be a whole number of at least 1, and prices cannot be negative.</p>}
  </Dialog>
}

function ExitOrders({ rows, onExit, onClose }: { rows: Position[]; onExit: (o: DraftOrder[]) => void; onClose: () => void }) {
  const [exits, setExits] = useState(() => rows.map(r => ({ r, ...asLots(Math.abs(r.qty), r.lot_size), price: Math.round((r.price ?? NaN) * 100) / 100 })).map(x => ({ ...x, most: x.lots })))
  const edit = (i: number, change: { lots?: number; price?: number }) => setExits(exits.map((x, j) => (j === i ? { ...x, ...change } : x)))
  const valid = exits.every(x => Number.isInteger(x.lots) && x.lots >= 0 && x.lots <= x.most && x.price >= 0) && exits.some(x => x.lots > 0)
  const booked = exits.reduce((a, x) => a + (x.price - x.r.avg!) * x.lots * x.lot_size * Math.sign(x.r.qty), 0)
  const now = new Date().toISOString()
  return <Dialog wide title="Exit positions" onClose={onClose} foot={<><span className="grow mut">{valid && <>Books <Money v={booked} /> before charges</>}</span><button className="btn" onClick={onClose}>Cancel</button>
    <button className="btn dark" disabled={!valid} onClick={() => onExit(exits.filter(x => x.lots).map(({ r, lots, lot_size, price }) => ({ id: newId(), symbol: r.symbol, right: r.right, strike: r.strike, expiry: r.expiry, side: r.qty > 0 ? 'SELL' : 'BUY', lots, lot_size, price, at: r.expired ? `${r.expiry}T15:30:00+05:30` : now })))}>Exit</button></>}>
    <p className="note">This closes the draft only. Nothing is sent to your broker. Set lots to 0 to keep a position.</p>
    <ul className="legs editor">{exits.map((x, i) => <li key={x.r.key}><span className={`side ${x.r.qty > 0 ? 'sell' : ''}`}>{x.r.qty > 0 ? 'Sell' : 'Buy'}</span>
      <span><b>{x.r.symbol} {contractName(x.r)}</b><small>{x.r.note ?? `${plural(x.most, 'lot')} of ${x.lot_size} open`}</small></span>
      <label>Lots<input type="number" min={0} max={x.most} step={1} value={Number.isNaN(x.lots) ? '' : x.lots} onChange={e => edit(i, { lots: e.target.valueAsNumber })} /></label>
      <label>Price ₹<input type="number" min={0} step={0.05} value={Number.isNaN(x.price) ? '' : x.price} onChange={e => edit(i, { price: e.target.valueAsNumber })} /></label></li>)}</ul>
  </Dialog>
}

/** A list to copy into the broker's own app. With `exit`, the trades that would close the positions. */
export function OrderList({ rows, onClose, exit }: { rows: Position[]; onClose: () => void; exit?: boolean }) {
  const [copied, setCopied] = useState('')
  const text = rows.map(r => ({ ...r, qty: exit ? -r.qty : r.qty })).sort((a, b) => (exit ? +(b.qty > 0) - +(a.qty > 0) : 0)).map(r => `${r.qty > 0 ? 'BUY' : 'SELL'} ${Math.abs(r.qty)} ${r.symbol} ${contractName(r)}, now ${num(r.price)}`).join('\n')
  return <Dialog title={exit ? 'Close these yourself' : 'Place these yourself'} onClose={onClose} foot={<><span className="grow mut" role="status">{copied}</span>
    <button className="btn dark" onClick={() => navigator.clipboard.writeText(text).then(() => setCopied('Copied'), () => setCopied('Copying was blocked. Select the text instead.'))}>Copy list</button></>}>
    <p className="note">This app can’t place orders. Enter these in Kite, buying first where you have both sides{exit ? ', so that no sold option is left without its hedge' : ', because that usually lowers the margin needed'}.</p>
    <pre className="list">{text}</pre></Dialog>
}

interface CardProps {
  s: StrategyDraft; rows: Position[]; values: Values | null; ticks: Ticks; net: boolean; closed: boolean
  edit: (f: (s: StrategyDraft) => StrategyDraft) => void; remove: () => void; adding: () => void
  onBuilder: (symbol: string, rows: Position[], u: Underlier | undefined) => void; onSymbol: (symbol: string) => void
}
type Open = { kind: 'rename' | 'remove' | 'notes' | 'list' } | { kind: 'exit' | 'drop'; rows: Position[] } | { kind: 'edit'; orders: DraftOrder[] } | { kind: 'info'; symbol: string }

function StrategyCard({ s, rows, values, ticks, net, closed, edit, remove, adding, onBuilder, onSymbol }: CardProps) {
  const [small, setSmall] = useState(false)
  const [tab, setTab] = useState<'net' | 'book'>('net')
  const [only, setOnly] = useState<Record<string, string>>({})
  const [open, setOpen] = useState<Open | null>(null)
  const [greeks, setGreeks] = useState(false)
  const close = () => setOpen(null)
  const ticked = rows.filter(r => ticks.on(tickId(s, r)))
  const all = sum(ticked, net)
  const seen = (r: Position) => (closed || r.qty !== 0) && (!only[r.symbol] || only[r.symbol] === r.expiry)
  const chosen = ticked.filter(seen)
  const live = chosen.filter(isOpen), held = chosen.filter(r => r.qty)
  const symbols = [...new Set(rows.map(r => r.symbol))]
  const keys = (list: Position[]) => new Set(list.map(r => r.key))
  const ordersOf = (list: Position[]) => { const k = keys(list); return s.orders.filter(o => k.has(contractKey(o))) }
  const g = sum(live, false)
  const act = (icon: ReactNode, label: string, go: () => void, off = false) => <button className="act" disabled={off} onClick={go}>{icon}{label}</button>
  const sorted = [...s.orders].sort((a, b) => Date.parse(b.at) - Date.parse(a.at))

  return <section className="card strat" id={`strategy-${s.id}`} aria-label={s.name}>
    <header><div><h2 className="r">{s.name}<button className="x" aria-label={`Rename ${s.name}`} onClick={() => setOpen({ kind: 'rename' })}>{icons.edit}</button><button className="x" aria-label={`Delete ${s.name}`} onClick={() => setOpen({ kind: 'remove' })}>{icons.trash}</button></h2>
      <p className="note">{ticked.length} of {plural(rows.length, 'position')}{all.missing > 0 && `, ${all.missing} without a price`}</p></div>
      <Trio s={all} />
      <div className="r"><button className="btn" onClick={() => setOpen({ kind: 'notes' })} title={s.notes || undefined}>{icons.note}Notes{s.notes && <i className="dot" style={{ background: 'var(--blue)' }} />}</button>
        <button className="btn" aria-expanded={!small} onClick={() => setSmall(!small)}>{small ? 'Show more' : 'Show less'}</button></div></header>
    {!small && <>
      <Seg blue label="View" value={tab} onChange={setTab} options={[{ id: 'net', label: 'Net positions' }, { id: 'book', label: 'Orderbook' }]} />
      <div className="strat-body"><div>
        {!s.orders.length ? <p className="empty">No orders yet. Press Add orders to pick strikes from the option chain.</p>
          : tab === 'book' ? <div className="scroll"><table className="plain"><thead><tr><th scope="col">Instrument</th><th scope="col">Placed</th><th scope="col">Lots</th><th scope="col">Qty</th><th scope="col">Price</th><th scope="col">Value</th><th /></tr></thead>
            <tbody>{sorted.map(o => <tr key={o.id}><th scope="row"><span className={`tag ${o.side === 'BUY' ? 'buy' : 'sell'}`}>{o.side === 'BUY' ? 'B' : 'S'}</span> {o.symbol} {contractName(o)}</th><td>{shortDay(o.at)}, {clock(o.at)}</td><td>{o.lots}</td><td>{num(o.lots * o.lot_size, 0)}</td><td>{num(o.price)}</td><td>{rupees(o.price * o.lots * o.lot_size)}</td>
              <td><Menu label={`Options for this ${contractName(o)} order`} items={[{ label: 'Edit', go: () => setOpen({ kind: 'edit', orders: [o] }) }, { label: 'Delete', bad: true, go: () => edit(x => ({ ...x, orders: x.orders.filter(y => y.id !== o.id) })) }]} /></td></tr>)}</tbody></table></div>
          : !values || !rows.length ? <p className="empty">Reading prices…</p>
          : symbols.map(symbol => <Section key={symbol} symbol={symbol} u={values.underlyings[symbol]} s={s} ticks={ticks} net={net} all={rows.filter(r => r.symbol === symbol)} shown={rows.filter(r => r.symbol === symbol && seen(r))} live={live.filter(r => r.symbol === symbol)}
            only={only[symbol] ?? 'all'} setOnly={e => setOnly({ ...only, [symbol]: e === 'all' ? '' : e })} onSymbol={() => onSymbol(symbol)} onInfo={() => setOpen({ kind: 'info', symbol })}
            menu={r => [...(r.qty ? [{ label: 'Exit', go: () => setOpen({ kind: 'exit', rows: [r] }) }] : []), { label: 'Edit orders', go: () => setOpen({ kind: 'edit', orders: ordersOf([r]) }) }, { label: 'Delete', bad: true, go: () => setOpen({ kind: 'drop', rows: [r] }) }]} />)}
      </div><div className="acts">
        {(symbols.length ? symbols : ['']).map(x => { const mine = live.filter(r => r.symbol === x); return <div key={x}>{act(icons.strategy, symbols.length > 1 ? `Open ${x} in builder` : 'Open in builder', () => onBuilder(x, mine, values?.underlyings[x]), !mine.length)}</div> })}
        {act(icons.plus, 'Add orders', adding)}
        {act(icons.exit, `Exit positions (${held.length})`, () => setOpen({ kind: 'exit', rows: held }), !held.length)}
        {act(icons.edit, `Edit (${chosen.length})`, () => setOpen({ kind: 'edit', orders: ordersOf(chosen) }), !chosen.length)}
        {act(icons.trash, `Delete (${chosen.length})`, () => setOpen({ kind: 'drop', rows: chosen }), !chosen.length)}
        {act(icons.list, `List for broker (${live.length})`, () => setOpen({ kind: 'list' }), !live.length)}
        <button className="act" aria-expanded={greeks} onClick={() => setGreeks(!greeks)}>Greeks <span className="grow" />{greeks ? '▴' : '▾'}</button>
        {greeks && <ul className="levels">{([['Delta', g.delta, 'Change in value if the price rises 1 point'], ['Gamma', g.gamma, 'Change in delta if the price rises 1 point'], ['Theta', g.theta, 'Change in value as one day passes'], ['Vega', g.vega, 'Change in value if volatility rises 1 point']] as const).map(([k, v, hint]) => <li key={k} title={hint}><span className="grow mut">{k}</span><b>{live.length ? exposure(v) : DASH}</b></li>)}</ul>}
      </div></div></>}

    {open?.kind === 'rename' && <AskName title="Rename strategy" initial={s.name} action="Rename" onClose={close} onSave={name => { edit(x => ({ ...x, name })); close() }} />}
    {open?.kind === 'remove' && <Confirm title={`Delete ${s.name}?`} action="Delete strategy" onClose={close} onYes={remove}>This removes its {plural(s.orders.length, 'order')} and notes for good.</Confirm>}
    {open?.kind === 'notes' && <Notes s={s} onClose={close} onSave={notes => { edit(x => ({ ...x, notes })); close() }} />}
    {open?.kind === 'list' && <OrderList rows={live} onClose={close} />}
    {open?.kind === 'info' && <Info symbol={open.symbol} onClose={close} />}
    {open?.kind === 'exit' && <ExitOrders rows={open.rows} onClose={close} onExit={o => { edit(x => ({ ...x, orders: [...x.orders, ...o] })); close() }} />}
    {open?.kind === 'drop' && <Confirm title={`Delete ${plural(open.rows.length, 'position')}?`} action="Delete" onClose={close} onYes={() => { const k = keys(open.rows); edit(x => ({ ...x, orders: x.orders.filter(o => !k.has(contractKey(o))) })); close() }}>
      This removes every order behind {open.rows.map(r => `${r.symbol} ${contractName(r)}`).join(', ')}, with any booked P&L. To close a position and keep its result, use Exit.</Confirm>}
    {open?.kind === 'edit' && <EditOrders orders={open.orders} onClose={close} onSave={kept => { const was = new Set(open.orders.map(o => o.id)); edit(x => ({ ...x, orders: [...x.orders.filter(o => !was.has(o.id)), ...kept] })); close() }} />}
  </section>
}

function Notes({ s, onSave, onClose }: { s: StrategyDraft; onSave: (n: string) => void; onClose: () => void }) {
  const [text, setText] = useState(s.notes)
  return <Dialog title={`Notes on ${s.name}`} onClose={onClose} foot={<><span className="grow" /><button className="btn" onClick={onClose}>Cancel</button><button className="btn dark" onClick={() => onSave(text)}>Save</button></>}>
    <textarea className="input area" maxLength={10000} rows={8} value={text} onChange={e => setText(e.target.value)} placeholder="Why you took this trade, and when you would exit" aria-label="Notes" /></Dialog>
}

function Section({ symbol, u, s, ticks, net, all, shown, live, only, setOnly, onSymbol, onInfo, menu }: {
  symbol: string; u: Underlier | undefined; s: StrategyDraft; ticks: Ticks; net: boolean; all: Position[]; shown: Position[]; live: Position[]
  only: string; setOnly: (e: string) => void; onSymbol: () => void; onInfo: () => void; menu: (r: Position) => { label: string; go: () => void; bad?: boolean }[]
}) {
  const facts = useFacts(symbol, u, live)
  const r = facts.r
  const limit = (v: number | null | undefined) => (!r ? DASH : v == null ? 'Unlimited' : signedRupees(Math.round(v)))
  const expiries = [...new Set(all.map(x => x.expiry))].sort()
  return <div className="under"><div className="r wrap"><span>{symbol}</span><b>{num(u?.spot)}</b>{u?.prev_close && <Pct v={u.spot / u.prev_close - 1} d={2} />}
    <button className="btn mini" onClick={onSymbol} title={`Open ${symbol} on the Overview page`} aria-label={`Open ${symbol} on the Overview page`}>{icons.chart}</button><button className="btn mini" onClick={onInfo}>Info</button><span className="grow" />
    <Seg blue label={`${symbol} expiry`} value={only} onChange={setOnly} options={[{ id: 'all', label: 'Show all' }, ...expiries.map(id => ({ id, label: shortDay(id) }))]} /></div>
    <p className="under-facts"><span title="After charges, for the ticked open positions">Break-even <b>{r ? r.breakevens.length ? r.breakevens.map(b => `${num(b, 0)} (${signedPct(b / u!.spot - 1)})`).join(', ') : 'None' : DASH}</b></span><span>Max profit <b>{limit(r?.max_profit)}</b></span><span>Max loss <b>{limit(r?.max_loss)}</b></span></p>
    {facts.error && <p className="error">{facts.error}</p>}
    <div className="scroll"><table className="plain"><thead><tr><th scope="col" className="r"><Tick ids={shown.map(x => tickId(s, x))} ticks={ticks} label={`All ${symbol} positions`} />Instrument</th><th scope="col">Qty</th><th scope="col">Avg</th><th scope="col" title="Middle of bid and ask, or the last trade">Price</th><th scope="col">Total P&L</th><th scope="col">Unbooked</th><th scope="col">Booked</th><th /></tr></thead>
      <tbody>{shown.map(x => { const m = sum([x], net); return <tr key={x.key} className={ticks.on(tickId(s, x)) ? undefined : 'off'}>
        <th scope="row"><span className="r"><Tick ids={[tickId(s, x)]} ticks={ticks} label={contractName(x)} />{x.qty ? <span className={`tag ${x.qty > 0 ? 'buy' : 'sell'}`} title={x.qty > 0 ? 'Bought' : 'Sold'}>{x.qty > 0 ? 'B' : 'S'}</span> : <span className="tag">Closed</span>}{contractName(x)}{x.expired && <span className="tag" title={x.note ?? undefined}>Expired</span>}</span></th>
        <td>{num(x.qty, 0)}</td><td>{num(x.avg)}</td><td title={x.note ?? undefined}>{num(x.price)}{x.note && !x.expired && ' *'}</td><td><Money v={m.total} /></td><td><Money v={m.unbooked} /></td><td><Money v={m.booked} /></td><td><Menu label={`Options for ${contractName(x)}`} items={menu(x)} /></td></tr> })}</tbody></table></div>
    {!shown.length && <p className="empty">Only closed positions here. Turn on “Show closed positions” to see them.</p>}
  </div>
}

type Sort = 'updated' | 'created' | 'name' | 'best' | 'worst'
const SORTS: Record<Sort, string> = { updated: 'Recently updated', created: 'Recently created', name: 'Name', best: 'Highest P&L', worst: 'Lowest P&L' }

export default function DraftsPage({ d, folder, onFolder, names, symbol, notice, onBuilder, onSymbol }: {
  d: Drafts; folder: string; onFolder: (id: string) => void; names: Underlying[]; symbol: string; notice: ReactNode
  onBuilder: (symbol: string, rows: Position[], u: Underlier | undefined) => void; onSymbol: (symbol: string) => void
}) {
  const { doc, values, change } = d
  const ticks = useTicks()
  const [net, setNet] = useStored('drafts-after-charges', false)
  const [closed, setClosed] = useStored('drafts-show-closed', true)
  const [grid, setGrid] = useStored('drafts-grid', false)
  const [sort, setSort] = useState<Sort>('updated')
  const [ask, setAsk] = useState<{ kind: 'new' | 'delete' } | { kind: 'rename' | 'remove'; p: Portfolio } | null>(null)
  const [adding, setAdding] = useState('')
  const close = () => setAsk(null)
  const p = doc?.portfolios.find(x => x.id === folder)
  const rowsOf = (s: StrategyDraft) => values?.positions[s.id] ?? NONE
  const worth = useMemo(() => new Map(doc?.portfolios.map(x => [x.id, sum(x.strategies.flatMap(s => values?.positions[s.id] ?? NONE), net)])), [doc, values, net])

  const left = !doc ? [] : p ? p.strategies.flatMap(s => rowsOf(s).map(r => tickId(s, r)).filter(id => !ticks.on(s.id) || !ticks.on(id))) : doc.portfolios.map(x => x.id).filter(id => !ticks.on(id))
  useExplain('fno.my.drafts', doc?.portfolios.length && values ? { portfolio: p?.id ?? null, off: left.sort(), net } : null)

  if (!doc) return <main><Card><p className="empty">{d.error || 'Opening your drafts…'}</p></Card></main>
  const problems = [...(d.error ? [d.error] : []), ...(values?.errors ?? [])]
  const head = <>{notice}{problems.length > 0 && <div className="notice bad" role="alert"><span>{problems.join(' ')}</span>{d.error && <button className="btn" onClick={d.clearError}>Dismiss</button>}</div>}</>
  const foot = <p className="note foot">Drafts are pretend trades, saved only on this computer. This app can’t place orders. Not investment advice.</p>
  const charges = <label className="check"><input type="checkbox" role="switch" checked={net} onChange={e => setNet(e.target.checked)} />Take off charges paid so far</label>

  if (!p) {
    const list = [...doc.portfolios].sort((a, b) => sort === 'name' ? a.name.localeCompare(b.name) : sort === 'updated' ? Date.parse(b.updated) - Date.parse(a.updated) : sort === 'created' ? Date.parse(b.created) - Date.parse(a.created)
      : ((worth.get(b.id)?.total ?? 0) - (worth.get(a.id)?.total ?? 0)) * (sort === 'best' ? 1 : -1))
    const picked = list.filter(x => ticks.on(x.id))
    const total = sum(picked.flatMap(x => x.strategies.flatMap(rowsOf)), net)
    const ids = list.map(x => x.id)
    const menu = (x: Portfolio) => <Menu label={`Options for ${x.name}`} items={[{ label: 'Rename', go: () => setAsk({ kind: 'rename', p: x }) }, { label: 'Duplicate', go: () => change(all => [copyOf(x), ...all]) }, { label: 'Delete', bad: true, go: () => setAsk({ kind: 'remove', p: x }) }]} />
    const none = sum(NONE, false)
    return <><main>{head}
      <Card title="Draft portfolios" sub="Try trades without money, and follow what they would have made." right={list.length > 0 && <>
        <Seg blue label="Layout" value={grid ? 'grid' : 'list'} onChange={v => setGrid(v === 'grid')} options={[{ id: 'list', label: 'List' }, { id: 'grid', label: 'Grid' }]} />
        <button className="btn" disabled={!picked.length} onClick={() => setAsk({ kind: 'delete' })}>Delete ({picked.length})</button><button className="btn dark" onClick={() => setAsk({ kind: 'new' })}>New portfolio</button></>}>
        {!list.length ? <div className="empty"><p>No drafts yet. A portfolio holds strategies, and a strategy holds the orders you want to follow.</p><button className="btn dark" style={{ marginTop: 14 }} onClick={() => setAsk({ kind: 'new' })}>New portfolio</button></div> : <>
          <label className="r note" style={{ marginBottom: 12 }}>Sort by <select className="input" value={sort} onChange={e => setSort(e.target.value as Sort)}>{Object.entries(SORTS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
          {grid ? <div className="tiles">{list.map(x => <div key={x.id} className="tile"><div className="r"><Tick ids={[x.id]} ticks={ticks} label={`Count ${x.name}`} /><button className="grow name" onClick={() => onFolder(x.id)}>{x.name}</button>{menu(x)}</div><Trio s={worth.get(x.id) ?? none} /><small>{plural(x.strategies.length, 'strategy', 'strategies')}, updated {shortDay(x.updated)}</small></div>)}</div>
            : <div className="scroll"><table className="plain"><thead><tr><th scope="col" className="r"><Tick ids={ids} ticks={ticks} label="All portfolios" />Portfolio</th><th scope="col">Total P&L</th><th scope="col">Unbooked</th><th scope="col">Booked</th><th scope="col">Strategies</th><th scope="col">Updated</th><th /></tr></thead>
              <tbody>{list.map(x => { const w = worth.get(x.id) ?? none; return <tr key={x.id} className={ticks.on(x.id) ? undefined : 'off'}><th scope="row"><span className="r"><Tick ids={[x.id]} ticks={ticks} label={`Count ${x.name}`} /><button className="name" onClick={() => onFolder(x.id)}>{x.name}</button></span></th>
                <td><Money v={w.total} /></td><td><Money v={w.unbooked} /></td><td><Money v={w.booked} /></td><td>{x.strategies.length}</td><td className="mut">{shortDay(x.updated)}</td><td>{menu(x)}</td></tr> })}</tbody></table></div>}</>}
      </Card>{foot}</main>
      <aside><Card title={`${picked.length} of ${plural(list.length, 'portfolio')}`} sub="Totals of the ticked ones"><Trio s={total} />{charges}</Card></aside>
      {ask?.kind === 'new' && <AskName title="New portfolio" initial="" action="Create" onClose={close} onSave={name => { const n = makePortfolio(name); change(all => [n, ...all]); close(); onFolder(n.id) }} />}
      {ask?.kind === 'rename' && <AskName title="Rename portfolio" initial={ask.p.name} action="Rename" onClose={close} onSave={name => { change(editPortfolio(ask.p.id, x => ({ ...x, name }))); close() }} />}
      {(ask?.kind === 'delete' || ask?.kind === 'remove') && (() => { const gone = ask.kind === 'remove' ? [ask.p] : picked
        return <Confirm title={`Delete ${plural(gone.length, 'portfolio')}?`} action={`Delete ${plural(gone.length, 'portfolio')}`} onClose={close} onYes={() => { change(all => all.filter(x => !gone.some(y => y.id === x.id))); close() }}>This removes {gone.map(x => x.name).join(', ')} with every strategy, order and note inside, for good.</Confirm> })()}
    </>
  }

  const on = p.strategies.filter(s => ticks.on(s.id))
  const counted = on.flatMap(s => rowsOf(s).filter(r => ticks.on(tickId(s, r))))
  const total = sum(counted, net), decay = sum(counted.filter(isOpen), false).theta
  const target = p.strategies.find(s => s.id === adding)
  return <><main>{head}
    <Above><div className="r wrap"><button className="btn card-btn" onClick={() => onFolder('')}>← Portfolios</button>
      <select className="input pick" aria-label="Portfolio" value={p.id} onChange={e => onFolder(e.target.value)}>{doc.portfolios.map(x => <option key={x.id} value={x.id}>{x.name}</option>)}</select><span className="grow" />
      <button className="btn dark" onClick={() => setAsk({ kind: 'new' })}>New strategy</button></div></Above>
    {!p.strategies.length && <Card><p className="empty">This portfolio is empty. Create a strategy here, or build one on the Strategy page and press Save as draft.</p></Card>}
    {p.strategies.map(s => <StrategyCard key={s.id} s={s} rows={rowsOf(s)} values={values} ticks={ticks} net={net} closed={closed} edit={f => change(editStrategy(p.id, s.id, f))} remove={() => change(editPortfolio(p.id, x => ({ ...x, strategies: x.strategies.filter(y => y.id !== s.id) })))}
      adding={() => setAdding(s.id)} onBuilder={onBuilder} onSymbol={onSymbol} />)}{foot}</main>
    <aside><Card title={`${on.length} of ${plural(p.strategies.length, 'strategy', 'strategies')}`} sub="Totals of the ticked ones"><Trio s={total} />
      <ul className="levels"><li title="What the open positions gain or lose as one day passes, if nothing else changes"><span className="grow mut">Decay per day</span><b><Money v={counted.some(isOpen) ? decay : null} /></b></li></ul>
      <label className="check"><input type="checkbox" role="switch" checked={closed} onChange={e => setClosed(e.target.checked)} />Show closed positions</label>{charges}</Card>
      <Card title="Strategies" right={<label className="r note">All<Tick ids={p.strategies.map(s => s.id)} ticks={ticks} label="All strategies" /></label>}>
        <ul className="picklist">{p.strategies.map(s => { const rows = rowsOf(s), n = rows.filter(r => ticks.on(tickId(s, r))); return <li key={s.id}><Tick ids={[s.id]} ticks={ticks} label={`Count ${s.name}`} />
          <button className="grow" onClick={() => document.getElementById(`strategy-${s.id}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' })}>{s.name}<small>{n.length} of {plural(rows.length, 'position')}</small></button><b><Money v={sum(n, net).total} /></b></li> })}</ul></Card></aside>
    {ask?.kind === 'new' && <AskName title="New strategy" initial="" action="Create" onClose={close} onSave={name => { const s = makeStrategy(name); change(editPortfolio(p.id, x => ({ ...x, strategies: [...x.strategies, s] }))); close(); setAdding(s.id) }} />}
    {target && <AddOrders start={target.orders[target.orders.length - 1]?.symbol ?? symbol} names={names} title={`Add orders to ${target.name}`} onClose={() => setAdding('')} onAdd={o => { change(editStrategy(p.id, target.id, s => ({ ...s, orders: [...s.orders, ...o] }))); setAdding('') }} />}
  </>
}
