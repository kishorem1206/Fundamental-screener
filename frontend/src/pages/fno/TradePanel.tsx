/** The panel beside the option chain: the trades picked there, what they need, and what they could make or lose. */
import { useState, type ReactNode } from 'react'
import type { Chain, Leg, Right } from './api'
import { Extras, PanelFacts, priceNow, Tabs, useMargin, useSetup, viewOf, type Work } from './Analysis'
import { num, rupees, shortDay, strike } from './format'
import { icons } from './icons'
import { frameOf, moved, type Move } from './moves'
import { contractName } from './portfolios'
import { draft } from './strategies'

const gcd = (a: number, b: number): number => (b ? gcd(b, a % b) : a)
export type Size = 'open' | 'wide' | 'small'

/** One step moves strikes of the ticked trades together. */
function Movers({ w, onChange, onProblem }: { w: Work; onChange: (l: Leg[]) => void; onProblem: (text: string) => void }) {
  const [busy, setBusy] = useState(false), f = frameOf(w.legs), any = w.legs.some(l => l.right !== 'FUT')
  const go = async (move: Move, by: 1 | -1) => {
    setBusy(true)
    try {
      const next = await moved(w.legs, move, by, w.gap, w.chainFor)
      onProblem(next ? '' : 'There are no strikes with a usable price one step further.')
      if (next) onChange(w.all.map(l => next.find(x => x.id === l.id) ?? l))
    } catch (e) { onProblem((e as Error).message) }
    setBusy(false)
  }
  const one = (move: Move, name: string, hint: string, value: number | null, can: boolean, least: number) => <span className="check" title={hint}>{name}<span className="step"><button disabled={busy || !can || (value != null && value <= least)} aria-label={`${name} down`} onClick={() => go(move, -1)}>−</button><b>{value == null ? '–' : strike(value)}</b><button disabled={busy || !can} aria-label={`${name} up`} onClick={() => go(move, 1)}>+</button></span></span>
  return <div className="r wrap movers">{one('shift', 'Shift', 'Moves every strike up or down', null, any, 0)}{one('width', 'Width', 'Moves the CE and PE sides apart or closer', f.width, f.width != null, 0)}{one('hedge', 'Hedge', 'The gap between the outer strikes and the ones next to them', f.hedge, f.hedge != null, 0)}</div>
}

