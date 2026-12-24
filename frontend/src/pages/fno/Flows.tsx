import { useExplain } from '../../insights/useExplain'
import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { ExplainButton } from '../../insights/Explain'
import { api, type CashSide, type FlowDay, type FlowSegment, type Lean, type Who } from './api'
import { BarsUnderLine, Legend } from './charts'
import FlowContracts, { ViewTag } from './FlowContracts'
import { DASH, day, month, num, shortDay, signedPct, weekday } from './format'
import { Above, Card, Dialog, Pct, Seg } from './ui'

export const FLOW_TABS = { summary: 'Summary', contracts: 'Futures and options', cash: 'Cash market', history: 'FII history' } as const
export type FlowTab = keyof typeof FLOW_TABS
type Held = FlowDay & { who: NonNullable<FlowDay['who']> }
type Segment = FlowSegment | 'stocks'

const PEOPLE: Record<Who, string> = { fii: 'FII', pro: 'Pro', client: 'Client', dii: 'DII' }
const SEGMENTS: Record<Segment, string> = { index_futures: 'Index futures', stock_futures: 'Stock futures', index_options: 'Index options', stocks: 'Stocks' }
const WHO = Object.keys(PEOPLE) as Who[], ALL = Object.keys(SEGMENTS) as Segment[]
const SESSIONS = 22, PAGE = 12, REPLAY_MS = 1200

const plus = (v: number | null | undefined) => (v != null && v > 0 ? '+' : '')
/** Contracts, in lakh from one lakh up. */
const contracts = (v: number | null | undefined) => (v == null ? DASH : Math.abs(v) >= 1e5 ? `${num(v / 1e5)}L` : num(v, 0))
const crore = (v: number | null | undefined) => (v == null ? DASH : `${Math.round(v) < 0 ? '−' : ''}₹${num(Math.abs(v), 0)} Cr`)
const tone = (v: number) => (v > 0 ? 'up' : v < 0 ? 'dn' : 'mut')
const monthName = (key: string) => new Date(key + '-01T00:00:00+05:30').toLocaleDateString('en-IN', { month: 'long', year: 'numeric', timeZone: 'Asia/Kolkata' })

const WIDTH = { Mild: 34, Medium: 67, Strong: 100 }
function View({ v, words }: { v: Pick<Lean, 'view' | 'strength'>; words: boolean }) {
  if (!v.view) return <span className="lean"><span className="both mut">{DASH}</span></span>
  if (!v.strength) return <span className="lean"><span className="both"><span className="tag">{v.view}</span></span></span>
  const bar = <i style={{ width: `${WIDTH[v.strength]}%` }} />
  const text = <em className={words ? undefined : 'sr'}>{v.strength} {v.view.toLowerCase()}</em>
  return <span className="lean" title={`${v.strength} ${v.view.toLowerCase()}`}>{v.view === 'Bearish' ? <><span>{bar}</span><span>{text}</span></> : <><span>{text}</span><span>{bar}</span></>}</span>
}

function Interpret({ onClose }: { onClose: () => void }) {
  return <Dialog wide title="How to read this page" onClose={onClose}><ul className="prose">
    <li><b>FII</b> are foreign funds. <b>DII</b> are Indian funds, mostly mutual funds. <b>Pro</b> are brokers trading their own money. <b>Client</b> is everyone who trades through a broker, from small traders to companies.</li>
    <li><b>Net OI</b> is contracts held bought less contracts held sold at the close. <b>Change</b> is how much that moved since the previous trading day.</li>
    <li><b>Futures:</b> net bought and buying more is bullish. Net sold and selling more is bearish. When the two disagree, it is indecisive.</li>
    <li><b>Index options:</b> bought CE and sold PE are bullish, sold CE and bought PE are bearish. Net OI here is CE less PE. Adding to both bought CE and bought PE is <b>volatile</b>, a bet on a big move. Adding to both sold is <b>neutral</b>, a bet on a quiet market.</li>
    <li><b>Stocks</b> is the cash market: bullish on a day of net buying, bearish on a day of net selling.</li>
    <li><b>Mild, medium, strong</b> is this app’s own scale, so it can differ from Sensibull’s. It looks at net OI as a share of all open contracts: medium from 20% in index futures, 6% in stock futures and 5% in index options, strong from 50%, 25% and 20%. In cash, medium starts at ₹1,000 crore and strong at ₹5,000 crore.</li>
    <li>These describe positions already taken. Funds also trade to hedge shares they own, so a bearish position is not a forecast.</li>
  </ul></Dialog>
}

