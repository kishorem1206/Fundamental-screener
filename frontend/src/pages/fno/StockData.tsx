/** Everything about one symbol at a glance: volume, open interest, technical signals with your notes, and the chain near the money. */
import { useMemo, useState, type ReactNode } from 'react'
import { api, type Chain, type Note, type OptionView } from './api'
import { futuresChange, useLoad, usable } from './ChainInfo'
import { nearRows } from './ChainTable'
import { Star, type Desk, type Go } from './desk'
import { compact, DASH, day, num, pct, shortDay, signedPct, strike, weekday } from './format'
import { icons } from './icons'
import { newId } from './portfolios'
import type { Past } from './side'
import { SignalMore, SignalName, signalId, useTechnical, when } from './Technical'
import { Basis, basis, Card, Dialog, Move, Reading } from './ui'

const SHOWN = 6
const today = () => new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' })

function NoteBox({ symbol, start, onSave, onDelete, onClose }: { symbol: string; start: Note; onSave: (n: Note) => void; onDelete?: () => void; onClose: () => void }) {
  const [n, setN] = useState(start), text = n.text.trim()
  return <Dialog title={onDelete ? `Note on ${symbol}` : `Add a note on ${symbol}`} onClose={onClose} foot={<>{onDelete && <button className="btn bad" onClick={onDelete}>Delete</button>}<span className="grow" /><button className="btn" onClick={onClose}>Cancel</button><button className="btn dark" disabled={!text || !n.day} onClick={() => onSave({ ...n, text })}>Save</button></>}>
    <div className="form"><label className="stacked">Date<input className="input" type="date" value={n.day} max="2099-12-31" onChange={e => setN({ ...n, day: e.target.value })} /></label>
      <label className="stacked">Note<textarea className="input area" rows={5} maxLength={2000} value={n.text} onChange={e => setN({ ...n, text: e.target.value })} placeholder="What you saw, and what you plan to do" /></label></div></Dialog>
}

function Signals({ symbol, desk, onAll }: { symbol: string; desk: Desk; onAll: () => void }) {
  const { t, error } = useTechnical(), [all, setAll] = useState(false), [open, setOpen] = useState(''), [editing, setEditing] = useState<{ note: Note; old: boolean } | null>(null)
  const rows = useMemo(() => [...(t?.rows ?? []).filter(s => s.symbol === symbol && !s.more).map(s => ({ id: signalId(s), day: s.day, s, n: null })), ...(desk.doc?.notes ?? []).filter(n => n.symbol === symbol).map(n => ({ id: n.id, day: n.day, s: null, n }))]
    .sort((a, b) => b.day.localeCompare(a.day) || +!!b.n - +!!a.n), [t, desk.doc, symbol])
  const save = (n: Note) => { desk.change(d => ({ ...d, notes: [n, ...d.notes.filter(x => x.id !== n.id)] })); setEditing(null) }
  return <Card title="Technical signals" right={<><button className="btn" disabled={!desk.doc} onClick={() => setEditing({ note: { id: newId(), symbol, day: today(), text: '' }, old: false })}>{icons.note}Add a note</button><button className="btn" onClick={onAll}>See all names</button></>}>
    {(error || desk.error) && <p className="error" role="alert">{error || desk.error}</p>}
    {!t ? <p className="empty">{error ? '' : 'Looking through the candles…'}</p> : !rows.length ? <p className="empty">No signals in the latest candles.</p> : <div className="scroll"><table className="plain signals"><thead><tr><th scope="col">Date</th><th scope="col" className="l">Signal or note</th><th scope="col"><span className="sr">More</span></th></tr></thead>
      <tbody>{(all ? rows : rows.slice(0, SHOWN)).flatMap(({ id, s, n, day: d }) => [<tr key={id}><th scope="row">{s ? when(s) : day(d)}</th>
        <td className={`l${n ? ' wrap-cell' : ''}`}>{s ? <SignalName s={s} /> : <span className="r"><span className="mut">{icons.note}</span><span className="note-text">{n!.text}</span></span>}</td>
        <td>{s ? <button className="btn mini" aria-expanded={open === id} onClick={() => setOpen(open === id ? '' : id)}>{open === id ? 'Show less' : 'Show more'}</button> : <button className="btn mini" onClick={() => setEditing({ note: n!, old: true })}>Edit</button>}</td></tr>,
        ...(s && open === id ? [<tr key={id + '+'} className="opened"><td colSpan={3}><SignalMore s={s} /></td></tr>] : [])])}</tbody></table></div>}
    {rows.length > SHOWN && <button className="link" onClick={() => setAll(!all)}>{all ? 'Show the latest only' : `Show all ${rows.length}`}</button>}
    {editing && <NoteBox symbol={symbol} start={editing.note} onClose={() => setEditing(null)} onSave={save} onDelete={editing.old ? () => { desk.change(d => ({ ...d, notes: d.notes.filter(x => x.id !== editing.note.id) })); setEditing(null) } : undefined} />}
  </Card>
}

