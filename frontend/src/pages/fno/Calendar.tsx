import { useExplain } from '../../insights/useExplain'
import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { ExplainButton } from '../../insights/Explain'
import { api, type CalendarData, type Country, type EconomicEvent, type Holiday, type Impact, type StockEvent, type StockEventKind } from './api'
import { DASH, day, named, num, shortDay } from './format'
import { Above, Card, Dialog, Pct, Seg, useDismiss } from './ui'

export const CALENDAR_TABS = { economic: 'Economic', results: 'Stock results', holidays: 'Holidays' } as const
export type CalendarTab = keyof typeof CALENDAR_TABS

const FLAGS: Record<Country, [string, string]> = { IN: ['🇮🇳', 'India'], US: ['🇺🇸', 'USA'], CN: ['🇨🇳', 'China'] }
const IMPACT: Record<Impact, string> = { High: 'dn', Medium: 'mid', Low: '' }
const KINDS: Record<StockEventKind, [string, string]> = { Results: ['Results', 'buy'], Dividend: ['Dividend', 'violet'], Split: ['Split', 'mid'], Bonus: ['Bonus', 'up'], Other: ['Other', ''] }

const IST = 'Asia/Kolkata'
const today = () => new Date().toLocaleDateString('en-CA', { timeZone: IST })
const plusDays = (iso: string, n: number) => new Date(Date.parse(iso + 'T00:00:00Z') + n * 864e5).toISOString().slice(0, 10)
const daysTo = (iso: string) => Math.round((Date.parse(iso) - Date.parse(today())) / 864e5)
const time = (iso: string) => new Date(iso).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit', timeZone: IST })
const toggle = <T,>(set: T[], x: T) => (set.includes(x) ? set.filter(y => y !== x) : [...set, x])
const ahead = (n: number) => (n === 0 ? 'today' : n === 1 ? 'tomorrow' : n > 0 ? `in ${n} days` : '')

const Flag = ({ c }: { c: Country }) => <span className="flag"><span aria-hidden>{FLAGS[c][0]}</span>{FLAGS[c][1]}</span>

function Chips<T extends string>({ label, all, on, set, text }: { label: string; all: T[]; on: T[]; set: (v: T[]) => void; text?: (v: T) => string }) {
  return <div role="group" aria-label={label}><span className="mut">{label}</span>
    {all.map(k => <button key={k} className="btn" aria-pressed={on.includes(k)} onClick={() => set(toggle(on, k))}>{text ? text(k) : k}</button>)}</div>
}

/** Choose any number from a long list. None chosen means all. */
export function Many({ label, all, on, set }: { label: string; all: string[]; on: string[]; set: (v: string[]) => void }) {
  const [open, setOpen] = useState(false)
  const box = useDismiss(open, () => setOpen(false))
  return <div className="menu" ref={box}><button className="btn" aria-expanded={open} aria-pressed={on.length > 0} onClick={() => setOpen(!open)}>{on.length === 1 ? on[0] : on.length ? `${on.length} ${label.toLowerCase()}` : label} ▾</button>
    {open && <div className="pop left" role="group" aria-label={label}><div className="r between ends"><button className="link" disabled={on.length === all.length} onClick={() => set(all)}>Select all</button><button className="link" disabled={!on.length} onClick={() => set([])}>Unselect all</button></div>{all.map(x => <label key={x} className="check"><input type="checkbox" checked={on.includes(x)} onChange={() => set(toggle(on, x))} />{x}</label>)}</div>}</div>
}

function Dates({ from, to, set, min, max }: { from: string; to: string; set: (from: string, to: string) => void; min: string; max: string }) {
  return <div role="group" aria-label="Dates"><input className="input" type="date" aria-label="From" value={from} min={min} max={to} onChange={e => e.target.value && set(e.target.value, e.target.value > to ? e.target.value : to)} />
    <span className="mut">to</span><input className="input" type="date" aria-label="To" value={to} min={from} max={max} onChange={e => e.target.value && set(e.target.value < from ? e.target.value : from, e.target.value)} /></div>
}

/** Rows under one date share its cell. */
function byDay<T>(rows: T[], dayOf: (r: T) => string): [string, T[]][] {
  const out = new Map<string, T[]>()
  rows.forEach(r => out.set(dayOf(r), [...(out.get(dayOf(r)) ?? []), r]))
  return [...out]
}
const DayCell = ({ iso, rows }: { iso: string; rows: number }) => {
  const n = daysTo(iso)
  return <th scope="rowgroup" rowSpan={rows}>{day(iso)}<small>{named(iso, { weekday: 'long' })}{n >= 0 && n < 2 && <b> · {n ? 'Tomorrow' : 'Today'}</b>}</small></th>
}