function Market({ d, live }: { d: FlowDay; live: boolean }) {
  const [now, setNow] = useState<Record<string, { price: number; change: number | null }>>({})
  useEffect(() => {
    if (!live) return
    const abort = new AbortController()
    const load = () => ['NIFTY', 'BANKNIFTY'].forEach(s => {
      api.expiries(s, abort.signal).then(e => api.chain(s, e[0], abort.signal)).then(c => {
        if (c.live) setNow(n => ({ ...n, [s]: { price: c.spot, change: c.prev_close ? c.spot / c.prev_close - 1 : null } }))
      }).catch(() => { /* the closes below still show */ })
    })
    load()
    const timer = setInterval(load, 60_000)
    return () => { abort.abort(); clearInterval(timer) }
  }, [live])
  const rows = (title: string, values: [string, number | undefined, number | null | undefined][]) => <><h3 className="mut">{title}</h3><ul className="levels">
    {values.map(([name, price, change]) => <li key={name}><span className="grow">{name}</span><b>{num(price)}</b><span className="val"><Pct v={change} d={2} /></span></li>)}</ul></>
  return <Card title="Index">
    {Object.keys(now).length > 0 && rows('Now', ['NIFTY', 'BANKNIFTY'].filter(s => now[s]).map(s => [s, now[s].price, now[s].change]))}
    {rows(weekday(d.day), [['NIFTY', d.nifty?.close, d.nifty?.change], ['BANKNIFTY', d.banknifty?.close, d.banknifty?.change]])}
  </Card>
}

const toggle = <T,>(set: T[], x: T) => (set.includes(x) ? set.filter(y => y !== x) : [...set, x])