export function LegsEditor({ c, w, name: title, copy, onChange }: { c: Chain; w: Work; name?: string; copy?: boolean; onChange: (l: Leg[]) => void }) {
  const [problem, setProblem] = useState(''), [{ qty }] = useSetup()
  const legs = w.all, on = w.legs, whole = legs.every(l => Number.isInteger(l.lots) && l.lots >= 1), times = whole ? legs.reduce((a, l) => gcd(a, l.lots), 0) : 1
  const n = (v: number) => (Number.isNaN(v) ? '' : v), edit = (id: number, change: Partial<Leg>) => onChange(legs.map(l => (l.id === id ? { ...l, ...change } : l)))
  /** Move a leg to another contract, with that contract's price. */
  const move = async (l: Leg, to: { expiry?: string; right?: Right; by?: number }) => {
    const expiry = to.expiry ?? l.expiry, right = to.right ?? (l.right as Right)
    try {
      const chain = await w.chainFor(expiry), priced = chain.rows.filter(r => (right === 'CE' ? r.call : r.put)?.price != null)
      const row = to.by ? (to.by > 0 ? priced.find(r => r.strike > l.strike) : priced.filter(r => r.strike < l.strike).pop()) : priced.find(r => r.strike === l.strike)
      const d = row && draft(chain, row, right, l.side)
      if (!d) { setProblem(to.by ? 'There is no further strike with a usable price.' : `${strike(l.strike)} ${right} for ${shortDay(expiry)} has no usable price.`); return }
      setProblem(''); edit(l.id, { ...d, lots: l.lots })
    } catch (e) { setProblem((e as Error).message) }
  }
  const reset = () => onChange(legs.map(l => {
    const now = priceNow(w, l), v = viewOf(w.chains[l.expiry], l), touch = v?.price_basis === 'mid' ? (l.side === 'BUY' ? v.ask : v.bid) : null
    return { ...l, entry: Math.round((touch ?? now ?? l.entry) * 100) / 100 }
  }))
  const unit = on.reduce((a, l) => a + (l.right === 'FUT' ? 0 : (l.side === 'BUY' ? 1 : -1) * l.entry * (l.lots / times)), 0), total = on.reduce((a, l) => a + (l.right === 'FUT' ? 0 : (l.side === 'BUY' ? 1 : -1) * l.entry * l.lots * l.lot_size), 0)
  return <div className="legs-edit">
    <div className="r wrap between"><label className="check"><input type="checkbox" checked={on.length === legs.length} ref={el => { if (el) el.indeterminate = on.length > 0 && on.length < legs.length }} onChange={() => onChange(legs.map(l => ({ ...l, off: on.length === legs.length })))} aria-label="Count every trade" /><b>{on.length} selected</b>{title && <span className="mut">{title}</span>}</label><span className="r"><button className="link" onClick={reset} title="Use the prices of this moment as the entry prices">Reset prices</button><button className="link" onClick={() => onChange([])}>Clear all</button></span></div>
    <div className="scroll"><table><thead><tr><th scope="col"><span className="sr">Count</span></th>{['Side', 'Expiry', 'Strike', 'Type', qty ? 'Qty' : 'Lots', 'Price', ''].map(x => <th key={x} scope="col">{x || <span className="sr">Remove</span>}</th>)}</tr></thead>
      <tbody>{legs.map(l => { const name = contractName(l); return <tr key={l.id} className={l.off ? 'left-out' : undefined}>
        <td><input type="checkbox" checked={!l.off} title="Untick to leave this trade out without removing it" aria-label={`Count ${name}`} onChange={() => edit(l.id, { off: !l.off })} /></td>
        <td><button className={`bs ${l.side === 'BUY' ? 'buy' : 'sell'}`} aria-pressed onClick={() => edit(l.id, { side: l.side === 'BUY' ? 'SELL' : 'BUY' })} aria-label={`${l.side === 'BUY' ? 'Buy' : 'Sell'} ${name}. Switch side`} title="Switch between buy and sell">{l.side === 'BUY' ? 'B' : 'S'}</button></td>
        {l.right === 'FUT' ? <td colSpan={3}>{name}</td> : <>
          <td><select className="input" aria-label={`Expiry of ${name}`} value={l.expiry} onChange={e => move(l, { expiry: e.target.value })}>{[...new Set([l.expiry, ...c.expiries])].sort().map(e => <option key={e} value={e}>{shortDay(e)}</option>)}</select></td>
          <td><span className="step"><button aria-label={`Lower strike for ${name}`} onClick={() => move(l, { by: -1 })}>−</button><b>{strike(l.strike)}</b><button aria-label={`Higher strike for ${name}`} onClick={() => move(l, { by: 1 })}>+</button></span></td>
          <td><button className="btn mini" onClick={() => move(l, { right: l.right === 'CE' ? 'PE' : 'CE' })} aria-label={`${l.right}. Switch ${name} to ${l.right === 'CE' ? 'PE' : 'CE'}`}>{l.right}</button></td></>}
        <td data-label={qty ? 'Qty' : 'Lots'}>{qty ? <input className="input" type="number" min={l.lot_size} step={l.lot_size} aria-label={`Quantity of ${name}`} value={n(l.lots * l.lot_size)} onChange={e => edit(l.id, { lots: e.target.valueAsNumber / l.lot_size })} />
          : <input className="input" type="number" min={1} step={1} aria-label={`Lots of ${name}`} value={n(l.lots)} onChange={e => edit(l.id, { lots: e.target.valueAsNumber })} />}</td>
        <td data-label="Price"><input className="input wide" type="number" min={0} step={0.05} aria-label={`Price of ${name}`} value={n(l.entry)} onChange={e => edit(l.id, { entry: e.target.valueAsNumber })} /></td>
        <td><button className="x" onClick={() => onChange(legs.filter(x => x.id !== l.id))} aria-label={`Remove ${name}`}>×</button></td></tr> })}</tbody></table></div>
    <Movers w={w} onChange={onChange} onProblem={setProblem} />
    {problem && <p className="error" role="alert">{problem}</p>}
    <div className="r wrap legs-sum"><label className="check">Multiplier<input className="input" type="number" min={1} max={200} step={1} disabled={!whole} aria-label="Multiply every trade's lots" value={times} onChange={e => { const m = e.target.valueAsNumber; if (Number.isInteger(m) && m >= 1 && m <= 200) onChange(legs.map(l => ({ ...l, lots: (l.lots / times) * m }))) }} /></label>
      <span>{unit >= 0 ? 'Price, pay' : 'Price, get'} <b>{num(Math.abs(unit))}</b></span><span>{total >= 0 ? 'Premium, pay' : 'Premium, get'} <b>{rupees(Math.abs(total))}</b></span>{copy && <><span className="grow" /><CopyOrders symbol={c.symbol} legs={on} /></>}</div>
  </div>
}

