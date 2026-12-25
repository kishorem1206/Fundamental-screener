/** Open F&O positions of the Kite account, read only: P&L, groups, limits, Greeks and an analysis window. */
import { useExplain } from '../../insights/useExplain'
import { NeedsLogin } from './broker'
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { again, api, CHARGE_PARTS, type Chain, type HeldShare, type HeldBook, type HeldRow, type Leg, type Margin, type Underlier } from './api'
import { LegTables, StrikeIvs, Tabs, useMargin, usePayoff } from './Analysis'
import { type Desk } from './desk'
import { Info, Money, OrderList, Tick, Trio, useFacts, useStored, useTicks, type Ticks } from './Drafts'
import { clock, DASH, exposure, num, pct, rupees, shortDay, signedPct, signedRupees } from './format'
import { icons } from './icons'
import { contractName, isOpen, legsFromPositions, newId, sum, type Held, type Sum } from './portfolios'
import { AskName, Card, Confirm, Dialog, Menu, Pct, Seg, useDismiss } from './ui'

const REFRESH_MS = 10_000
const plural = (n: number, one: string) => `${n} ${n === 1 ? one : `${one}s`}`
const manualId = (symbol: string) => `manual ${symbol}`
/** Sums with the P&L typed in by hand counted as booked. */
const plus = (s: Sum, manual: number): Sum => ({ ...s, booked: s.booked + manual, total: s.total == null ? null : s.total + manual })

const FIELDS = { avg: 'Avg', ltp: 'LTP', booked: 'Booked', unbooked: 'Unbooked', total: 'Total P&L' } as const
type Field = keyof typeof FIELDS
const usual = { decay: true, manual: true, lots: false, hidden: [] as Field[], fno: true, shares: false }
type Look = typeof usual
function useLook(): [Look, (c: Partial<Look>) => void] {
  const [look, setLook] = useState<Look>(() => { try { return { ...usual, ...JSON.parse(localStorage.getItem('fno:held-look') ?? '{}') } } catch { return usual } })
  return [look, c => { const next = { ...look, ...c }; localStorage.setItem('fno:held-look', JSON.stringify(next)); setLook(next) }]
}

function Settings({ look, set }: { look: Look; set: (c: Partial<Look>) => void }) {
  const [open, setOpen] = useState(false), box = useDismiss(open, () => setOpen(false))
  const check = (label: string, on: boolean, go: (v: boolean) => void, role?: 'switch') => <label className="check"><input type="checkbox" role={role} checked={on} onChange={e => go(e.target.checked)} />{label}</label>
  return <div className="menu look" ref={box}><button className="btn" aria-expanded={open} aria-label="What to show" title="What to show" onClick={() => setOpen(!open)}>{icons.gear}</button>
    {open && <div className="pop" role="group" aria-label="What to show">{check('Show total decay', look.decay, decay => set({ decay }), 'switch')}<h3>Table</h3>{check('Show manual P&L', look.manual, manual => set({ manual }), 'switch')}{check('Lots instead of quantity', look.lots, lots => set({ lots }), 'switch')}
      <h3>Columns</h3>{(Object.keys(FIELDS) as Field[]).map(k => <div key={k}>{check(FIELDS[k], !look.hidden.includes(k), v => set({ hidden: v ? look.hidden.filter(x => x !== k) : [...look.hidden, k] }))}</div>)}
      <h3>Type</h3>{check('Futures and options', look.fno, fno => set({ fno }))}{check('Intraday equity', look.shares, shares => set({ shares }))}</div>}</div>
}

const unbookedOf = (x: HeldShare) => x.quantity ? x.last == null ? null : (x.last - x.average) * x.quantity : 0
/** Shares traded for the day. Only their P&L is shown: they are not part of any payoff. */
function Shares({ rows, look }: { rows: HeldShare[]; look: Look }) {
  const show = (k: Field) => !look.hidden.includes(k), total = rows.reduce((a, x) => a + x.booked + (unbookedOf(x) ?? 0), 0)
  return <Card title="Intraday equity" sub="Shares bought or sold for the day (MIS). They are not counted in the F&O totals." right={<b><Money v={total} /></b>}>{!rows.length ? <p className="empty">No intraday trades in shares today.</p> : <div className="scroll"><table className="plain"><thead><tr><th scope="col">Name</th><th scope="col">Qty</th>{show('avg') && <th scope="col">Avg</th>}{show('ltp') && <th scope="col">LTP</th>}{show('booked') && <th scope="col">Booked</th>}{show('unbooked') && <th scope="col">Unbooked</th>}{show('total') && <th scope="col">P&L</th>}</tr></thead>
    <tbody>{rows.map(x => { const u = unbookedOf(x); return <tr key={x.symbol} className={x.quantity ? undefined : 'closed'}><th scope="row">{x.symbol}{!x.quantity && <span className="tag">Closed</span>}</th><td>{num(x.quantity, 0)}</td>{show('avg') && <td>{x.quantity ? num(x.average) : DASH}</td>}{show('ltp') && <td>{num(x.last)}</td>}{show('booked') && <td><Money v={x.booked} /></td>}{show('unbooked') && <td><Money v={u} /></td>}{show('total') && <td><b><Money v={u == null ? null : x.booked + u} /></b></td>}</tr> })}</tbody></table></div>}</Card>
}