function Details({ e, onClose }: { e: EconomicEvent; onClose: () => void }) {
  const f = (label: string, v: string | null) => <li><span className="grow">{label}</span><b>{v ?? DASH}</b></li>
  const figures = e.name !== 'FOMC Minutes' && !e.all_day
  return <Dialog title={e.period ? `${e.name}, ${e.period}` : e.name} onClose={onClose}>
    <p className="wrap r"><Flag c={e.country} /><span className={`tag ${IMPACT[e.impact]}`}>{e.impact} impact</span><span className="mut">{day(e.at)}{e.all_day ? ', all day' : `, ${time(e.at)}`}</span></p>
    <p>{e.what}</p><p>{e.why}</p>
    {figures && <ul className="levels">{f('Expected', e.expected)}{f('Actual', e.actual)}{f('Previous', e.previous)}</ul>}
    {e.recent.length > 0 && <><h3 className="mut">Earlier figures</h3><ul className="levels">{e.recent.map(r => <li key={r.period}><span className="grow">{r.period.replace('week to ', 'Week to ')}</span><b>{r.value}</b></li>)}</ul></>}
    {e.usual && <p className="note">This is the day it normally comes out. The exact date was not available to this app, so check it before you rely on it.</p>}
    <p className="note">Source: <a href={e.url} target="_blank" rel="noreferrer">{e.source}</a>{e.url.includes('stlouisfed.org') && ', through FRED'}</p>
  </Dialog>
}

const COUNTRIES: Country[] = ['IN', 'US', 'CN'], IMPACTS: Impact[] = ['High', 'Medium', 'Low']

function Economic({ d }: { d: CalendarData }) {
  const start = plusDays(today(), -1), end = plusDays(today(), 26)
  const [range, setRange] = useState([start, end])
  const [countries, setCountries] = useState(COUNTRIES)
  const [impacts, setImpacts] = useState(IMPACTS)
  const [open, setOpen] = useState<EconomicEvent | null>(null)
  const dayOf = (e: EconomicEvent) => e.at.slice(0, 10)
  const rows = d.economy.filter(e => countries.includes(e.country) && impacts.includes(e.impact) && dayOf(e) >= range[0] && dayOf(e) <= range[1])
  useExplain('fno.calendar.economic', { start: range[0], end: range[1], countries, impacts })
  const now = Date.now(), next = rows.find(e => !e.all_day && Date.parse(e.at) > now)
  const changed = range[0] !== start || range[1] !== end || countries.length < COUNTRIES.length || impacts.length < IMPACTS.length
  return <Card title="Economic calendar" sub="Releases that can move the market. All times are Indian time.">
    <div className="filters">
      <Chips label="Country" all={COUNTRIES} on={countries} set={setCountries} text={c => FLAGS[c][1]} />
      <Chips label="Impact" all={IMPACTS} on={impacts} set={setImpacts} />
      <Dates from={range[0]} to={range[1]} set={(a, b) => setRange([a, b])} min={dayOf(d.economy[0])} max={d.economy_until} />
      {changed && <button className="btn" onClick={() => { setRange([start, end]); setCountries(COUNTRIES); setImpacts(IMPACTS) }}>Reset</button>}
    </div>
    {rows.length ? <div className="scroll"><table className="plain events"><thead><tr><th>Date</th><th>Time</th><th>Country</th><th>Event</th><th>Impact</th><th>Expected</th><th>Actual</th><th>Previous</th><th>More</th></tr></thead>
      {byDay(rows, dayOf).map(([iso, list]) => <tbody key={iso}>{list.map((e, i) => <tr key={e.id} className={e === next ? 'next' : undefined}>{i === 0 && <DayCell iso={iso} rows={list.length} />}
        <td>{e.all_day ? 'All day' : time(e.at)}</td><td><Flag c={e.country} /></td>
        <td><b>{e.name}</b>{(e.period || e.usual) && <small>{e.period}{e.usual && <span title="The day it normally comes out. The exact date may differ.">{e.period && ' · '}usual date</span>}</small>}</td>
        <td><span className={`tag ${IMPACT[e.impact]}`}>{e.impact}</span></td><td data-label="Expected">{e.expected ?? DASH}</td><td data-label="Actual"><b>{e.actual ?? DASH}</b></td><td data-label="Previous">{e.previous ?? DASH}</td>
        <td><button className="btn mini" aria-label={`View details of ${e.name}, ${shortDay(e.at)}`} onClick={() => setOpen(e)}>View details</button></td></tr>)}</tbody>)}</table></div>
      : <p className="empty">Nothing matches these filters.</p>}
    <p className="note">The highlighted row is the next release. Dates run to {day(d.economy_until)}. US dates follow the published schedules. India and China rows marked “usual date” follow the day they normally come out. Expected figures appear in the week of the release. Figures can be revised later, so an older one may differ from the first report. China’s actual figure appears a month late.</p>
    {open && <Details e={open} onClose={() => setOpen(null)} />}
  </Card>
}