export default function StockData({ c, h, desk, onGo, onScreener, onSignals, onWizard }: { c: Chain; h: Past; desk: Desk; onGo: Go; onScreener: () => void; onSignals: () => void; onWizard: () => void }) {
  const info = usable(useLoad(s => api.symbolInfo(c.symbol, s), c.symbol)), futures = usable(useLoad(s => api.futures(c.symbol, s), c.symbol)), screen = usable(useLoad(s => api.screener(s), ''))
  const row = screen?.rows.find(r => r.symbol === c.symbol), oi = futuresChange(c, info, futures), rows = nearRows(c, 5), top = Math.max(1, ...rows.flatMap(r => [r.call?.oi ?? 0, r.put?.oi ?? 0]))
  const lot = c.rows.flatMap(r => [r.call, r.put]).find(v => v)?.lot_size ?? info?.lot, gap = c.max_pain == null ? null : c.max_pain / c.spot - 1
  const ivp = row?.ivp ?? h?.standing?.percentile
  const facts = (items: [string, ReactNode, string?][], wide = false) => <dl className={`facts three${wide ? ' six' : ''}`}>{items.map(([k, v, hint]) => <div key={k} title={hint}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
  const oiCell = (v: OptionView | null, side: 'c' | 'p') => <td className={`oi ${side}`}>{v && <i style={{ width: `${(v.oi / top) * 80}%` }} />}<span>{compact(v?.oi)}</span></td>
  return <>
    <Card><div className="r wrap"><Star desk={desk} symbol={c.symbol} text /><button className="btn" onClick={onWizard} title="Ready-made strategies for a view you choose">Ready-made strategies</button><button className="btn" onClick={() => onGo(c.symbol, 'strategy')}>{icons.strategy}Builder</button>
      <button className="btn" onClick={() => onGo(c.symbol, 'oi')}>{icons.oi}Open interest</button><button className="btn" onClick={() => onGo(c.symbol, 'overview')}>{icons.chart}Price chart</button><button className="btn" onClick={() => onGo(c.symbol, 'ivchart')}>{icons.volatility}IV chart</button></div></Card>
    <Card title="Volume and open interest" right={<button className="btn" onClick={onScreener}>Go to screener</button>}>{facts([
      ['Futures OI change', oi ? <>{signedPct(oi.change)} <small>{oi.word}, {basis(oi.live)}</small></> : DASH, oi ? `All expiries together, since the close before. Bigger than on ${pct(oi.share, 0)} of the past year’s days.` : undefined],
      ['Volume', row?.volume_ratio == null ? c.kind === 'index' ? <small>An index is not traded itself</small> : DASH : `${num(row.volume_ratio, 1)}x`, 'Shares traded in the day against the daily average of the last 200 days'],
      ['Price and OI', <><Reading v={row?.oi_action} /> {row?.oi_action && <Basis live={row.oi_live} />}</>, 'What the futures price and open interest did together since the close before. Empty unless the price moved at least 1% and the open interest at least 3%'],
      ...(c.kind === 'stock' ? [['Next results', row?.result ? day(row.result) : 'Not announced'], ['Next event', row?.event ? <>{row.event.kind} <small>{weekday(row.event.day)}</small></> : 'None in 30 days'], ['Sector', row?.sector ?? DASH]] as [string, ReactNode][] : [])], true)}
      {!row && <p className="note">Reading the screener…</p>}</Card>
    <div className="pair"><Signals key={c.symbol} symbol={c.symbol} desk={desk} onAll={onSignals} />
    <Card title={`Option chain, ${shortDay(c.expiry)}`} sub="The strikes nearest the money. Choose another expiry above." right={<button className="btn" onClick={() => onGo(c.symbol, 'chain')}>See full option chain</button>}>
      {facts([['Future price', num(c.future?.ltp ?? c.forward), c.future ? `Expires ${day(c.future.expiry)}` : 'Implied by the options'], ['ATM IV', <>{pct(c.atm_iv)} {c.atm_iv_change != null && <small><Move v={c.atm_iv_change * 100} d={1} /></small>}</>, 'Volatility priced into the strike nearest the money, and its change in points since the previous close'],
        ['IVP', ivp == null ? DASH : <>{num(ivp * 100, 0)} <small>{ivp < 0.25 ? 'Low' : ivp <= 0.75 ? 'Medium' : 'High'}</small></>, 'Share of the past year’s days with a lower volatility'], ['Lot size', num(lot, 0)], ['PCR', num(c.pcr_oi), 'PE open interest divided by CE open interest, for this expiry'],
        ['Max pain', <>{strike(c.max_pain)} {gap != null && Math.abs(gap) >= 0.0005 && <span className={`tag ${gap > 0 ? 'up' : 'dn'}`} title="Max pain above the price is commonly read as bullish and below it as bearish. It is a weak guide.">{gap > 0 ? 'Bullish' : 'Bearish'}</span>} {gap != null && <small>{Math.abs(gap) < 0.0005 ? 'at the price' : `${pct(Math.abs(gap))} ${gap > 0 ? 'above' : 'below'} the price`}</small>}</>, 'The expiry price at which option buyers together collect the least']], true)}
      <div className="scroll"><table className="chain v-ltp small-chain"><thead><tr><th scope="col">CE LTP</th><th scope="col">CE OI</th><th scope="col" className="k">Strike</th><th scope="col" className="p">PE OI</th><th scope="col" className="p">PE LTP</th></tr></thead>
        <tbody>{rows.map(r => <tr key={r.strike} className={[r.strike === c.atm_strike && 'atm', r.strike < c.forward ? 'itm-call' : 'itm-put'].filter(Boolean).join(' ')}><td className="c"><b>{num(r.call?.ltp)}</b></td>{oiCell(r.call, 'c')}<th scope="row">{strike(r.strike)}</th>{oiCell(r.put, 'p')}<td className="p"><b>{num(r.put?.ltp)}</b></td></tr>)}</tbody></table></div></Card></div>
  </>
}