function Summary({ days, live }: { days: Held[]; live: boolean }) {
  const last = days.length - 1
  const [at, setAt] = useState(last)
  const [playing, setPlaying] = useState(false)
  const [help, setHelp] = useState(false)
  const [words, setWords] = useState(true)
  const [who, setWho] = useState<Who[]>(WHO)
  const [segments, setSegments] = useState<Segment[]>(ALL)
  const [open, setOpen] = useState<string[]>([])
  const d = days[at]
  useExplain('fno.flows.summary', who.length && segments.length ? { day: d.day, who, segments } : null)

  useEffect(() => {
    if (!playing) return
    if (at === last) { setPlaying(false); return }
    const t = setTimeout(() => setAt(at + 1), REPLAY_MS)
    return () => clearTimeout(t)
  }, [playing, at, last])
  const go = (i: number) => { setPlaying(false); setAt(Math.min(Math.max(i, 0), last)) }
  const replay = () => { if (playing) { setPlaying(false); return } setAt(Math.max(0, at === last ? last - SESSIONS + 1 : at)); setPlaying(true) }
  const pickDay = (iso: string) => { if (iso) go(days.filter(x => x.day <= iso).length - 1) } // a holiday shows the day before it

  const row = (key: string, name: ReactNode, v: Pick<Lean, 'view' | 'strength'> | null, net: string, change: number | null | undefined, format: (v: number | null | undefined) => string, sub?: boolean) =>
    <tr key={key} className={sub ? 'sub' : undefined}><th scope="row">{name}</th><td>{v && <View v={v} words={words} />}</td><td>{net}</td><td className={change ? tone(change) : undefined}>{change != null && plus(change)}{format(change)}</td></tr>
  const opener = (key: string, name: string) => <button aria-expanded={open.includes(key)} onClick={() => setOpen(o => toggle(o, key))}>{name}</button>

  const body = (w: Who) => {
    const p = d.who[w], cash = w === 'fii' || w === 'dii' ? d.cash?.[w] : undefined
    const rows: ReactNode[] = []
    segments.slice().sort((a, b) => ALL.indexOf(a) - ALL.indexOf(b)).forEach(s => {
      const key = w + s
      if (s === 'stocks') {
        if (w === 'fii' || w === 'dii') rows.push(row(key, SEGMENTS[s], cash ?? null, DASH, cash?.net, crore))
      } else if (s === 'index_options') {
        const o = p[s]
        rows.push(row(key, opener(key, SEGMENTS[s]), o, contracts(o.net), o.change, contracts))
        if (open.includes(key)) rows.push(row(key + 'ce', 'CE', o.ce, contracts(o.ce.net), o.ce.change, contracts, true), row(key + 'pe', 'PE', o.pe, contracts(o.pe.net), o.pe.change, contracts, true))
      } else {
        const split = w === 'fii' && s === 'index_futures' ? d.fii_futures?.split : undefined
        rows.push(row(key, split?.length ? opener(key, SEGMENTS[s]) : SEGMENTS[s], p[s], contracts(p[s].net), p[s].change, contracts))
        if (split && open.includes(key)) rows.push(...split.map(x => row(key + x.name, x.name, null, DASH, x.change, contracts, true)))
      }
    })
    return rows.length > 0 && <tbody key={w}><tr><th colSpan={4} scope="rowgroup">{PEOPLE[w]}</th></tr>{rows}</tbody>
  }
  const filtered = who.length < WHO.length || segments.length < ALL.length
  const chips = <T extends string>(names: Record<T, string>, on: T[], set: (f: (v: T[]) => T[]) => void) => (Object.keys(names) as T[]).map(k =>
    <button key={k} className="btn" aria-pressed={on.includes(k)} onClick={() => set(v => toggle(v, k))}>{names[k]}</button>)

  return <><main>
    <Card title="Who holds what" sub="Net positions at the close, and what changed that day." right={<>
      <button className="btn" onClick={() => setHelp(true)}>How to interpret this data</button>
      <button className={playing ? 'btn now' : 'btn'} onClick={replay} title="Step through the days one by one">{playing ? 'Stop' : 'Replay'}</button>
      <button className="btn" aria-label="Previous trading day" disabled={at === 0} onClick={() => go(at - 1)}>‹</button>
      <input className="input" type="date" aria-label="Day" value={d.day} min={days[0].day} max={days[last].day} onChange={e => pickDay(e.target.value)} />
      <button className="btn" aria-label="Next trading day" disabled={at === last} onClick={() => go(at + 1)}>›</button></>}>
      <div className="filters">
        <div role="group" aria-label="Participant"><span className="mut">Participant</span>{chips(PEOPLE, who, setWho)}</div>
        <div role="group" aria-label="Segment"><span className="mut">Segment</span>{chips(SEGMENTS, segments, setSegments)}</div>
        <div><label className="check"><input type="checkbox" checked={words} onChange={e => setWords(e.target.checked)} />Show labels</label>
          {filtered && <button className="btn" onClick={() => { setWho(WHO); setSegments(ALL) }}>Reset</button>}</div>
      </div>
      {who.length && segments.length ? <div className="scroll"><table className="flow">
        <thead><tr><th>Segment</th><th><span className="lean"><em>Bearish</em><em>Bullish</em></span></th><th title="Contracts held bought less contracts held sold">Net OI</th><th title="Since the previous trading day. For Stocks, the day’s net buying in rupees">Change</th></tr></thead>
        {WHO.filter(w => who.includes(w)).map(body)}</table></div> : <p className="empty">Choose at least one participant and one segment.</p>}
      {!d.cash && segments.includes('stocks') && <p className="note">Cash figures are not available for {day(d.day)}.</p>}
    </Card>
    <p className="note foot">Figures from NSE, published each evening. Contracts, not lots or shares.</p>
  </main><aside><Market d={d} live={live} /></aside>{help && <Interpret onClose={() => setHelp(false)} />}</>
}

