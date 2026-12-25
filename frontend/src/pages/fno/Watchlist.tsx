/** Ten lists of names, contracts and strategies with their prices, and a chart of the chosen one. */
import { useExplain } from '../../insights/useExplain'
import { useEffect, useMemo, useState, type DragEvent, type KeyboardEvent } from 'react'
import AddOrders from './AddOrders'
import { again, api, type DeskDoc, type DraftOrder, type Leg, type PastPrices, type Portfolio, type Underlying, type WatchAbout, type WatchItem, type WatchLeg, type WatchPrices } from './api'
import { pastFrom } from './broker'
import { useLoad } from './ChainInfo'
import { LineChart } from './charts'
import { type Desk, type Place } from './desk'
import { clock, compact, DASH, day, num, pct, shortDay, signed, signedPct, strike, tone } from './format'
import { icons } from './icons'
import { contractName, newId, type Held } from './portfolios'
import { Search } from './Search'
import { SymbolChart } from './SymbolChart'
import { AskName, Card, Confirm, Dialog, Menu, Seg } from './ui'

const REFRESH_MS = 5000
type Sort = 'own' | 'name' | 'up' | 'down'
const SORTS: Record<Sort, string> = { own: 'My order', name: 'Name', up: 'Change, highest first', down: 'Change, lowest first' }
const LINKS: [Place, string, keyof typeof icons][] = [['chain', 'Option chain', 'chain'], ['oi', 'Open interest', 'oi'], ['livecharts', 'Live charts', 'volatility'], ['stockdata', 'Stock data', 'stockdata'], ['ivchart', 'IV chart', 'ivchart'], ['overview', 'Price chart', 'chart']]

export const legsOfOrders = (orders: Pick<DraftOrder, 'symbol' | 'right' | 'strike' | 'expiry' | 'side' | 'lots' | 'lot_size'>[]): WatchLeg[] =>
  orders.map(o => ({ symbol: o.symbol, right: o.right, strike: o.strike, expiry: o.expiry, lots: o.side === 'BUY' ? o.lots : -o.lots, lot_size: o.lot_size }))
const legName = (l: WatchLeg) => `${l.symbol} ${contractName(l)}`
export const itemName = (i: WatchItem) => i.name || (i.legs.length === 1 ? legName(i.legs[0]) : i.symbol)
const today = () => new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' })

function usePrices(desk: Desk, list: number) {
  const [got, setGot] = useState<{ list: number; w: WatchPrices; at: string } | null>(null), [error, setError] = useState('')
  const saved = desk.doc?.revision, held = JSON.stringify(desk.doc?.lists[list].items.map(i => i.id))
  useEffect(() => {
    const abort = new AbortController()
    let timer = 0
    const load = () => {
      if (document.hidden) { timer = window.setTimeout(load, 1000); return }
      api.watch(list + 1, abort.signal).then(w => { setGot({ list, w, at: new Date().toISOString() }); setError(''); if (w.live) timer = window.setTimeout(load, again(w, REFRESH_MS)) })
        .catch(e => { if (!abort.signal.aborted) { setError((e as Error).message); timer = window.setTimeout(load, REFRESH_MS) } })
    }
    timer = window.setTimeout(load, 60) // a change is saved first, and prices are for what the server holds
    return () => { abort.abort(); clearTimeout(timer) }
  }, [list, saved, held])
  return { w: got?.list === list ? got.w : null, at: got?.at, error }
}

/** Follow a set of trades by closing prices, or every 15 minutes with Kite or saved minutes. */
function SetChart({ item }: { item: WatchItem }) {
  const legs = item.legs.map((l, id) => ({ id, right: l.right, side: l.lots > 0 ? 'BUY' : 'SELL', strike: l.strike, expiry: l.expiry, lots: Math.abs(l.lots), lot_size: l.lot_size, entry: 0, iv: null }) as Leg)
  const got = useLoad<PastPrices>(s => api.strategyPrices(item.symbol, legs, s), JSON.stringify(item.legs))
  if (!got || typeof got === 'string') return <p className="empty">{got ?? 'Loading past prices…'}</p>
  if (got.points.length < 2) return <p className="empty">There are not enough past prices of {item.legs.length > 1 ? 'all its contracts' : 'this contract'} to draw.</p>
  const at = got.points.map(p => p.at), n = at.length
  return <><LineChart label={`Past price of ${itemName(item)}`} height={420} xs={at.map((_, i) => i)} xTicks={at.map((d, value) => ({ value, label: shortDay(d.slice(0, 10)) })).filter((_, i) => i % Math.ceil(n / 8) === 0)} xFormat={i => at[i].length > 10 ? `${shortDay(at[i].slice(0, 10))}, ${clock(at[i])}` : day(at[i])}
    yFormat={v => num(v, 1)} tipFormat={v => num(v)} series={[{ name: 'Price', color: 'var(--s1)', values: got.points.map(p => p.price) }]} />
    <p className="note">{pastFrom(got)} Moments when a contract had no price are left out.</p></>
}