const ALL_KINDS = Object.keys(KINDS) as StockEventKind[]

function Results({ d, live, onSymbol }: { d: CalendarData; live: boolean; onSymbol: (s: string) => void }) {
  const start = plusDays(today(), -1), end = plusDays(today(), 51)
  const [range, setRange] = useState([start, end])
  const [kinds, setKinds] = useState(ALL_KINDS)
  const [sectors, setSectors] = useState<string[]>([])
  const [liquid, setLiquid] = useState(false)
  const [text, setText] = useState('')
  const [quotes, setQuotes] = useState<Record<string, { price: number; change: number | null }>>({})
  useEffect(() => {
    if (!live) return
    let on = true
    const load = () => { if (!document.hidden) api.calendarPrices().then(q => { if (on) setQuotes(q) }).catch(() => { /* the closes still show */ }) }
    load()
    const timer = setInterval(load, 60_000)
    return () => { on = false; clearInterval(timer) }
  }, [live])
  const allSectors = useMemo(() => [...new Set(d.stocks.map(s => s.sector))].sort(), [d])
  const words = text.trim().toLowerCase()
  const rows = d.stocks.filter(s => s.day >= range[0] && s.day <= range[1] && kinds.includes(s.kind) && (!sectors.length || sectors.includes(s.sector))
    && (!liquid || s.liquid) && (!words || `${s.symbol} ${s.name}`.toLowerCase().includes(words)))
  useExplain('fno.calendar.results', { start: range[0], end: range[1], kinds, sectors, liquid, text: words })
  const changed = range[0] !== start || range[1] !== end || kinds.length < ALL_KINDS.length || sectors.length || liquid || text
  const closes = [...new Set(rows.filter(r => !quotes[r.symbol]).map(r => r.price_day))]
  const price = (s: StockEvent) => { const q = quotes[s.symbol] ?? s; return <>{num(q.price)} (<Pct v={q.change} d={2} />)</> }
  return <Card title="Stock results calendar" sub="Results, dividends, splits and bonuses of shares that have options."
    right={<input className="input" type="search" placeholder="Search company or symbol" aria-label="Search company or symbol" value={text} onChange={e => setText(e.target.value)} />}>
    <div className="filters">
      <Chips label="Event" all={ALL_KINDS} on={kinds} set={setKinds} text={k => KINDS[k][0]} />
      <Many label="Sectors" all={allSectors} on={sectors} set={setSectors} />
      <Dates from={range[0]} to={range[1]} set={(a, b) => setRange([a, b])} min={d.stocks[0]?.day ?? start} max={plusDays(today(), 120)} />
      <div><label className="check" title={`Only shares whose options traded at least ${num(d.liquid, 0)} contracts in the last session`}><input type="checkbox" checked={liquid} onChange={e => setLiquid(e.target.checked)} />Liquid only</label>
        {changed && <button className="btn" onClick={() => { setRange([start, end]); setKinds(ALL_KINDS); setSectors([]); setLiquid(false); setText('') }}>Reset</button>}</div>
    </div>
    {rows.length ? <div className="scroll"><table className="plain events"><thead><tr><th>Date</th><th>Stock</th><th>Event</th><th>Price (change)</th><th>Details</th></tr></thead>
      {byDay(rows, r => r.day).map(([iso, list]) => <tbody key={iso}>{list.map((s, i) => <tr key={s.symbol + s.kind + s.detail}>{i === 0 && <DayCell iso={iso} rows={list.length} />}
        <td><button className="name" onClick={() => onSymbol(s.symbol)} title={`Open ${s.symbol} options`}>{s.name} ({s.symbol})</button><small>{s.sector}</small></td>
        <td><span className={`tag ${KINDS[s.kind][1]}`}>{KINDS[s.kind][0]}{s.kind === 'Results' && ` (${s.detail.slice(0, 2)})`}</span></td>
        <td>{price(s)}</td><td>{s.detail}</td></tr>)}</tbody>)}</table></div>
      : <p className="empty">Nothing matches these filters.</p>}
    <p className="note">Dates from NSE. A dividend, split or bonus is listed on its ex-date, and a company can still move a results date. More results dates appear as companies announce them.
      {closes.length > 0 && ` Prices are the close of ${closes.sort().map(shortDay).join(' and ')}.`} On the day of a split or bonus the change is worked out against the adjusted earlier price. “Liquid only” keeps shares whose options traded {num(d.liquid, 0)} contracts or more in the last session, which is this app’s own cut-off.</p>
  </Card>
}