/** The latest month opens with the last 22 trading days, so it is not nearly empty at the start of a month. */
function useMonth(days: FlowDay[]) {
  const months = useMemo(() => [...new Set(days.map(d => d.day.slice(0, 7)))].reverse(), [days])
  const [picked, setPicked] = useState('')
  const key = picked || months[0]
  const inMonth = days.filter(d => d.day.startsWith(key))
  const shown = key === months[0] && inMonth.length < SESSIONS ? days.slice(-SESSIONS) : inMonth
  const select = <select className="input" aria-label="Month" value={key} onChange={e => setPicked(e.target.value)}>{months.map(m => <option key={m} value={m}>{monthName(m)}</option>)}</select>
  return { key, shown, select }
}

interface CashRow { key: string; label: string; title: string; nifty: number | null; change: number | null; fii: CashSide; dii: CashSide }

function monthly(days: FlowDay[]): CashRow[] {
  const groups = new Map<string, FlowDay[]>()
  days.forEach(d => { const k = d.day.slice(0, 7); groups.set(k, [...(groups.get(k) ?? []), d]) })
  let last: number | null = null
  return [...groups].map(([key, all]) => {
    const total = (w: 'fii' | 'dii'): CashSide => {
      const add = (k: 'buy' | 'sell' | 'net') => all.reduce<number | null>((t, d) => (t == null || d.cash?.[w][k] == null ? null : t + d.cash[w][k]!), 0)
      const net = add('net')!
      return { buy: add('buy'), sell: add('sell'), net, view: net > 0 ? 'Bullish' : net < 0 ? 'Bearish' : 'Indecisive', strength: null }
    }
    const nifty = all.filter(d => d.nifty).at(-1)?.nifty?.close ?? null, change = nifty && last ? nifty / last - 1 : null
    last = nifty
    return { key, label: month(key + '-01'), title: monthName(key), nifty, change, fii: total('fii'), dii: total('dii') }
  })
}