function useHeld(kite: boolean) {
  const [got, setGot] = useState<{ b: HeldBook; at: string } | null>(null), [error, setError] = useState('')
  useEffect(() => {
    if (!kite) return
    const abort = new AbortController()
    let timer = 0, wait = REFRESH_MS
    const load = () => {
      if (document.hidden) { timer = window.setTimeout(load, 2000); return }
      api.held(abort.signal).then(b => { wait = again(b, REFRESH_MS); setGot({ b, at: new Date().toISOString() }); setError('') }).catch(e => { if (!abort.signal.aborted) setError((e as Error).message) })
        .finally(() => { if (!abort.signal.aborted) timer = window.setTimeout(load, wait) })
    }
    load()
    return () => { abort.abort(); clearTimeout(timer) }
  }, [kite])
  return { got, error }
}

/** The first expiry's chain, refreshed while the window is open. */
function useChain(symbol: string, expiry: string) {
  const [c, setC] = useState<Chain | null>(null), [error, setError] = useState('')
  useEffect(() => {
    const abort = new AbortController()
    let timer = 0
    const load = () => api.chain(symbol, expiry, abort.signal).then(x => { setC(x); setError(''); if (x.live) timer = window.setTimeout(load, again(x, REFRESH_MS)) }).catch(e => { if (!abort.signal.aborted) { setError((e as Error).message); timer = window.setTimeout(load, REFRESH_MS) } })
    load()
    return () => { abort.abort(); clearTimeout(timer) }
  }, [symbol, expiry])
  return { c, error }
}

const Limit = ({ v, known }: { v: number | null | undefined; known: boolean }) => !known ? <>{DASH}</> : v == null ? <>Unlimited</> : <Money v={v} />

