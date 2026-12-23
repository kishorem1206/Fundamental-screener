/** The side panel for adding draft orders from the option chain, as straddles, strangles, single strikes or futures. */
import { useEffect, useRef, useState } from 'react'
import { api, type Chain, type DraftOrder, type FutureQuote, type OptionView, type Row, type Side, type Underlying } from './api'
import { nearRows } from './ChainTable'
import { clock, compact, DASH, day, num, pct, shortDay, signedCompact, strike } from './format'
import { contractKey, contractName, newId } from './portfolios'
import { Search } from './Search'
import { Dialog, Move, Pct, Seg } from './ui'

const NEAR = 12
type Tab = 'straddles' | 'strangles' | 'strikes' | 'futures'
type Mode = 'price' | 'oi' | 'greeks'
type Pick = Omit<DraftOrder, 'id' | 'at'>
interface Settings { lots: number; all: boolean; touch: boolean }
const saved = (): Settings => { try { return { lots: 1, all: false, touch: false, ...JSON.parse(localStorage.getItem('fno:add-orders') ?? '{}') } } catch { return { lots: 1, all: false, touch: false } } }

export default function AddOrders({ start, names, title, onAdd, onClose }: { start: string; names: Underlying[]; title: string; onAdd: (o: DraftOrder[]) => void; onClose: () => void }) {
  const [symbol, setSymbol] = useState(start)
  const [expiries, setExpiries] = useState<string[]>([])
  const [expiry, setExpiry] = useState('')
  const [chain, setChain] = useState<Chain | null>(null)
  const [futures, setFutures] = useState<FutureQuote[] | string | null>(null)
  const [error, setError] = useState('')
  const [tab, setTab] = useState<Tab>('strikes')
  const [mode, setMode] = useState<Mode>('price')
  const [picks, setPicks] = useState<Pick[]>([])
  const [editing, setEditing] = useState(false)
  const [settings, setSettings] = useState(saved)
  const [setup, setSetup] = useState(false)
  const body = useRef<HTMLDivElement>(null)

  useEffect(() => { localStorage.setItem('fno:add-orders', JSON.stringify(settings)) }, [settings])
  useEffect(() => {
    const abort = new AbortController()
    setExpiries([]); setExpiry(''); setChain(null); setFutures(null); setError('')
    api.expiries(symbol, abort.signal).then(e => { setExpiries(e); setExpiry(e[0] ?? '') }).catch(e => { if (!abort.signal.aborted) setError(e.message) })
    return () => abort.abort()
  }, [symbol])
  useEffect(() => {
    if (!expiry) return
    const abort = new AbortController()
    let timer = 0
    const load = async () => {
      let again = true
      try {
        if (!document.hidden) { const c = await api.chain(symbol, expiry, abort.signal); setChain(c); setError(''); again = c.live }
      } catch (e) { if (abort.signal.aborted) return; setError((e as Error).message) }
      if (again && !abort.signal.aborted) timer = window.setTimeout(load, 5000)
    }
    load()
    return () => { abort.abort(); clearTimeout(timer) }
  }, [symbol, expiry])
  useEffect(() => {
    if (tab !== 'futures') return
    const abort = new AbortController()
    api.futures(symbol, abort.signal).then(setFutures).catch(e => { if (!abort.signal.aborted) setFutures(e.message) })
    return () => abort.abort()
  }, [symbol, tab])
  const c = chain && chain.symbol === symbol && chain.expiry === expiry ? chain : null
  const ready = !!c
  useEffect(() => { if (ready) body.current?.querySelector('.atm')?.scrollIntoView({ block: 'center' }) }, [ready, settings.all, tab, symbol, expiry])

  const priceOf = (v: OptionView | null, side: Side) => {
    if (!v) return null
    const quoted = settings.touch && v.price_basis === 'mid' ? (side === 'BUY' ? v.ask : v.bid) : null
    const p = quoted ?? v.price ?? v.ltp
    return p == null ? null : Math.round(p * 100) / 100
  }
  const option = (row: Row, right: 'CE' | 'PE', side: Side): Pick | null => {
    const v = right === 'CE' ? row.call : row.put, price = priceOf(v, side)
    return v && price != null ? { symbol, right, strike: row.strike, expiry, side, lots: settings.lots, lot_size: v.lot_size, price } : null
  }
  const has = (p: Pick | null) => !!p && picks.some(x => contractKey(x) === contractKey(p) && x.side === p.side)
  /** Press once to add, again to take off. The other side replaces it. */
  const toggle = (ps: (Pick | null)[]) => {
    const wanted = ps.filter(p => p != null)
    const rest = picks.filter(x => !wanted.some(p => contractKey(p) === contractKey(x)))
    setPicks(wanted.every(has) ? rest : [...rest, ...wanted])
  }
  const buttons = (make: (side: Side) => (Pick | null)[], name: string) => (['BUY', 'SELL'] as const).map(side => {
    const ps = make(side), on = ps.every(has)
    return <button key={side} className={`bs ${side === 'BUY' ? 'buy' : 'sell'}`} aria-pressed={on} disabled={ps.some(p => !p)} onClick={() => toggle(ps)} aria-label={`${side === 'BUY' ? 'Buy' : 'Sell'} ${name}`}>{side === 'BUY' ? 'B' : 'S'}</button>
  })
  const price = (v: OptionView | null) => {
    const old = v && v.price == null && v.ltp != null
    return <span className={old ? 'mut' : undefined} title={old ? 'Last traded price. There is no recent or usable quote.' : undefined}>{num(v?.price ?? v?.ltp)}{old && ' *'}</span>
  }
  const rows = c ? (settings.all ? c.rows : nearRows(c, NEAR)) : []
  const most = Math.max(1, ...rows.flatMap(r => [r.call?.oi ?? 0, r.put?.oi ?? 0]))
  const bar = (v: OptionView | null) => v && <i style={{ width: `${(v.oi / most) * 100}%` }} />

  const strikes = () => {
    const extra: { title: string; show: (v: OptionView) => string }[] = {
      price: [{ title: 'Delta', show: (v: OptionView) => num(v.delta) }],
      oi: [{ title: 'OI change', show: (v: OptionView) => signedCompact(v.oi_change) }, { title: 'OI', show: (v: OptionView) => compact(v.oi) }],
      greeks: [{ title: 'Vega', show: (v: OptionView) => num(v.vega) }, { title: 'Gamma', show: (v: OptionView) => num(v.gamma, 4) }, { title: 'Theta', show: (v: OptionView) => num(v.theta) }, { title: 'Delta', show: (v: OptionView) => num(v.delta) }],
    }[mode]
    const back = [...extra].reverse()
    return <table className="chain slim"><thead><tr>{extra.map(x => <th key={x.title} scope="col">{x.title}</th>)}<th scope="col">CE price</th><th /><th scope="col" className="k">Strike</th><th scope="col">IV</th><th /><th scope="col" className="p">PE price</th>{back.map(x => <th key={x.title} scope="col" className="p">{x.title}</th>)}</tr></thead>
      <tbody>{rows.map(r => <tr key={r.strike} className={[r.strike === c!.atm_strike && 'atm', r.strike < c!.forward ? 'itm-call' : 'itm-put'].filter(Boolean).join(' ')}>
        {extra.map(x => <td key={x.title} className="c">{r.call ? x.show(r.call) : DASH}</td>)}<td className="oi c">{bar(r.call)}<span>{price(r.call)}</span></td>
        <td className="add c">{buttons(s => [option(r, 'CE', s)], `${strike(r.strike)} CE`)}</td><th scope="row">{strike(r.strike)}</th><td className="mid">{pct(r.call?.iv && r.strike >= c!.forward ? r.call.iv : r.put?.iv ?? r.call?.iv)}</td>
        <td className="add p">{buttons(s => [option(r, 'PE', s)], `${strike(r.strike)} PE`)}</td><td className="oi p">{bar(r.put)}<span>{price(r.put)}</span></td>{back.map(x => <td key={x.title} className="p">{r.put ? x.show(r.put) : DASH}</td>)}
      </tr>)}</tbody></table>
  }
  const pairs = (list: { put: Row; call: Row }[], wide: boolean) => <table className="plain"><thead><tr><th scope="col">{wide ? 'PE and CE strikes' : 'Strike'}</th><th scope="col">CE price</th><th scope="col">PE price</th><th scope="col">Both</th><th scope="col">Break-even at expiry</th><th /></tr></thead>
    <tbody>{list.map(({ put, call }) => {
      const a = call.call?.price ?? call.call?.ltp, b = put.put?.price ?? put.put?.ltp, both = a != null && b != null ? a + b : null
      const name = wide ? `${strike(put.strike)} PE, ${strike(call.strike)} CE` : strike(call.strike)
      return <tr key={name} className={!wide && call.strike === c!.atm_strike ? 'atm' : undefined}><th scope="row">{name}{!wide && call.strike === c!.atm_strike && <small> at the money</small>}</th><td>{price(call.call)}</td><td>{price(put.put)}</td><td><b>{num(both)}</b></td>
        <td className="mut">{both == null ? DASH : `${num(put.strike - both, 0)} – ${num(call.strike + both, 0)}`}</td><td>{buttons(s => [option(call, 'CE', s), option(put, 'PE', s)], `${wide ? 'strangle' : 'straddle'} ${name}`)}</td></tr>
    })}</tbody></table>
  const view = () => {
    if (tab === 'futures') {
      if (typeof futures === 'string') return <p className="empty">{futures}</p>
      if (!futures) return <p className="empty">Loading futures…</p>
      return <><table className="plain"><thead><tr><th scope="col">Expiry</th><th scope="col">Price</th><th scope="col">Change</th><th scope="col">Against spot</th><th scope="col">Open interest</th><th scope="col">Lot</th><th /></tr></thead>
        <tbody>{futures.map(f => <tr key={f.expiry}><th scope="row">{day(f.expiry)}</th><td><b>{num(f.ltp)}</b></td><td><Pct v={f.prev_close ? f.ltp / f.prev_close - 1 : null} d={2} /></td><td><Move v={c ? f.ltp - c.spot : null} /></td><td>{compact(f.oi)}</td><td>{f.lot_size}</td>
          <td>{buttons(side => [{ symbol, right: 'FUT', strike: 0, expiry: f.expiry, side, lots: settings.lots, lot_size: f.lot_size!, price: f.ltp }], `${shortDay(f.expiry)} future`)}</td></tr>)}</tbody></table>
        {c && !c.live && <p className="note" style={{ marginTop: 10 }}>Closing files hold the nearest future only. Later months need a live Kite login.</p>}</>
    }
    if (!c) return <p className="empty">{error || 'Loading the option chain…'}</p>
    if (tab === 'strikes') return strikes()
    if (tab === 'straddles') return pairs(rows.filter(r => r.call && r.put).map(r => ({ put: r, call: r })), false)
    const at = c.rows.findIndex(r => r.strike === c.atm_strike), reach = settings.all ? c.rows.length : NEAR
    return pairs(Array.from({ length: reach }, (_, i) => ({ put: c.rows[at - i - 1], call: c.rows[at + i + 1] })).filter(x => x.put?.put && x.call?.call), true)
  }

  const edit = (i: number, change: Partial<Pick>) => setPicks(picks.map((p, j) => (j === i ? { ...p, ...change } : p)))
  const valid = picks.length > 0 && picks.every(p => Number.isInteger(p.lots) && p.lots >= 1 && p.price >= 0)
  const premium = picks.filter(p => p.right !== 'FUT').reduce((a, p) => a + (p.side === 'SELL' ? 1 : -1) * p.price * p.lots * p.lot_size, 0)
  const add = () => { const at = new Date().toISOString(); onAdd(picks.map(p => ({ ...p, id: newId(), at }))) }
  const change = c?.prev_close ? c.spot / c.prev_close - 1 : null

  return <Dialog drawer title={title} onClose={onClose} foot={<>
    <button className="btn" disabled={!picks.length} onClick={() => { setPicks([]); setEditing(false) }}>Clear all</button>
    <button className="btn" aria-pressed={editing} disabled={!picks.length} onClick={() => setEditing(!editing)}>{editing ? 'Hide editor' : 'Show editor'}</button>
    <span className="grow mut">{picks.length > 0 && premium !== 0 && !Number.isNaN(premium) && `${premium > 0 ? 'Receive' : 'Pay'} ₹${num(Math.abs(premium), 0)}`}</span>
    <button className="btn dark" disabled={!valid} onClick={add}>Add{picks.length > 0 && ` ${picks.length} order${picks.length > 1 ? 's' : ''}`}</button></>}>
    <div className="r wrap"><b className="big">{symbol}</b>{c && <><b>{num(c.spot)}</b><Pct v={change} d={2} /><small>{c.live ? `Live, ${clock(c.captured_at)}` : `Close of ${shortDay(c.captured_at)}`}</small></>}
      <Search names={names} onPick={setSymbol} /></div>
    <div className="r wrap">
      <Seg label="What to add" value={tab} onChange={setTab} options={[{ id: 'straddles', label: 'Straddles' }, { id: 'strangles', label: 'Strangles' }, { id: 'strikes', label: 'Strikes' }, { id: 'futures', label: 'Futures' }]} />
      <button className="btn" aria-expanded={setup} aria-pressed={setup} onClick={() => setSetup(!setup)}>Settings</button></div>
    {setup && <div className="setup">
      <label className="field">Lots per order<span className="box"><input type="number" min={1} step={1} value={settings.lots} onChange={e => setSettings({ ...settings, lots: Math.min(1000, Math.max(1, Math.round(e.target.valueAsNumber) || 1)) })} /></span></label>
      <label className="check"><input type="checkbox" checked={settings.all} onChange={e => setSettings({ ...settings, all: e.target.checked })} />Show every strike, not just {NEAR} each side</label>
      <label className="check"><input type="checkbox" checked={settings.touch} onChange={e => setSettings({ ...settings, touch: e.target.checked })} />Buy at the ask and sell at the bid, when quoted</label></div>}
    {tab !== 'futures' && <div className="r wrap">
      <select className="input" aria-label="Expiry" value={expiry} onChange={e => setExpiry(e.target.value)}>{expiries.map(e => <option key={e} value={e}>{day(e)}</option>)}</select>
      {tab === 'strikes' && <Seg blue label="Columns" value={mode} onChange={setMode} options={[{ id: 'price', label: 'Price' }, { id: 'oi', label: 'OI' }, { id: 'greeks', label: 'Greeks' }]} />}</div>}
    {error && c && <p className="error" role="alert">{error}</p>}
    <div className="scroll grow" ref={body}>{view()}</div>
    {tab === 'strikes' && c && <p className="note">Coloured bars show open interest. A * marks an old last-traded price.{settings.touch && !c.live && ' Closing prices have no bid or ask.'}</p>}
    {editing && picks.length > 0 && <ul className="legs editor">{picks.map((p, i) => {
      const name = `${p.symbol} ${contractName(p)}`
      return <li key={contractKey(p)}><button className={`side ${p.side === 'SELL' ? 'sell' : ''}`} onClick={() => edit(i, { side: p.side === 'BUY' ? 'SELL' : 'BUY' })} aria-label={`${p.side === 'BUY' ? 'Buy' : 'Sell'} ${name}. Switch side`}>{p.side === 'BUY' ? 'Buy' : 'Sell'}</button>
        <span><b>{name}</b><small>lot of {p.lot_size}</small></span>
        <label>Lots<input type="number" min={1} step={1} value={Number.isNaN(p.lots) ? '' : p.lots} onChange={e => edit(i, { lots: e.target.valueAsNumber })} /></label>
        <label>Price ₹<input type="number" min={0} step={0.05} value={Number.isNaN(p.price) ? '' : p.price} onChange={e => edit(i, { price: e.target.valueAsNumber })} /></label>
        <button className="x" onClick={() => setPicks(picks.filter((_, j) => j !== i))} aria-label={`Remove ${name}`}>×</button></li>
    })}</ul>}
  </Dialog>
}