function Cash({ days }: { days: FlowDay[] }) {
  const known = useMemo(() => days.filter(d => d.cash), [days])
  const [span, setSpan] = useState<'daily' | 'monthly'>('daily')
  const m = useMonth(known)
  const [picked, setPicked] = useState<number | null>(null)
  const [page, setPage] = useState(1)
  const [help, setHelp] = useState(false)
  useEffect(() => { setPage(1); setPicked(null) }, [span, m.key])

  const months = useMemo(() => monthly(known), [known])
  const rows: CashRow[] = span === 'monthly' ? months : m.shown.map(d => ({ key: d.day, label: shortDay(d.day), title: weekday(d.day), nifty: d.nifty?.close ?? null, change: d.nifty?.change ?? null, fii: d.cash!.fii, dii: d.cash!.dii }))
  const first = known[0]?.day
  const from = span === 'monthly' ? first : m.shown[0]?.day
  const gaps = from ? days.filter(d => d.who && !d.cash && d.day >= from && d.day <= (span === 'monthly' ? days.at(-1)! : m.shown.at(-1)!).day) : []
  useExplain('fno.flows.cash', !rows.length ? null : span === 'monthly' ? { start: known[0].day, end: known.at(-1)!.day, monthly: true } : { start: m.shown[0].day, end: m.shown.at(-1)!.day, monthly: false })
  if (!rows.length) return <main className="full"><Card><p className="empty">No cash market figures are stored yet.</p></Card></main>
  const r = rows[Math.min(picked ?? rows.length - 1, rows.length - 1)]
  const pages = Math.ceil(rows.length / PAGE), table = [...rows].reverse().slice((page - 1) * PAGE, page * PAGE)
  const side = (name: string, s: CashSide) => <li key={name}><span className="grow">{name}</span><b className={tone(s.net)}>{plus(s.net)}{crore(s.net)}</b><span className={`tag ${tone(s.net)}`}>{s.view}</span></li>
  return <><main>
    <Card title="Cash market activity" sub={span === 'monthly' ? 'Each month’s total.' : 'Each day’s net buying or selling.'} right={<>
      <button className="btn" onClick={() => setHelp(true)}>How to read this</button>
      <Seg label="Period" value={span} onChange={setSpan} options={[{ id: 'daily', label: 'Daily' }, { id: 'monthly', label: 'Monthly' }]} />{span === 'daily' && m.select}</>}>
      <Legend items={[{ name: 'FII', color: 'var(--s1)', box: true }, { name: 'DII', color: 'var(--s2)', box: true }, { name: 'NIFTY', color: 'var(--soft)' }]} />
      <BarsUnderLine label={`FII and DII net cash buying with NIFTY, ${rows[0].title} to ${rows.at(-1)!.title}`} labels={rows.map(x => x.label)} picked={picked} onPick={setPicked}
        line={{ name: 'NIFTY', color: 'var(--soft)', values: rows.map(x => x.nifty) }} lineFormat={v => num(v, 0)} barFormat={v => (Math.abs(v) >= 1000 ? `${num(v / 1000, v % 1000 ? 1 : 0)}K` : num(v, 0))}
        bars={[{ name: 'FII', color: 'var(--s1)', values: rows.map(x => x.fii.net) }, { name: 'DII', color: 'var(--s2)', values: rows.map(x => x.dii.net) }]} />
    </Card>
    <Card title={span === 'monthly' ? 'Monthly summary' : 'Daily summary'}>
      <div className="scroll"><table className="plain"><thead><tr><th>{span === 'monthly' ? 'Month' : 'Date'}</th><th>FII buy</th><th>FII sell</th><th>FII net</th><th>DII buy</th><th>DII sell</th><th>DII net</th></tr></thead>
        <tbody>{table.map(x => <tr key={x.key}><th scope="row">{span === 'monthly' ? x.title : day(x.key)}</th>{[x.fii, x.dii].map((s, i) => [<td key={`b${i}`}>{crore(s.buy)}</td>, <td key={`s${i}`}>{crore(s.sell)}</td>, <td key={`n${i}`} className={tone(s.net)}><b>{plus(s.net)}{crore(s.net)}</b></td>])}</tr>)}</tbody></table></div>
      {pages > 1 && <div className="pager"><button className="btn mini" aria-label="First page" disabled={page === 1} onClick={() => setPage(1)}>«</button><button className="btn mini" aria-label="Previous page" disabled={page === 1} onClick={() => setPage(page - 1)}>‹</button>
        <span>Page {page} of {pages}</span><button className="btn mini" aria-label="Next page" disabled={page === pages} onClick={() => setPage(page + 1)}>›</button><button className="btn mini" aria-label="Last page" disabled={page === pages} onClick={() => setPage(pages)}>»</button></div>}
      <p className="note">Provisional figures from NSE. Stored from {day(first)}{span === 'monthly' ? ', so that month is not complete, and neither is the current one' : ''}.{gaps.length > 0 && ` No figures for ${gaps.map(g => shortDay(g.day)).join(', ')}.`} A dash means only the net amount is known.</p>
    </Card>
    <p className="note foot">Buying and selling of shares, not futures or options.</p>
  </main><aside><Card title={r.title}><ul className="levels">{side('FII', r.fii)}{side('DII', r.dii)}
    <li><span className="grow">NIFTY</span><b>{num(r.nifty)}</b>{r.change != null && <span className={tone(r.change)}>{signedPct(r.change, 2)}</span>}</li></ul></Card></aside>
    {help && <Dialog title="How to read the cash market" onClose={() => setHelp(false)}><ul className="prose">
      <li>A bar above zero is net buying of shares that day, and below zero is net selling.</li>
      <li>FII and DII often take opposite sides: Indian funds tend to buy when foreign funds sell.</li>
      <li>One large day can be a single block deal or an index change. A run of days in one direction says more.</li>
      <li>This is about shares, so it says little about where options or futures go next.</li></ul></Dialog>}</>
}