function Analyse({ symbol, u, rows, manual, ticks, kite, onBuilder, onClose }: { symbol: string; u: Underlier; rows: HeldRow[]; manual: number | null; ticks: Ticks; kite: boolean; onBuilder: () => void; onClose: () => void }) {
  const [counted, setCounted] = useState(true), [only, setOnly] = useState('all')
  const expiries = [...new Set(rows.map(r => r.expiry))].sort(), seen = rows.filter(r => only === 'all' || r.expiry === only), on = seen.filter(r => ticks.on(r.key)), open = on.filter(isOpen)
  const first = [...rows.filter(isOpen).map(r => r.expiry)].sort()[0] ?? expiries[0], { c, error } = useChain(symbol, first)
  const key = JSON.stringify(open.map(r => [r.key, r.qty, r.avg])), legs = useMemo<Leg[]>(() => legsFromPositions(open).map((l, id) => ({ ...l, id })), [key]) // eslint-disable-line react-hooks/exhaustive-deps
  const w = usePayoff(c, symbol, legs, u.forwards), margin = useMargin(symbol, w, kite), r = w.result, own = manual != null && ticks.on(manualId(symbol)) ? manual : 0
  const s = plus(sum(on, false), own), booked = Math.round(s.booked * 100) / 100, { set } = w
  useEffect(() => { set({ charged: false }) }, [set])
  useEffect(() => { set({ booked: counted ? booked : 0 }) }, [set, counted, booked, key])
  const now = counted ? s.total : s.unbooked, known = !!r, left = (a: number | null | undefined, b: number | null) => (a == null || b == null ? null : Math.max(0, a - b))
  const figure = (k: string, v: ReactNode, hint?: string) => <div title={hint}><dt>{k}</dt><dd>{v}</dd></div>
  return <Dialog wide title={`Analyse ${symbol}`} onClose={onClose} foot={<><span className="grow mut">Nothing here is sent to your broker.</span><button className="btn dark" disabled={!open.length} onClick={onBuilder}>Do more in Strategy</button></>}>
    <div className="analyse"><div className="stack"><div className="r between"><span><b>{symbol} {num(u.spot)}</b> {u.prev_close && <Pct v={u.spot / u.prev_close - 1} d={2} />}</span><b><Money v={s.total} /></b></div>
      {expiries.length > 1 && <Seg label="Expiry" value={only} onChange={setOnly} options={[{ id: 'all', label: 'Show all' }, ...expiries.map(id => ({ id, label: shortDay(id) }))]} />}
      <ul className="picklist"><li><Tick ids={seen.map(x => x.key)} ticks={ticks} label="All positions" /><span className="grow mut">F&O instruments</span><span className="mut">P&L</span></li>
        {manual != null && <li><Tick ids={[manualId(symbol)]} ticks={ticks} label="Manual P&L" /><span className="grow">Manual P&L</span><b><Money v={manual} /></b></li>}
        {seen.map(x => <li key={x.key}><Tick ids={[x.key]} ticks={ticks} label={contractName(x)} /><span className="grow">{num(x.qty, 0)} × {contractName(x)}<small>{x.product}, average {num(x.avg)}, now {num(x.price)}</small></span><b><Money v={sum([x], false).total} /></b></li>)}</ul></div>
      <div className="stack mid"><dl className="trio spread">{figure('Max profit', <Limit v={r?.max_profit} known={known} />)}{figure('Profit left', !known ? DASH : r!.max_profit == null ? 'Unlimited' : rupees(left(r!.max_profit, now)), 'How much more this can still make')}
          {figure('Max loss', <Limit v={r?.max_loss} known={known} />)}{figure('Loss left', !known ? DASH : r!.max_loss == null ? 'Unlimited' : rupees(left(now, r!.max_loss)), 'How much it can still lose from here')}</dl>
        <div className="r wrap switches"><label className="check" title="Adds profit or loss already taken, and manual P&L, to every figure"><input type="checkbox" role="switch" checked={counted} onChange={e => setCounted(e.target.checked)} />Add booked P&L</label><label className="check"><input type="checkbox" role="switch" checked={w.tune.charged} onChange={e => set({ charged: e.target.checked })} />Take off charges</label></div>
        {(error || w.error) && <p className="error" role="alert">{error || w.error}</p>}
        {c && r ? <Tabs c={c} w={w} r={r} margin={margin} height={280} /> : <p className="empty">{open.length ? 'Working it out…' : on.length ? 'Everything ticked is closed, so its result can’t change any more.' : 'Tick a position to work it out.'}</p>}</div>
      <div className="stack">{c && r && <><Summary c={c} r={r} open={open} /><h3>Greeks</h3><LegTables w={w} r={r} kind="greeks" total /><h3>IV of each strike</h3><StrikeIvs w={w} /></>}</div></div></Dialog>
}

function Summary({ c, r, open }: { c: Chain; r: NonNullable<ReturnType<typeof usePayoff>['result']>; open: HeldRow[] }) {
  const [turned, setTurned] = useState(false), gain = r.max_profit, loss = r.max_loss == null ? null : -r.max_loss, ratio = gain == null || loss == null || gain <= 0 || loss <= 0 ? null : turned ? loss / gain : gain / loss
  const options = open.filter(x => x.right !== 'FUT'), own = options.reduce((a, x) => a + x.qty * Math.max(0, x.right === 'CE' ? c.spot - x.strike : x.strike - c.spot), 0)
  const worth = options.every(x => x.price != null) ? options.reduce((a, x) => a + x.qty * x.price!, 0) : null
  const evens = (list: number[]) => list.length ? list.map(b => `${num(b, 0)} (${signedPct(b / c.spot - 1)})`).join(', ') : 'None'
  return <><h3>Summary</h3><ul className="levels">{([['Break-even at expiry', evens(r.breakevens)], [`Break-even on ${shortDay(r.when)}`, evens(r.target_breakevens)], ['Reward / risk', <>{ratio == null ? 'Not defined' : `${num(ratio)} to 1`} <button className="btn mini" aria-pressed={turned} onClick={() => setTurned(!turned)} aria-label="Show risk against reward">1/x</button></>],
    ['Chance of profit', pct(r.prob_profit, 0)], ['Time value', worth == null ? DASH : rupees(worth - own)], ['Intrinsic value', rupees(own)]] as [string, ReactNode][]).map(([k, v]) => <li key={k}><span className="grow mut">{k}</span><b>{v}</b></li>)}</ul></>
}