/** The ticked trades as a list to type into a broker's app. */
export function CopyOrders({ symbol, legs }: { symbol: string; legs: Leg[] }) {
  const [copied, setCopied] = useState('')
  const copy = () => navigator.clipboard.writeText(orderList(symbol, legs)).then(() => 'Copied', () => 'Copying was blocked').then(x => { setCopied(x); setTimeout(() => setCopied(''), 2500) })
  return <button className="btn" disabled={!legs.length} onClick={copy} title="A list to type into your broker’s app. This app cannot place orders.">{icons.copy}<span role="status">{copied || 'Copy orders'}</span></button>
}
const orderList = (symbol: string, legs: Leg[]) => legs.map(l => `${l.side} ${l.lots} ${l.lots === 1 ? 'lot' : 'lots'} (${l.lots * l.lot_size}) ${symbol} ${contractName(l)} at ${num(l.entry)}`).join('\n')

export default function TradePanel({ c, w, kite, size, onSize, onClose, onChange, onBuilder, save }: {
  c: Chain; w: Work; kite: boolean; size: Size; onSize: (s: Size) => void; onClose: () => void; onChange: (l: Leg[]) => void; onBuilder: () => void; save: ReactNode
}) {
  const [open, setOpen] = useState(true)
  const margin = useMargin(c.symbol, w, kite), r = w.error ? null : w.result
  return <section className={`trade ${size}`} aria-label="Selected trades">
    <header><h2>{size === 'small' ? `${w.legs.length} ${w.legs.length === 1 ? 'trade' : 'trades'} selected` : 'Selected trades'}</h2>
      {size === 'small' ? <button className="btn" onClick={() => onSize('open')}>Analyse</button> : <button className="x" onClick={() => onSize('small')} aria-label="Make the panel small">{icons.small}</button>}
      {size !== 'small' && <button className="x widen" onClick={() => onSize(size === 'wide' ? 'open' : 'wide')} aria-pressed={size === 'wide'} aria-label="Wide panel">{icons.wide}</button>}
      <button className="x" onClick={onClose} aria-label="Close and clear the trades">×</button></header>
    {size !== 'small' && <div className="trade-body">
      <div className="r wrap between"><span>{w.legs.length} {w.legs.length === 1 ? 'trade' : 'trades'} selected</span><span className="r">{save}<CopyOrders symbol={c.symbol} legs={w.legs} /></span></div>
      <div className="r wrap between part"><button className="fold" aria-expanded={open} onClick={() => setOpen(!open)}><h2>Analyse {open ? '▴' : '▾'}</h2></button><button className="link" onClick={onBuilder}>Go to the full Strategy page ↗</button></div>
      {w.error && <p className="error" role="alert">{w.error}</p>}
      {open && r && <><Extras w={w} /><PanelFacts c={c} w={w} r={r} margin={margin} kite={kite} />
        {r.warnings.length > 0 && <ul className="warnings">{r.warnings.filter(x => kite ? !x.startsWith('Sold options need') : true).map(x => <li key={x} className={x.startsWith('Loss') ? undefined : 'info'}>{x}</li>)}</ul>}
        <Tabs c={c} w={w} r={r} margin={margin} height={size === 'wide' ? 340 : 270} /></>}
      {open && !r && !w.error && <p className="empty">{w.legs.length ? 'Working it out…' : 'Tick a trade below to work it out.'}</p>}
      <LegsEditor c={c} w={w} onChange={onChange} />
    </div>}
  </section>
}