/** Open interest charts, for the chosen month. */
function Contracts({ days }: { days: Held[] }) {
  const m = useMonth(days)
  return <FlowContracts days={m.shown as Held[]} people={PEOPLE} month={m.select} />
}

function Table({ days }: { days: Held[] }) {
  const m = useMonth(days)
  useExplain('fno.flows.history', { start: m.shown[0].day, end: m.shown.at(-1)!.day })
  return <main className="full"><Card title="FII history" sub="What foreign funds held and changed each day. Each view reads both together, as on Summary." right={m.select}>
    <div className="scroll"><table className="plain fii-history"><thead>
      <tr><th rowSpan={3}>Date</th><th rowSpan={3}>NIFTY</th><th colSpan={3}>Options</th><th colSpan={4}>Futures</th><th colSpan={2}>Cash</th></tr>
      <tr><th rowSpan={2} className="edge">FII CE OI change</th><th rowSpan={2}>FII PE OI change</th><th rowSpan={2}>View</th><th colSpan={4} className="edge">FII index futures</th><th rowSpan={2} className="edge">FII cash</th><th rowSpan={2}>DII cash</th></tr>
      <tr><th className="edge">Bought or sold</th><th>OI change</th><th>View</th><th title="Contracts held bought less contracts held sold, at the close">Net OI</th></tr></thead>
      <tbody>{[...m.shown].reverse().map(x => {
        const d = x as Held, f = d.who.fii, ce = f.index_options.ce.change, pe = f.index_options.pe.change, fut = f.index_futures, c = d.cash
        return <tr key={d.day}><th scope="row">{day(d.day)}</th><td>{num(d.nifty?.close, 0)} <span className={tone(d.nifty?.change ?? 0)}>{d.nifty?.change != null && signedPct(d.nifty.change, 2)}</span></td>
          <td className="edge">{contracts(ce)}</td><td>{contracts(pe)}</td><td><ViewTag v={f.index_options} /></td>
          <td className="edge">{crore(d.fii_futures?.amount)}</td><td>{contracts(fut.change)}</td><td><ViewTag v={fut} /></td><td>{contracts(fut.net)}</td>
          <td className={`edge ${c ? tone(c.fii.net) : ''}`}>{crore(c?.fii.net)}</td><td className={c ? tone(c.dii.net) : undefined}>{crore(c?.dii.net)}</td></tr>
      })}</tbody></table></div>
    <p className="note">Contracts at the close, from NSE. Cash figures are provisional and start on {day(days.find(d => d.cash)?.day ?? days[0].day)}.</p></Card></main>
}

export default function Flows({ tab, onTab, live }: { tab: FlowTab; onTab: (t: FlowTab) => void; live: boolean }) {
  const [days, setDays] = useState<FlowDay[] | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    let on = true, timer = 0
    const load = () => api.flows().then(d => { if (on) { setDays(d); setError('') } }).catch(e => { if (on) { setError((e as Error).message); timer = window.setTimeout(load, 30_000) } })
    load()
    return () => { on = false; clearTimeout(timer) }
  }, [])
  const held = useMemo(() => (days ?? []).filter((d): d is Held => !!d.who), [days])
  const tabs = <Above><div className="tabs"><Seg label="FII and DII" value={tab} onChange={onTab} options={(Object.keys(FLOW_TABS) as FlowTab[]).map(id => ({ id, label: FLOW_TABS[id] }))} /><span className="across"><ExplainButton className="btn" /></span></div></Above>
  if (!held.length) return <>{tabs}<main className="full"><Card><p className="empty">{error || 'Loading FII and DII figures…'}</p></Card></main></>
  return <>{tabs}{tab === 'summary' ? <Summary days={held} live={live} /> : tab === 'contracts' ? <Contracts days={held} /> : tab === 'cash' ? <Cash days={days!} /> : <Table days={held} />}</>
}