type SortKey = 'name' | 'booked' | 'unbooked' | 'total'
interface BookProps {
  symbol: string; u: Underlier | undefined; rows: HeldRow[]; closed: boolean; ticks: Ticks; kite: boolean; desk: Desk; look: Look; group?: string // set where one group is shown
  onBuilder: (symbol: string, rows: Held[], u: Underlier | undefined) => void; onSymbol: (symbol: string) => void; draftMenu: (name: string, rows: HeldRow[]) => { label: string; go: () => void }[]
}

function Book({ symbol, u, rows, closed, ticks, kite, desk, look, group, onBuilder, onSymbol, draftMenu }: BookProps) {
  const [only, setOnly] = useState('all'), [sort, setSort] = useState<{ key: SortKey; down: boolean }>({ key: 'name', down: false })
  const [ask, setAsk] = useState<'analyse' | 'info' | 'exit' | 'manual' | 'group' | null>(null), close = () => setAsk(null), [freed, setFreed] = useState<{ key: string; m: Margin | string | null } | null>(null)
  const show = (k: Field) => !look.hidden.includes(k), blank = 1 + (['avg', 'ltp', 'booked', 'unbooked'] as Field[]).filter(show).length
  const manual = group != null || !look.manual ? null : desk.doc?.manual[symbol] ?? null, own = manual != null && ticks.on(manualId(symbol)) ? manual : 0
  const expiries = [...new Set(rows.map(r => r.expiry))].sort(), seen = rows.filter(r => (only === 'all' || r.expiry === only) && (closed || r.qty))
  const on = seen.filter(r => ticks.on(r.key)), open = on.filter(isOpen), s = plus(sum(on, false), own), facts = useFacts(symbol, u, open, { charged: false, booked: Math.round(s.booked * 100) / 100 }), r = facts.r
  const limit = (v: number | null | undefined) => !open.length ? <Money v={on.length ? s.booked : null} /> : <Limit v={v} known={!!r} />
  const by = (x: HeldRow) => { const m = sum([x], false); return sort.key === 'booked' ? m.booked : sort.key === 'unbooked' ? m.unbooked ?? 0 : m.total ?? 0 }
  const shown = sort.key === 'name' ? (sort.down ? [...seen].reverse() : seen) : [...seen].sort((a, b) => (by(a) - by(b)) * (sort.down ? -1 : 1))
  const head = (key: SortKey, title: string) => <button className="sort" aria-pressed={sort.key === key} onClick={() => setSort({ key, down: sort.key === key ? !sort.down : key !== 'name' })}>{title}{sort.key === key && (sort.down ? ' ↓' : ' ↑')}</button>
  const act = (icon: ReactNode, label: string, go: () => void, off = false, hint?: string) => <button className="act" disabled={off} title={hint} onClick={go}>{icon}{label}</button>
  const legs = JSON.stringify(open.map(x => [x.key, x.qty])), funds = freed?.key === legs ? freed.m : undefined
  const free = () => { setFreed({ key: legs, m: null }); api.margin(symbol, legsFromPositions(open).map((l, id) => ({ ...l, id })), new AbortController().signal).then(m => setFreed({ key: legs, m })).catch(e => setFreed({ key: legs, m: (e as Error).message })) }
  const decay = r && r.legs.length === open.length ? r.legs.reduce((a, l, i) => a + l.decay * Math.abs(open[i].qty), 0) : null
  const put = (id: string | null, name = '') => desk.change(d => ({ ...d, groups: [...d.groups.map(g => ({ ...g, keys: g.id === id ? [...new Set([...g.keys, ...on.map(x => x.key)])] : g.keys })), ...(id ? [] : [{ id: newId(), name, keys: on.map(x => x.key) }])] }))
  const groups = desk.doc?.groups ?? [], list = (icon: ReactNode, label: string, items: { label: string; go: () => void }[], off: boolean) => off ? act(icon, label, () => {}, true) : <div className="act-menu"><Menu label={label} button={<>{icon}{label}</>} items={items} /></div>
  return <section className="card strat" id={`held-${group ?? ''}${symbol}`} aria-label={`${symbol} positions`}><div className="strat-body"><div>
    <div className="r wrap"><h2>{symbol}</h2><b>{num(u?.spot)}</b>{u?.prev_close && <Pct v={u.spot / u.prev_close - 1} d={2} />}<button className="btn mini" onClick={() => onSymbol(symbol)} title={`Open the ${symbol} price chart`} aria-label={`Open the ${symbol} price chart`}>{icons.chart}</button><button className="btn mini" onClick={() => setAsk('info')}>Info</button></div>
    <p className="under-facts"><span>Break-even <b>{r ? r.breakevens.length ? r.breakevens.map(b => `${num(b, 0)} (${signedPct(b / u!.spot - 1)})`).join(', ') : 'None' : DASH}</b></span></p>
    <dl className="trio spread"><div><dt>Total P&L</dt><dd><Money v={s.total} /></dd></div><div title="Taken today, with manual P&L"><dt>Booked</dt><dd><Money v={s.booked} /></dd></div><div><dt>Unbooked</dt><dd><Money v={s.unbooked} /></dd></div><div title="At the first expiry, with booked P&L, before charges"><dt>Max profit</dt><dd>{limit(r?.max_profit)}</dd></div><div title="At the first expiry, with booked P&L, before charges"><dt>Max loss</dt><dd>{limit(r?.max_loss)}</dd></div>
      <div title="About what the broker would free if the ticked positions were closed. From Kite’s calculator, counting these positions alone."><dt>Funds released</dt><dd>{typeof funds === 'object' && funds ? rupees(funds.final) : <button className="link" disabled={!open.length || funds === null} onClick={free}>{funds === null ? 'Asking…' : 'View funds'}</button>}</dd></div></dl>
    {(facts.error || typeof funds === 'string') && <p className="error" role="alert">{facts.error ?? (funds as string)}</p>}
    <Seg label={`${symbol} expiry`} value={only} onChange={setOnly} options={[{ id: 'all', label: 'Show all' }, ...expiries.map(id => ({ id, label: shortDay(id) }))]} />
    <div className="scroll"><table className="plain"><thead><tr><th scope="col" className="r"><Tick ids={seen.map(x => x.key)} ticks={ticks} label={`All ${symbol} positions`} />{head('name', 'Name')}</th><th scope="col">{look.lots ? 'Lots' : 'Qty'}</th>{show('avg') && <th scope="col">Avg</th>}{show('ltp') && <th scope="col">LTP</th>}{show('booked') && <th scope="col">{head('booked', 'Booked')}</th>}{show('unbooked') && <th scope="col">{head('unbooked', 'Unbooked')}</th>}{show('total') && <th scope="col">{head('total', 'P&L')}</th>}</tr></thead>
      <tbody>{group == null && look.manual && <tr className={ticks.on(manualId(symbol)) ? undefined : 'off'}><th scope="row"><span className="r"><Tick ids={manual == null ? [] : [manualId(symbol)]} ticks={ticks} label={`Manual P&L of ${symbol}`} />Manual P&L</span></th>{Array.from({ length: show('total') ? blank : blank - 1 }, (_, i) => <td key={i} className="mut">{DASH}</td>)}<td>{manual == null ? <button className="link" disabled={!desk.doc} onClick={() => setAsk('manual')}>Add P&L</button> : <button className="name" title="Change it" onClick={() => setAsk('manual')}><Money v={manual} /></button>}</td></tr>}
        {shown.map(x => { const m = sum([x], false); return <tr key={x.key} className={!ticks.on(x.key) ? 'off' : x.qty ? undefined : 'closed'}><th scope="row"><span className="r"><Tick ids={[x.key]} ticks={ticks} label={contractName(x)} /><span className="tag product" title={x.product === 'NRML' ? 'Held overnight' : x.product === 'MIS' ? 'Closed by the broker the same day' : undefined}>{x.product}</span>{contractName(x)}{!x.qty && <span className="tag">Closed</span>}</span></th>
          <td>{look.lots ? num(x.qty / x.lot_size, x.qty % x.lot_size ? 2 : 0) : num(x.qty, 0)}</td>{show('avg') && <td>{num(x.avg)}</td>}{show('ltp') && <td title={x.note ?? undefined}>{num(x.price)}{x.note && ' *'}</td>}{show('booked') && <td><Money v={m.booked} /></td>}{show('unbooked') && <td><Money v={m.unbooked} /></td>}{show('total') && <td><b><Money v={m.total} /></b></td>}</tr> })}</tbody></table></div>
    {!seen.length && <p className="empty">Only closed positions here. Turn on “Closed positions” to see them.</p>}
  </div><div className="acts"><button className="btn dark act-main" disabled={!u || !on.length} onClick={() => setAsk('analyse')}>{icons.chart}Analyse</button>
    {act(icons.strategy, 'Open in builder', () => onBuilder(symbol, open, u), !open.length)}
    {act(icons.exit, `Exit list (${open.length})`, () => setAsk('exit'), !open.length, 'What to enter in Kite to close the ticked positions')}
    {list(icons.folder, 'Add to group', [...groups.filter(g => g.id !== group).map(g => ({ label: g.name, go: () => put(g.id) })), { label: 'New group', go: () => setAsk('group') }], !on.length || !desk.doc)}
    {group && act(icons.trash, 'Take out of group', () => desk.change(d => ({ ...d, groups: d.groups.map(g => (g.id === group ? { ...g, keys: g.keys.filter(k => !on.some(x => x.key === k)) } : g)) })), !on.length)}
    {list(icons.drafts, 'Add to drafts', draftMenu(symbol, open), !open.length)}
    <ul className="levels">{([['Delta', open.length ? <>{exposure(s.delta)} <small>({num(s.delta / open[0].lot_size, 2)} FUT)</small></> : null, 'Change in value if the price rises 1 point, and how many lots of the future move the same'], ['Gamma', open.length ? num(s.gamma, 2) : null, 'Change in delta if the price rises 1 point'], ['Vega', open.length ? exposure(s.vega) : null, 'Change in value if volatility rises 1 point'],
      ['Theta', open.length ? exposure(s.theta) : null, 'Change in value per day at this moment'], ['Decay', decay == null ? null : exposure(decay), 'Change in value over the next whole day, if the price and volatility don’t change']] as [string, ReactNode, string][]).map(([k, v, hint]) => <li key={k} title={hint}><span className="grow mut">{k}</span><b>{v ?? DASH}</b></li>)}</ul></div></div>
    {ask === 'analyse' && u && <Analyse symbol={symbol} u={u} rows={closed ? rows : rows.filter(x => x.qty)} manual={manual} ticks={ticks} kite={kite} onClose={close} onBuilder={() => onBuilder(symbol, open, u)} />}
    {ask === 'info' && <Info symbol={symbol} onClose={close} />}
    {ask === 'exit' && <OrderList exit rows={open} onClose={close} />}
    {ask === 'group' && <AskName title="New group" initial="" action="Create" onClose={close} onSave={name => { put(null, name); close() }} />}
    {ask === 'manual' && <ManualBox symbol={symbol} start={manual} onClose={close} onSave={v => { desk.change(d => { const { [symbol]: _, ...rest } = d.manual; return { ...d, manual: v == null ? rest : { ...rest, [symbol]: v } } }); close() }} />}
  </section>
}