function About({ i, p, onGo }: { i: WatchItem; p: WatchPrices['items'][string] | undefined; onGo: (s: string, p: Place) => void }) {
  const got = useLoad<WatchAbout>(s => api.watchAbout(i.symbol, s), i.symbol), a = got && typeof got !== 'string' ? got : null, wait = got == null ? '…' : DASH
  const fact = (k: string, v: string, hint?: string) => <div key={k} title={hint}><dt>{k}</dt><dd>{v}</dd></div>
  return <><dl className="facts four">{fact('Open', num(p?.open))}{fact('High', num(p?.high))}{fact('Low', num(p?.low))}{fact('Prev. close', num(p?.before))}
    {fact('ATM IV', a ? pct(a.atm_iv) : wait, a ? `Volatility priced into the strike nearest the money, ${shortDay(a.expiry)} expiry` : undefined)}{fact('IVP', a ? a.ivp == null ? DASH : num(a.ivp * 100, 0) : wait, 'Share of the past year’s days with a lower volatility')}{fact('PCR', a ? num(a.pcr) : wait, a ? `PE open interest divided by CE open interest, ${shortDay(a.expiry)} expiry` : undefined)}{fact('Max pain', a ? strike(a.max_pain) : wait, 'The expiry price at which option buyers together collect the least')}</dl>
    <div className="r wrap links">{LINKS.map(([id, label, icon]) => <button key={id} className="btn mini" title={label} aria-label={`${label} of ${i.symbol}`} onClick={() => onGo(i.symbol, id)}>{icons[icon]}</button>)}</div></>
}

function Contracts({ i, p, onGo, onBuilder }: { i: WatchItem; p: WatchPrices['items'][string] | undefined; onGo: (s: string, p: Place) => void; onBuilder: (rows: Held[]) => void }) {
  const one = i.legs.length === 1 ? i.legs[0] : null, ready = p?.legs?.every(l => l.price != null) && i.legs.every(l => l.symbol === i.symbol && l.expiry >= today())
  const send = (turn: 1 | -1) => onBuilder(i.legs.map((l, n) => ({ symbol: l.symbol, right: l.right, strike: l.strike, expiry: l.expiry, lot_size: l.lot_size, qty: turn * (one ? Math.abs(l.lots) : l.lots) * l.lot_size, avg: p!.legs![n].price, iv: p!.legs![n].iv })))
  const bs = (turn: 1 | -1) => <button className={`bs ${turn > 0 ? 'buy' : 'sell'}`} disabled={!ready} title={`Add to the builder as ${turn > 0 ? 'bought' : 'sold'}. Nothing is sent to your broker.`} aria-label={`Add ${itemName(i)} to the builder as ${turn > 0 ? 'bought' : 'sold'}`} onClick={() => send(turn)}>{turn > 0 ? 'B' : 'S'}</button>
  const leg = p?.legs?.[0]
  return <>{one ? <dl className="facts four"><div><dt>Prev. close</dt><dd>{num(leg?.before)}</dd></div><div><dt>Open interest</dt><dd>{compact(leg?.oi)}</dd></div>{one.right !== 'FUT' && <><div><dt>IV</dt><dd>{pct(leg?.iv)}</dd></div><div><dt>Delta</dt><dd>{num(leg?.delta)}</dd></div></>}<div><dt>Lot size</dt><dd>{num(one.lot_size, 0)}</dd></div></dl>
    : <ul className="levels">{i.legs.map((l, n) => <li key={n}><span className={`tag ${l.lots > 0 ? 'up' : 'dn'}`}>{l.lots > 0 ? 'Buy' : 'Sell'} {Math.abs(l.lots)}</span><span className="grow">{legName(l)}</span><b>{num(p?.legs?.[n]?.price)}</b></li>)}</ul>}
    <div className="r wrap links">{LINKS.slice(0, 2).map(([id, label, icon]) => <button key={id} className="btn mini" title={label} aria-label={`${label} of ${i.symbol}`} onClick={() => onGo(i.symbol, id)}>{icons[icon]}</button>)}<span className="grow" />{bs(1)}{bs(-1)}</div></>
}

