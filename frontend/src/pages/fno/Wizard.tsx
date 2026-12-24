/** Say where the price will be and when: every single option and small spread that would gain, with what it risks. */
import { useExplain } from '../../insights/useExplain'
import { Fragment, useEffect, useMemo, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { api, type CalendarData, type Chain, type Leg, type Margin, type Payoff, type WizardTrade, type WizardTrades, type WizardView } from './api'
import { useLoad } from './ChainInfo'
import { LineChart } from './charts'
import { Pager, type Desk } from './desk'
import { clock, compact, DASH, day, num, pct, rupees, shortDay, signedPct, signedRupees, strike, weekday } from './format'
import { icons } from './icons'
import { newId, type Held } from './portfolios'
import { Card, Menu } from './ui'

const VIEWS: Record<WizardView, string> = { above: 'Above', below: 'Below', between: 'Between' }
const today = () => new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' })
const daysTo = (d: string) => Math.max(0, Math.round((Date.parse(d) - Date.parse(today())) / 86_400_000))
const lakh = (v: number) => (v >= 1e5 ? `₹${num(v / 1e5, 2)}L` : rupees(Math.round(v / 100) * 100))
const share = (v: number) => signedPct(v, v < 0.05 ? 1 : 0)
const evens = (t: WizardTrade) => t.breakevens.map(b => num(b, 0)).join(' and ')
const idOf = (t: WizardTrade) => t.expiry + t.name + t.legs.map(l => l.side + l.strike).join()
const isSpread = (t: WizardTrade) => t.legs.length > 1
const label = (t: WizardTrade) => (isSpread(t) ? `${t.name}, ${shortDay(t.expiry)}` : `${shortDay(t.expiry)} ${strike(t.legs[0].strike)} ${t.name}`)
const kindOf = (t: WizardTrade) => (isSpread(t) ? t.name : `${t.tag === 'BUY' ? 'Buy' : 'Sell'} ${t.name}`)
const said = (w: WizardTrades) => `${w.symbol} ${w.view} ${strike(w.low)}${w.high != null ? ` and ${strike(w.high)}` : ''} on ${shortDay(w.day)}`

type Key = 'profit' | 'breakeven' | 'capital' | 'share' | 'loss' | 'chance'
const COLS: { key: Key; title: string; hint: string; of: (t: WizardTrade) => number }[] = [
  { key: 'profit', title: 'Profit', hint: 'For one lot, if the price is at your target on your date and volatility stays as it is. Before charges.', of: t => t.profit },
  { key: 'breakeven', title: 'Break-even', hint: 'Where the trade neither gains nor loses if it is held to expiry', of: t => t.breakevens[0] },
  { key: 'capital', title: 'Approx. capital', hint: 'About what a broker blocks for one lot. Open a row for the margin from Kite.', of: t => t.capital },
  { key: 'share', title: 'return', hint: 'Profit divided by capital', of: t => t.share },
  { key: 'loss', title: 'Max loss', hint: 'The most one lot can lose at expiry, before charges', of: t => t.loss ?? Infinity },
  { key: 'chance', title: 'Chance', hint: 'That the trade ends in profit at expiry, from today’s volatility. An estimate, not a forecast.', of: t => t.chance ?? -1 },
]
interface Limits { capital: string; loss: string; kind: string; expiry: string; limited: boolean }
const NONE: Limits = { capital: '', loss: '', kind: '', expiry: '', limited: false }

function EventsBar({ symbol, index, until, onAll }: { symbol: string; index: boolean; until: string; onAll: () => void }) {
  const got = useLoad<CalendarData>(() => api.calendar(), 'calendar'), [open, setOpen] = useState(false), from = today()
  if (typeof got === 'string') return <p className="note">The calendar could not be read: {got}</p>
  const inside = (d: string) => d >= from && d <= until
  const rows = !got ? [] : [
    ...(index ? [] : got.stocks.filter(s => s.symbol === symbol && inside(s.day)).map(s => ({ day: s.day, name: s.kind as string, detail: s.detail }))),
    ...got.economy.filter(e => e.impact === 'High' && !e.actual && inside(e.at.slice(0, 10))).map(e => ({ day: e.at.slice(0, 10), name: e.name, detail: [{ IN: 'India', US: 'US', CN: 'China' }[e.country], e.period].filter(Boolean).join(', ') })),
    ...got.holidays.filter(h => h.country === 'IN' && inside(h.day)).map(h => ({ day: h.day, name: h.name, detail: 'Market closed' })),
  ].sort((a, b) => a.day.localeCompare(b.day))
  return <Card label="Events" className="wizard-events"><button className="wizard-fold" aria-expanded={open} disabled={!rows.length} onClick={() => setOpen(!open)}>{icons.calendar}
    <span className="grow">{!got ? 'Looking for events…' : rows.length ? `${rows.length} ${rows.length === 1 ? 'event' : 'events'} that can affect your trade` : `No large event is announced up to ${shortDay(until)}`}</span>{rows.length > 0 && <i aria-hidden>{open ? '▴' : '▾'}</i>}</button>
    {open && <><ul className="levels">{rows.map((r, i) => <li key={i}><span className="when">{weekday(r.day)}</span><span className="grow">{r.name}{r.detail && <small> {r.detail}</small>}</span></li>)}</ul><button className="btn mini" onClick={onAll}>Open the calendar</button></>}</Card>
}

const heldOf = (symbol: string, t: WizardTrade): Held[] => t.legs.map(l => ({ symbol, right: l.right, strike: l.strike, expiry: t.expiry, lot_size: l.lot_size, qty: (l.side === 'BUY' ? 1 : -1) * l.lot_size, avg: l.price, iv: l.iv }))

function More({ w, t, kite, desk, draftMenu, onBuilder }: { w: WizardTrades; t: WizardTrade; kite: boolean; desk: Desk; draftMenu: (rows: Held[]) => { label: string; go: () => void }[]; onBuilder: (rows: Held[]) => void }) {
  const legs: Leg[] = t.legs.map((l, id) => ({ id, right: l.right, side: l.side, strike: l.strike, expiry: t.expiry, lots: 1, lot_size: l.lot_size, entry: l.price, iv: l.iv }))
  const r = useLoad<Payoff>(s => api.payoff({ symbol: w.symbol, spot: w.price, now: w.at, atm_iv: w.iv, forwards: w.forwards, legs: legs.map(({ id: _, ...l }) => l) }, s), idOf(t))
  const margin = useLoad<Margin | null>(s => (kite ? api.margin(w.symbol, legs, s) : Promise.resolve(null)), idOf(t) + kite)
  const [note, setNote] = useState(''), good = r && typeof r !== 'string' ? r : null, list = desk.doc?.lists[desk.doc.last]
  const copy = () => navigator.clipboard.writeText([...t.legs].sort((a, b) => a.side.localeCompare(b.side)).map(l => `${l.side} 1 lot (${l.lot_size}) ${w.symbol} ${shortDay(t.expiry)} ${strike(l.strike)} ${l.right} at ${num(l.price)}`).join('\n')).then(() => 'Copied', () => 'Copying was blocked').then(setNote)
  const watch = () => {
    desk.change(d => ({ ...d, lists: d.lists.map((l, i) => (i === d.last ? { ...l, items: [...l.items, { id: newId(), symbol: w.symbol, name: `${w.symbol} ${label(t)}`.slice(0, 80), legs: t.legs.map(l => ({ symbol: w.symbol, right: l.right, strike: l.strike, expiry: t.expiry, lots: l.side === 'BUY' ? 1 : -1, lot_size: l.lot_size })) }] } : l)) }))
    setNote(`Added to ${list!.name}`)
  }
  const drafts = draftMenu(heldOf(w.symbol, t))
  const facts: [string, ReactNode, string?][] = [
    ['Most you can make', t.most == null ? 'No limit' : <span className="up">{rupees(t.most)}</span>, 'At expiry, before charges'], ['Most you can lose', t.loss == null ? <span className="dn">No limit</span> : <span className="dn">{rupees(t.loss)}</span>, 'At expiry, before charges'],
    ['Chance of profit', good ? pct(good.prob_profit, 0) : DASH, 'At expiry, after charges, from today’s volatility. An estimate, not a forecast.'], ['Charges, in and out', good ? rupees(good.entry_charges + good.exit_charges) : DASH, 'Brokerage, STT, exchange fees, GST and stamp duty'],
    ['Margin from Kite', margin && typeof margin !== 'string' ? rupees(margin.initial) : <small>{typeof margin === 'string' ? margin : kite ? '…' : 'Log in to Kite to see it'}</small>, 'What the broker blocks while the trades go in'],
  ]
  return <div className="wizard-more"><div className="stack"><ul className="levels">{t.legs.map(l => <li key={l.right + l.strike}><span className={`tag ${l.side === 'BUY' ? 'up' : 'dn'}`}>{l.side}</span><span className="grow">{strike(l.strike)} {l.right} <span className="mut">1 lot of {l.lot_size}</span></span><b>{num(l.price)}</b></li>)}</ul>
    <dl className="facts">{facts.map(([k, v, hint]) => <div key={k} title={hint}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
    <div className="r wrap"><button className="btn dark" onClick={() => onBuilder(heldOf(w.symbol, t))}>{icons.strategy}Open in builder</button>{drafts.length > 0 && <Menu label="Add to drafts" button="Add to drafts" items={drafts} />}
      <button className="btn" disabled={!list} onClick={watch}>{icons.watchlist}Add to watchlist</button><button className="btn" onClick={copy} title="A list to type into your broker’s app. This app cannot place orders.">{icons.copy}Copy orders</button><span className="mut" role="status">{note}</span></div></div>
    <div>{typeof r === 'string' ? <p className="error" role="alert">{r}</p> : !good ? <p className="empty">Working out the payoff…</p> : <><h3>Profit or loss at expiry, after charges</h3><LineChart label="Profit or loss at expiry" height={220} zero xs={good.curve.map(p => p.underlying)} refs={[{ value: w.price, label: `Now ${num(w.price, 0)}` }, ...(w.high == null ? [{ value: w.low, label: 'Target' }] : [])]}
      series={[{ name: 'At expiry', color: 'var(--s1)', values: good.curve.map(p => p.at_expiry) }]} xFormat={v => num(v, 0)} yFormat={compact} tipFormat={v => signedRupees(v)} /></>}</div></div>
}

export default function Wizard({ symbol, index, c, expiries, kite, desk, notice, draftMenu, onBuilder, onCalendar }: {
  symbol: string; index: boolean; c: Chain | null; expiries: string[]; kite: boolean; desk: Desk; notice: ReactNode; draftMenu: (rows: Held[]) => { label: string; go: () => void }[]; onBuilder: (rows: Held[]) => void; onCalendar: () => void
}) {
  const [view, setView] = useState<WizardView>('above'), [low, setLow] = useState(''), [high, setHigh] = useState(''), [when, setWhen] = useState(''), [own, setOwn] = useState(false)
  const [w, setW] = useState<WizardTrades | null>(null), [error, setError] = useState(''), [busy, setBusy] = useState(false)
  const [show, setShow] = useState(false), [limits, setLimits] = useState<Limits>(NONE), [sort, setSort] = useState<{ key: Key; down: boolean }>({ key: 'profit', down: true })
  const [page, setPage] = useState(1), [size, setSize] = useState(50), [open, setOpen] = useState(''), asked = useRef<AbortController | null>(null)
  useEffect(() => () => asked.current?.abort(), [])
  // Start with the strikes on either side of the price and the first expiry at least a week away.
  const [down, up] = useMemo(() => { const k = c?.rows.map(r => r.strike) ?? []; return [k.filter(x => x <= c!.spot).at(-1), k.find(x => x > c!.spot)] }, [c])
  const first = expiries.find(e => daysTo(e) >= 7) ?? expiries.at(-1) ?? '', date = when || first
  const lowText = low || String((view === 'above' ? up : down) ?? ''), highText = high || String(up ?? '')

  const ask = async () => {
    asked.current?.abort()
    const abort = asked.current = new AbortController()
    setBusy(true); setError('')
    try {
      const got = await api.wizard({ symbol, view, low: lowText, day: date, ...(view === 'between' && { high: highText }) }, abort.signal)
      setW(got); setPage(1); setOpen('')
      setLimits(l => ({ ...l, expiry: got.expiries.includes(l.expiry) ? l.expiry : '', kind: got.trades.some(t => kindOf(t) === l.kind) ? l.kind : '' }))
    }
    catch (e) { if (!abort.signal.aborted) { setError((e as Error).message); setW(null) } }
    if (!abort.signal.aborted) setBusy(false)
  }
  const go = (e: FormEvent) => { e.preventDefault(); void ask() }
  const change = (x: Partial<Limits>) => { setLimits({ ...limits, ...x }); setPage(1) }
  const kinds = [...new Set(w?.trades.map(kindOf))]
  const rows = useMemo(() => {
    const of = COLS.find(x => x.key === sort.key)!.of
    return (w?.trades ?? []).filter(t => (!+limits.capital || t.capital <= +limits.capital) && (!+limits.loss || (t.loss != null && t.loss <= +limits.loss)) && (!limits.limited || t.legs.some(l => l.side === 'BUY'))
      && (!limits.expiry || t.expiry === limits.expiry) && (!limits.kind || kindOf(t) === limits.kind)).sort((a, b) => { const x = of(a), y = of(b); return x === y ? 0 : (x < y ? -1 : 1) * (sort.down ? -1 : 1) })
  }, [w, limits, sort])
  useExplain('fno.wizard', w && { symbol: w.symbol, view: w.view, low: w.low, high: w.high, day: w.day, capital: +limits.capital || null, loss: +limits.loss || null, limited: !!limits.limited, expiry: limits.expiry || null, kind: limits.kind || null })
  const pages = Math.max(1, Math.ceil(rows.length / size)), used = Object.values(limits).filter(Boolean).length
  return <main className="full charts-page wizard">{notice}
    <Card label="Your prediction"><form className="wizard-ask" onSubmit={go}>
      <label className="stacked">{symbol} will be<select className="input" value={view} onChange={e => { setView(e.target.value as WizardView); setLow(''); setHigh('') }}>{(Object.keys(VIEWS) as WizardView[]).map(v => <option key={v} value={v}>{VIEWS[v]}</option>)}</select></label>
      <label className="stacked">{view === 'between' ? 'Lowest price' : 'Target price'}<input className="input" type="number" min={0.05} step="any" required value={lowText} onChange={e => setLow(e.target.value)} /></label>
      {view === 'between' && <label className="stacked">Highest price<input className="input" type="number" min={0.05} step="any" required value={highText} onChange={e => setHigh(e.target.value)} /></label>}
      <label className="stacked">Target date{own ? <input className="input" type="date" required min={today()} max={expiries.at(-1)} value={date} onChange={e => setWhen(e.target.value)} />
        : <select className="input" value={date} onChange={e => { if (e.target.value === 'own') setOwn(true); else setWhen(e.target.value) }}>{expiries.map(e => <option key={e} value={e}>{shortDay(e)}, expiry</option>)}<option value="own">Another day…</option></select>}</label>
      <button type="button" className="btn" aria-expanded={show} onClick={() => setShow(!show)}>Filters{used > 0 && ` (${used})`}</button>
      <button className="btn dark" disabled={busy || !date || !lowText}>{busy ? 'Looking…' : 'Go'}</button></form>
      {show && <div className="wizard-ask limits"><label className="stacked">Capital up to, ₹<input className="input" type="number" min={0} value={limits.capital} onChange={e => change({ capital: e.target.value })} placeholder="Any" /></label>
        <label className="stacked">Max loss up to, ₹<input className="input" type="number" min={0} value={limits.loss} onChange={e => change({ loss: e.target.value })} placeholder="Any" /></label>
        <label className="stacked">Kind of trade<select className="input" value={limits.kind} onChange={e => change({ kind: e.target.value })}><option value="">Any</option>{kinds.map(k => <option key={k}>{k}</option>)}</select></label>
        <label className="stacked">Expiry<select className="input" value={limits.expiry} onChange={e => change({ expiry: e.target.value })}><option value="">Any</option>{w?.expiries.map(e => <option key={e} value={e}>{shortDay(e)}</option>)}</select></label>
        <label className="check" title="Leaves out every option sold without a bought one beside it"><input type="checkbox" checked={limits.limited} onChange={e => change({ limited: e.target.checked })} />Limited loss only</label><button className="btn" disabled={!used} onClick={() => { setLimits(NONE); setPage(1) }}>Clear</button></div>}</Card>
    {error && <div className="notice bad" role="alert"><span>{error}</span></div>}
    {date && <EventsBar symbol={symbol} index={index} until={date} onAll={onCalendar} />}
    {!w ? !error && <Card><p className="empty">{busy ? 'Working out the trades…' : 'Say where you expect the price and by when, then press Go. You get the single options and small spreads that would gain, with what each can lose.'}</p></Card>
      : <Card><div className="r wrap between"><p role="status">{rows.length === w.trades.length ? 'Found' : `${rows.length} of`} {w.trades.length} trades for <b>{said(w)}</b> <span className="mut">{w.live ? `at ${clock(w.at)}` : `at the close of ${shortDay(w.at)}`}, {w.symbol} {num(w.price)}</span></p><button className="btn mini" disabled={busy} onClick={() => void ask()}>Refresh</button></div>
        {!rows.length ? <p className="empty">{w.trades.length ? 'No trade is inside your filters.' : 'No trade gains enough to cover its time value there. Try a target further from the price now, or a later date.'}</p>
          : <><div className="scroll"><table className="plain wizard-table"><thead><tr><th scope="col" className="l">Trade</th>{COLS.map(k => <th key={k.key} scope="col" title={k.hint} aria-sort={sort.key === k.key ? (sort.down ? 'descending' : 'ascending') : undefined}><button className="sort" onClick={() => { setSort({ key: k.key, down: sort.key === k.key ? !sort.down : k.key !== 'loss' && k.key !== 'capital' }); setPage(1) }}>{k.key === 'share' ? `${daysTo(w.day)} days return` : k.title}{sort.key === k.key && (sort.down ? ' ↓' : ' ↑')}</button></th>)}<th scope="col"><span className="sr">More</span></th></tr></thead>
            <tbody>{rows.slice((page - 1) * size, page * size).map(t => { const id = idOf(t), on = open === id; return <Fragment key={id}><tr>
              <th scope="row" className="l"><span className={`tag ${t.tag === 'BUY' || t.tag === 'BULL' ? 'up' : t.tag === 'NEUTRAL' ? '' : 'dn'}`}>{t.tag}</span> {label(t)}{isSpread(t) && <small className="strikes">{t.legs.map(l => <span key={l.right + l.strike} className={l.side === 'BUY' ? 'bought' : 'sold'} title={l.side === 'BUY' ? 'Bought' : 'Sold'}>{strike(l.strike)} {l.right}</span>)}</small>}</th>
              <td className="strong">{rupees(t.profit)}</td><td>{evens(t)}</td><td>{lakh(t.capital)}</td><td className="up">{share(t.share)}</td><td className="dn">{t.loss == null ? 'No limit' : rupees(t.loss)}</td><td>{pct(t.chance, 0)}</td>
              <td><button className="btn mini" aria-expanded={on} aria-label={`More about ${label(t)} ${t.legs.map(l => l.strike).join(' ')}`} onClick={() => setOpen(on ? '' : id)}>More<i aria-hidden>{on ? '▴' : '▾'}</i></button></td></tr>
              {on && <tr className="opened"><td colSpan={8}><More w={w} t={t} kite={kite} desk={desk} draftMenu={draftMenu} onBuilder={onBuilder} /></td></tr>}</Fragment> })}</tbody></table></div>
            <Pager page={page} pages={pages} size={size} onPage={setPage} onSize={n => { setSize(n); setPage(1) }} /></>}
        <p className="note">The list is sorted by profit if you are right, not by how likely that is. Selling options gains small amounts often and can lose many times more in one move, which is why Max loss and Chance stand beside the profit.</p></Card>}
    <p className="note foot">Capital is an estimate for one lot. Prices are from {w ? day(w.at) : 'the option chain'}. Analysis only. This app can’t place orders. Not investment advice.</p></main>
}