function ManualBox({ symbol, start, onSave, onClose }: { symbol: string; start: number | null; onSave: (v: number | null) => void; onClose: () => void }) {
  const [v, setV] = useState(start == null ? '' : String(start)), n = Number(v), ok = v !== '' && Number.isFinite(n) && Math.abs(n) <= 1e10
  return <Dialog title={`Manual P&L of ${symbol}`} onClose={onClose}><form onSubmit={e => { e.preventDefault(); if (ok) onSave(n) }}><p className="note">Profit or loss Kite does not show here, such as from earlier days. Use minus for a loss. It stays until you remove it.</p>
    <input className="input name-box" type="number" step="any" value={v} onChange={e => setV(e.target.value)} aria-label="Rupees" placeholder="Rupees" /><div className="r end">{start != null && <button type="button" className="btn bad" onClick={() => onSave(null)}>Remove</button>}<span className="grow" /><button type="button" className="btn" onClick={onClose}>Cancel</button><button className="btn dark" disabled={!ok}>Save</button></div></form></Dialog>
}

function Charges({ rows, onClose }: { rows: HeldRow[]; onClose: () => void }) {
  const paid = rows.filter(r => r.charges), total = sum(rows, false).charges, parts = Object.keys(CHARGE_PARTS) as (keyof typeof CHARGE_PARTS)[]
  return <Dialog title="Charges today" onClose={onClose}>{!paid.length ? <p className="empty">Nothing in this list was traded today.</p> : <><dl className="bill">{parts.map(k => <div key={k}><dt>{CHARGE_PARTS[k]}</dt><dd>{rupees(paid.reduce((a, r) => a + r.parts[k], 0), 2)}</dd></div>)}<div className="total"><dt>Total charges</dt><dd>{rupees(total, 2)}</dd></div></dl><h3>By position</h3><table className="plain"><thead><tr><th scope="col">Position</th><th scope="col">Charges</th></tr></thead><tbody>{paid.map(r => <tr key={r.key}><th scope="row">{r.symbol} {contractName(r)}</th><td>{rupees(r.charges, 2)}</td></tr>)}</tbody></table></>}
    <p className="note">An estimate for what was bought and sold today. It counts one buy order and one sell order for each contract, so more orders cost more. Your contract note has the exact figure. P&L on this page is before charges.</p></Dialog>
}