function AddName({ names, has, onAdd, onContracts, onClose }: { names: Underlying[]; has: (s: string) => boolean; onAdd: (s: string) => void; onContracts: (s: string) => void; onClose: () => void }) {
  const [symbol, setSymbol] = useState('')
  return <Dialog title="Add an instrument or stock" onClose={onClose}><div className="stack add-name"><Search names={names} onPick={setSymbol} />
    {!symbol ? <p className="note">Find an index or a share that has options.</p> : <><h3>{symbol}</h3><div className="r wrap"><button className="btn dark" disabled={has(symbol)} onClick={() => onAdd(symbol)}>{has(symbol) ? 'Already in this list' : `Add ${symbol} itself`}</button><button className="btn" onClick={() => onContracts(symbol)}>Choose its options and futures</button></div></>}</div></Dialog>
}

function AddSet({ symbol, inBuilder, portfolios, onAdd, onNew, onClose }: { symbol: string; inBuilder: WatchLeg[]; portfolios: Portfolio[]; onAdd: (name: string, legs: WatchLeg[]) => void; onNew: () => void; onClose: () => void }) {
  const saved = portfolios.flatMap(p => p.strategies.filter(s => s.orders.length && s.orders.length <= 20 && s.orders.every(o => o.expiry >= today())).map(s => ({ p, s })))
  return <Dialog title="Add a strategy" onClose={onClose}><div className="stack"><p className="note">Its contracts are followed as one price. Bought ones add to it and sold ones take away.</p>
    <div className="r wrap"><button className="btn dark" onClick={onNew}>Choose new trades</button><button className="btn" disabled={!inBuilder.length} onClick={() => onAdd(`${symbol} ${shortDay(inBuilder[0].expiry)}`, inBuilder)}>{inBuilder.length ? `Use the ${inBuilder.length} in the ${symbol} builder` : `The ${symbol} builder is empty`}</button></div>
    <h3>From your drafts</h3>{saved.length ? <ul className="picklist">{saved.map(({ p, s }) => <li key={s.id}><button className="grow" onClick={() => onAdd(s.name, legsOfOrders(s.orders))}>{s.name}<small>{p.name}, {s.orders.length} {s.orders.length === 1 ? 'trade' : 'trades'}</small></button></li>)}</ul> : <p className="note">No saved draft has contracts that are still running.</p>}</div></Dialog>
}