function Holidays({ d }: { d: CalendarData }) {
  const [us, setUs] = useState(false)
  useExplain('fno.calendar.holidays', { us })
  const now = today(), year = now.slice(0, 4)
  const open = (h: Holiday) => ![0, 6].includes(new Date(h.day + 'T00:00:00Z').getUTCDay()) // falls on a weekday
  const india = d.holidays.filter(h => h.country === 'IN' && h.day >= year), weekend = india.filter(h => !open(h))
  const listed = india.some(h => h.day > `${+year + 1}`)
  const rows = d.holidays.filter(h => h.day >= year && open(h) && (h.country === 'IN' || us))
  const next = rows.find(h => h.day >= now), banner = india.filter(open).find(h => h.day >= now)
  return <>
    {banner && <Card hero label="Next holiday"><p className="mut">Next holiday</p><p className="holiday">{named(banner.day, { day: 'numeric', month: 'long' })}, {named(banner.day, { weekday: 'long' })} <small>({ahead(daysTo(banner.day))})</small></p><p>{banner.name}</p></Card>}
    <Card title="Market holidays" sub="Days NSE and BSE are closed for shares and options." right={<label className="check" title="Foreign funds and overnight moves are quieter when New York is closed"><input type="checkbox" checked={us} onChange={e => setUs(e.target.checked)} />Show US market holidays</label>}>
      <div className="scroll"><table className="plain events holidays"><thead><tr><th>Sr. No.</th><th>Date</th><th>Weekday</th><th>Holiday</th></tr></thead>
        <tbody>{rows.map((h, i) => <tr key={h.day + h.country} className={h === next ? 'next' : h.day < now ? 'past' : undefined}><td>{i + 1}</td><th scope="row">{day(h.day)}</th><td>{named(h.day, { weekday: 'long' })}</td>
          <td><span className="flag"><span role="img" aria-label={FLAGS[h.country][1]}>{FLAGS[h.country][0]}</span>{h.name}</span></td></tr>)}</tbody></table></div>
      <p className="note">{!listed && `NSE has not published its ${+year + 1} holidays yet. They appear here once it does. `}{weekend.length > 0 && `Holidays on a weekend are left out: ${weekend.map(h => `${h.name} (${shortDay(h.day)})`).join(', ')}. `}An expiry that falls on a holiday moves to the trading day before.</p>
    </Card></>
}

export default function Calendar({ tab, onTab, live, onSymbol }: { tab: CalendarTab; onTab: (t: CalendarTab) => void; live: boolean; onSymbol: (s: string) => void }) {
  const [d, setD] = useState<CalendarData | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    let on = true, timer = 0
    const load = () => api.calendar().then(x => { if (on) { setD(x); setError(''); timer = window.setTimeout(load, 300_000) } })
      .catch(e => { if (on) { setError((e as Error).message); timer = window.setTimeout(load, 15_000) } })
    load()
    return () => { on = false; clearTimeout(timer) }
  }, [])
  const body = (d: CalendarData): ReactNode => tab === 'economic' ? <Economic d={d} /> : tab === 'results' ? <Results d={d} live={live} onSymbol={onSymbol} /> : <Holidays d={d} />
  return <><Above><div className="tabs"><Seg label="Calendar" value={tab} onChange={onTab} options={(Object.keys(CALENDAR_TABS) as CalendarTab[]).map(id => ({ id, label: CALENDAR_TABS[id] }))} /><span className="across"><ExplainButton className="btn" /></span></div></Above>
    <main className="full">{d ? body(d) : <Card><p className="empty">{error || 'Loading the calendars…'}</p></Card>}</main></>
}