export default function PositionsPage({ kite, configured, onBuilder, onSymbol, draftMenu, desk }: { kite: boolean; configured: boolean } & Pick<BookProps, 'onBuilder' | 'onSymbol' | 'draftMenu' | 'desk'>) {
  const { got, error } = useHeld(kite), [look, setLook] = useLook(), ticks = useTicks(), [closed, setClosed] = useStored('held-show-closed', true), [view, setView] = useState<'positions' | 'groups'>('positions')
  const [ask, setAsk] = useState<{ kind: 'charges' } | { kind: 'new' } | { kind: 'rename' | 'remove'; id: string; name: string } | null>(null), close = () => setAsk(null)
  const [funds, setFunds] = useState<string | null>(null), [copied, setCopied] = useState('')
  const change = desk.change, removeGroup = useCallback((id: string) => change(d => ({ ...d, groups: d.groups.filter(g => g.id !== id) })), [change])
  // rows that are hidden or not ticked are in none of the page's totals
  const left = got?.b.rows.filter(r => (!closed && !r.qty) || !ticks.on(r.key)).map(r => r.key)
  useExplain('fno.my.positions', kite && left && look.fno ? { off: left.sort() } : null)
  if (!kite) return <main className="full"><Card title="Positions" sub="Your open F&O positions from Kite, with P&L, limits and Greeks."><NeedsLogin configured={configured} what="positions" /><p className="note">The app only reads them. It can’t place, change or close anything, and it keeps no copy of quantities or prices.</p></Card></main>
  if (!got) return <main className="full"><Card><p className={error ? 'error' : 'empty'}>{error || 'Reading your positions…'}</p></Card></main>
  const rows = look.fno ? got.b.rows : [], visible = closed ? rows : rows.filter(r => r.qty), symbols = [...new Set(visible.map(r => r.symbol))], doc = desk.doc, groups = doc?.groups ?? []
  const manualOf = (s: string) => (doc && look.manual && ticks.on(manualId(s)) ? doc.manual[s] ?? 0 : 0), on = visible.filter(r => ticks.on(r.key))
  const worth = (s: string) => plus(sum(on.filter(r => r.symbol === s), false), manualOf(s)), total = plus(sum(on, false), view === 'positions' ? symbols.reduce((a, s) => a + manualOf(s), 0) : 0)
  const inGroup = (g: { keys: string[] }) => visible.filter(r => g.keys.includes(r.key)), loose = visible.filter(r => !groups.some(g => g.keys.includes(r.key)))
  const books = (list: HeldRow[], group?: string) => [...new Set(list.map(r => r.symbol))].map(symbol => <Book key={(group ?? '') + symbol} symbol={symbol} u={got.b.underlyings[symbol]} rows={(group != null ? list : rows).filter(r => r.symbol === symbol)} closed={closed} ticks={ticks} kite={kite} desk={desk} look={look} group={group} onBuilder={onBuilder} onSymbol={onSymbol} draftMenu={draftMenu} />)
  const text = [`P&L at ${clock(got.at)}: ${signedRupees(Math.round(total.total ?? total.booked))}`, ...symbols.map(s => `${s}: ${signedRupees(Math.round(worth(s).total ?? worth(s).booked))}`)].join('\n')
  const problems = [error, desk.error, ...got.b.errors].filter(Boolean)
  const jump = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  return <><main>{problems.length > 0 && <div className="notice bad" role="alert"><span>{problems.join(' ')}</span></div>}
    {!look.fno ? null : !visible.length ? <Card title="Positions"><p className="empty">{rows.length ? 'Everything was closed today. Turn on “Closed positions” to see it.' : 'You have no F&O positions in the symbols this app covers.'}</p></Card>
      : view === 'positions' ? books(visible) : <>{groups.map(g => { const mine = inGroup(g); return <div key={g.id} className="stack" id={`group-${g.id}`}><div className="r wrap group-head"><h2>{g.name}</h2><b><Money v={sum(mine.filter(r => ticks.on(r.key)), false).total} /></b><span className="grow" /><Menu label={`Options for ${g.name}`} items={[{ label: 'Rename', go: () => setAsk({ kind: 'rename', id: g.id, name: g.name }) }, { label: 'Delete group', bad: true, go: () => setAsk({ kind: 'remove', id: g.id, name: g.name }) }]} /></div>
        {mine.length ? books(mine, g.id) : <Card><p className="empty">None of its positions are open or were closed today.</p></Card>}</div> })}
        {loose.length > 0 && <div className="stack" id="group-none"><div className="r wrap group-head"><h2>Not in a group</h2></div>{books(loose, '')}</div>}</>}
    {look.shares && <Shares rows={closed ? got.b.shares : got.b.shares.filter(x => x.quantity)} look={look} />}{!look.fno && !look.shares && <Card title="Positions"><p className="empty">Both types are switched off. Turn one on with the settings button.</p></Card>}
    <p className="note foot">{got.b.others > 0 && `${got.b.others} open ${got.b.others === 1 ? 'position is' : 'positions are'} in contracts this app does not cover. `}Read from Kite at {clock(got.at)}, before charges. This app can’t place orders. Not investment advice.</p></main>
    <aside><Card><Seg blue label="Show" value={view} onChange={setView} options={[{ id: 'positions', label: 'Positions' }, { id: 'groups', label: 'Groups' }]} /><div className="held-sum"><Trio s={total} /></div>
        <ul className="levels">{look.decay && <li title="What the open positions gain or lose as one day passes, if nothing else changes"><span className="grow mut">Total decay per day</span><b><Money v={on.some(isOpen) ? total.theta : 0} /></b></li>}
          <li><span className="grow mut">Free funds</span>{funds ? <b>{funds}</b> : <button className="link" onClick={() => { setFunds('Asking…'); api.funds(new AbortController().signal).then(f => setFunds(rupees(f.available))).catch(e => setFunds((e as Error).message)) }}>View funds</button>}</li></ul>
        <div className="r wrap"><button className="btn" onClick={() => setAsk({ kind: 'charges' })}>Charges</button><button className="btn" onClick={() => navigator.clipboard.writeText(text).then(() => setCopied('Copied'), () => setCopied('Copying was blocked'))}>Copy P&L</button><Settings look={look} set={setLook} /><span className="mut" role="status">{copied}</span></div>
        <label className="check"><input type="checkbox" role="switch" checked={closed} onChange={e => setClosed(e.target.checked)} />Closed positions</label></Card>
      {view === 'positions' ? <Card title="Underlyings"><ul className="picklist">{symbols.map(s => { const mine = visible.filter(r => r.symbol === s), u = got.b.underlyings[s]; return <li key={s}><Tick ids={[...mine.map(r => r.key), ...(look.manual && doc?.manual[s] != null ? [manualId(s)] : [])]} ticks={ticks} label={`Count ${s}`} /><button className="grow" onClick={() => jump(`held-${s}`)}>{s} {num(u?.spot)}<small>{mine.filter(r => ticks.on(r.key)).length} of {plural(mine.length, 'position')} ticked</small></button><b><Money v={worth(s).total} /></b></li> })}</ul></Card>
        : <Card title="Groups" right={<button className="btn" disabled={!doc} onClick={() => setAsk({ kind: 'new' })}>New group</button>}>{!groups.length ? <p className="note">Put positions that belong together in a group, for example the parts of one spread. Tick them, then press Add to group.</p>
          : <ul className="picklist">{groups.map(g => { const mine = inGroup(g); return <li key={g.id}><Tick ids={mine.map(r => r.key)} ticks={ticks} label={`Count ${g.name}`} /><button className="grow" onClick={() => jump(`group-${g.id}`)}>{g.name}<small>{plural(mine.length, 'position')}</small></button><b><Money v={sum(mine.filter(r => ticks.on(r.key)), false).total} /></b></li> })}</ul>}</Card>}</aside>
    {ask?.kind === 'charges' && <Charges rows={on} onClose={close} />}
    {ask?.kind === 'new' && <AskName title="New group" initial="" action="Create" onClose={close} onSave={name => { change(d => ({ ...d, groups: [...d.groups, { id: newId(), name, keys: [] }] })); close() }} />}
    {ask?.kind === 'rename' && <AskName title="Rename group" initial={ask.name} action="Rename" onClose={close} onSave={name => { change(d => ({ ...d, groups: d.groups.map(g => (g.id === ask.id ? { ...g, name } : g)) })); close() }} />}
    {ask?.kind === 'remove' && <Confirm title={`Delete ${ask.name}?`} action="Delete group" onClose={close} onYes={() => { removeGroup(ask.id); close() }}>Only the group goes. The positions in Kite stay as they are.</Confirm>}</>
}