export default function WatchlistPage({ desk, names, symbol, builder, portfolios, onGo, onBuilder }: { desk: Desk; names: Underlying[]; symbol: string; builder: WatchLeg[]; portfolios: Portfolio[]; onGo: (s: string, p: Place) => void; onBuilder: (symbol: string, rows: Held[]) => void }) {
  const n = desk.doc?.last ?? 0, list = desk.doc?.lists[n], { w, at, error } = usePrices(desk, n)
  const [open, setOpen] = useState<string[]>([]), [chosen, setChosen] = useState(''), [sort, setSort] = useState<Sort>('own'), [points, setPoints] = useState(true)
  const [ask, setAsk] = useState<'name' | 'set' | 'new' | 'title' | 'empty' | { contracts: string } | { rename: WatchItem } | null>(null), close = () => setAsk(null), [held, setHeld] = useState(''), [over, setOver] = useState('')
  const move = (i: WatchItem) => { const p = w?.items[i.id]; return p?.price != null && p.before ? { points: p.price - p.before, share: p.before > 0 && p.price >= 0 ? p.price / p.before - 1 : null } : null }
  const items = useMemo(() => {
    const own = list?.items ?? []
    if (sort === 'own') return own
    const share = (i: WatchItem) => move(i)?.share ?? (sort === 'up' ? -Infinity : Infinity)
    return [...own].sort((a, b) => sort === 'name' ? itemName(a).localeCompare(itemName(b)) : (share(b) - share(a)) * (sort === 'up' ? 1 : -1))
  }, [list, sort, w]) // eslint-disable-line react-hooks/exhaustive-deps
  useExplain('fno.my.watchlist', list && w ? { list: n + 1 } : null)
  if (!desk.doc || !list) return <main className="full"><Card><p className="empty">{desk.error || 'Loading your lists…'}</p></Card></main>
  const change = (edit: (items: WatchItem[]) => WatchItem[], at = n) => desk.change((d: DeskDoc) => ({ ...d, lists: d.lists.map((l, k) => (k === at ? { ...l, items: edit(l.items) } : l)) }))
  const add = (some: Omit<WatchItem, 'id'>[]) => { const made = some.map(x => ({ ...x, id: newId() })); change(all => [...all, ...made]); setChosen(made[0].id); close() }
  const place = (id: string, to: number) => change(all => { const x = all.find(i => i.id === id), rest = all.filter(i => i.id !== id); return x ? [...rest.slice(0, to), x, ...rest.slice(to)] : all })
  const step = (id: string, by: 1 | -1) => { const k = list.items.findIndex(i => i.id === id); if (k + by >= 0 && k + by < list.items.length) place(id, k + by) }
  const show = items.find(i => i.id === chosen) ?? items[0], movable = sort === 'own'
  const drop = (e: DragEvent, id: string) => { e.preventDefault(); if (held && held !== id) place(held, list.items.findIndex(i => i.id === id)); setHeld(''); setOver('') }
  const keys = (e: KeyboardEvent, id: string) => { if (e.altKey && movable && (e.key === 'ArrowUp' || e.key === 'ArrowDown')) { e.preventDefault(); step(id, e.key === 'ArrowUp' ? -1 : 1) } }
  const problems = [desk.error, error, ...(w?.errors ?? [])].filter(Boolean)
  return <main className="full watch-page">{problems.length > 0 && <div className="notice bad" role="alert"><span>{problems.join(' ')}</span></div>}
    <div className="watch"><section className="card" aria-label="Watchlist">
      <Seg label="Watchlist number" value={String(n)} onChange={v => desk.change(d => ({ ...d, last: +v }))} options={desk.doc.lists.map((l, k) => ({ id: String(k), label: k + 1, title: `${l.name}, ${l.items.length} ${l.items.length === 1 ? 'entry' : 'entries'}` }))} />
      <div className="r wrap adds"><button className="btn dark" onClick={() => setAsk('name')}>Add instrument / stock</button><button className="btn" onClick={() => setAsk('set')}>Add strategy</button></div>
      <div className="r wrap list-head"><h2>{list.name}</h2><Menu label={`Options for ${list.name}`} items={[{ label: 'Rename', go: () => setAsk('title') }, { label: points ? 'Show % change only' : 'Show change in points too', go: () => setPoints(!points) }, { label: 'Open every row', go: () => setOpen(list.items.map(i => i.id)) }, { label: 'Close every row', go: () => setOpen([]) }, { label: 'Empty this list', bad: true, go: () => setAsk('empty') }]} />
        <span className="grow" /><label className="check">Sort<select className="input" value={sort} onChange={e => setSort(e.target.value as Sort)}>{(Object.keys(SORTS) as Sort[]).map(k => <option key={k} value={k}>{SORTS[k]}</option>)}</select></label></div>
      {!items.length ? <p className="empty">Nothing here yet. Add a name, a contract or a strategy.</p> : <ul className="watch-rows">{items.map(i => { const p = w?.items[i.id], m = move(i), on = open.includes(i.id), label = itemName(i), title = i.legs.length ? undefined : names.find(x => x.symbol === i.symbol)?.kind
        return <li key={i.id} className={[show?.id === i.id && 'on', over === i.id && 'over', held === i.id && 'held'].filter(Boolean).join(' ')} draggable={movable} onDragStart={e => { e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', label); setHeld(i.id) }} onDragEnd={() => { setHeld(''); setOver('') }} onDragOver={e => { if (held) { e.preventDefault(); setOver(i.id) } }} onDrop={e => drop(e, i.id)}>
          <div className="watch-row"><button className="watch-name" aria-expanded={on} onKeyDown={e => keys(e, i.id)} title={movable ? 'Drag to move it, or press Alt with the up or down arrow' : undefined} onClick={() => { setChosen(i.id); setOpen(on && show?.id === i.id ? open.filter(x => x !== i.id) : on ? open : [...open, i.id]) }}>
            <i aria-hidden>{on ? '▾' : '▸'}</i><span className="grow"><b>{label}</b>{(title || i.name) && <small>{i.name ? `${i.legs.length} contracts` : title === 'index' ? 'Index' : 'Stock'}</small>}</span>
            <span className="watch-price" title={p?.note ?? undefined}><b>{num(p?.price)}{p?.note && p.price != null && ' *'}</b><small className={m ? tone(Math.round(m.points * 1000)) : 'mut'}>{!w ? '…' : !m ? p?.note && p.price == null ? 'No price' : DASH : <>{m.share != null && signedPct(m.share, 2)} {(points || m.share == null) && signed(m.points)}</>}</small></span></button>
            <Menu label={`Options for ${label}`} items={[...(movable ? [{ label: 'Move up', go: () => step(i.id, -1) }, { label: 'Move down', go: () => step(i.id, 1) }] : []), ...(i.name ? [{ label: 'Rename', go: () => setAsk({ rename: i }) }] : []),
              ...(n < 9 ? [{ label: `Move to list ${n + 2}`, go: () => desk.change(d => ({ ...d, lists: d.lists.map((l, k) => k === n ? { ...l, items: l.items.filter(x => x.id !== i.id) } : k === n + 1 ? { ...l, items: [...l.items, i] } : l) })) }] : []), { label: 'Remove', bad: true, go: () => change(all => all.filter(x => x.id !== i.id)) }]} /></div>
          {on && <div className="watch-more">{i.legs.length ? <Contracts i={i} p={p} onGo={onGo} onBuilder={rows => onBuilder(i.symbol, rows)} /> : <About i={i} p={p} onGo={onGo} />}</div>}</li> })}</ul>}
      <p className="note foot">{w ? w.live ? `Live from Kite at ${clock(at!)}, read every ${w.streaming ? 'second' : '5 seconds'}.` : 'Closing prices. Log in to Kite for live ones.' : error ? '' : 'Reading prices…'} B and S add a contract to the builder and place nothing.</p></section>
      <Card title={show ? itemName(show) : 'Chart'}>{!show ? <p className="empty">Pick something from the list to see its chart.</p> : show.legs.length ? new Set(show.legs.map(l => l.symbol)).size === 1 ? <SetChart key={show.id} item={show} /> : <p className="empty">Its contracts belong to different names, so there is no shared chart.</p> : <SymbolChart key={show.symbol} symbol={show.symbol} />}</Card></div>
    <p className="note foot">Analysis only. This app can’t place orders. Not investment advice.</p>
    {ask === 'name' && <AddName names={names} has={s => list.items.some(i => !i.legs.length && i.symbol === s)} onAdd={s => add([{ symbol: s, name: '', legs: [] }])} onContracts={s => setAsk({ contracts: s })} onClose={close} />}
    {ask === 'set' && <AddSet symbol={symbol} inBuilder={builder} portfolios={portfolios} onAdd={(name, legs) => add([{ symbol: legs[0].symbol, name, legs }])} onNew={() => setAsk('new')} onClose={close} />}
    {ask === 'new' && <AddOrders start={symbol} names={names} title="Trades to follow as one price" onClose={close} onAdd={o => add([{ symbol: o[0].symbol, name: `${o[0].symbol} ${shortDay(o[0].expiry)}`, legs: legsOfOrders(o).slice(0, 20) }])} />}
    {ask && typeof ask === 'object' && 'contracts' in ask && <AddOrders start={ask.contracts} names={names} title="Contracts to watch, each by itself" onClose={close} onAdd={o => add(legsOfOrders(o).map(l => ({ symbol: l.symbol, name: '', legs: [{ ...l, lots: 1 }] })))} />}
    {ask && typeof ask === 'object' && 'rename' in ask && <AskName title="Rename strategy" initial={ask.rename.name} action="Rename" onClose={close} onSave={name => { change(all => all.map(x => (x.id === ask.rename.id ? { ...x, name } : x))); close() }} />}
    {ask === 'title' && <AskName title="Rename list" initial={list.name} action="Rename" onClose={close} onSave={name => { desk.change(d => ({ ...d, lists: d.lists.map((l, k) => (k === n ? { ...l, name } : l)) })); close() }} />}
    {ask === 'empty' && <Confirm title={`Empty ${list.name}?`} action="Empty it" onClose={close} onYes={() => { change(() => []); close() }}>{list.items.length} {list.items.length === 1 ? 'entry is' : 'entries are'} taken out. This can’t be undone.</Confirm>}</main>
}
