/** Every F&O name for one monthly expiry, filtered, as a table or as a heat map. */
import { names, useExplain } from '../../insights/useExplain'
import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, type Buildup, type Screen, type ScreenRow } from './api'
import { Spark } from './charts'
import { Pager, PLACES, Quick, Shortcuts, Star, watched, type Desk, type Go } from './desk'
import { clock, DASH, day, num, pct, shortDay, signed, signedPct, strike, weekday } from './format'
import { Basis, basis, Card, Dialog, Hint, Move, Pct, Reading, Seg } from './ui'

const REFRESH_MS = 30_000, SPIKE = 1.5
type Span = [string, string]
type RangeKey = 'atm_iv' | 'ivp' | 'near_pcr' | 'future_change' | 'oi_change'
const RANGES: { key: RangeKey; title: string; unit: number; hint: string }[] = [
  { key: 'atm_iv', title: 'IV', unit: 100, hint: 'At-the-money volatility of the chosen expiry' }, { key: 'ivp', title: 'IVP', unit: 100, hint: 'IV percentile, 0 to 100' },
  { key: 'near_pcr', title: 'PCR', unit: 1, hint: 'PE open interest divided by CE open interest, over the two nearest monthly expiries (for an index, the next weekly one too)' }, { key: 'future_change', title: 'Future % change', unit: 100, hint: 'Since the close before' },
  { key: 'oi_change', title: 'OI % change', unit: 100, hint: 'Open interest of the first three futures together, since the close before' },
]
const ACTION_RULE = 'What the futures price and open interest did together since the close before. Shown only when the price moved at least 1% and the open interest of this month and the next at least 3%'
const ACTIONS: { side: string; tone: string; kinds: [Buildup, string][] }[] = [
  { side: 'Bullish', tone: 'up', kinds: [['Long build-up', 'Long buildup'], ['Short covering', 'Short cover']] }, { side: 'Bearish', tone: 'dn', kinds: [['Long unwinding', 'Long unwind'], ['Short build-up', 'Short buildup']] },
]
type Key = 'symbol' | 'future' | 'atm_iv' | 'atm_iv_change' | 'ivp' | 'result' | 'volume_ratio' | 'oi_change' | 'month_oi_change' | 'near_pcr' | 'max_pain' | 'future_change' | 'change' | 'change_5d' | 'change_20d' | 'gap' | 'lots'
const COLS: { key: Key; title: string; hint?: string; extra?: boolean }[] = [
  { key: 'future', title: 'Fut price', hint: 'Future of the chosen month, and its change since the close before' }, { key: 'atm_iv', title: 'ATM IV', hint: 'Volatility priced into the strike nearest the futures price' },
  { key: 'atm_iv_change', title: 'IV chg', hint: 'Change of the at-the-money volatility since the close before, in points' }, { key: 'ivp', title: 'IVP', hint: 'Share of the past year’s days on which the nearest expiry’s volatility was lower' },
  { key: 'result', title: 'Result', hint: 'Next results day. TBA means the company has not announced one' }, { key: 'volume_ratio', title: 'Volume', hint: 'Shares traded in the day against the daily average of the last 200 days' },
  { key: 'oi_change', title: 'OI % chg', hint: 'Change in open interest of the first three futures together since the close before. Adding them up keeps positions that move to the next month from looking like a fall' }, { key: 'month_oi_change', title: 'OI, 1 month', hint: 'Change in open interest of the chosen month’s future alone. It falls before every expiry as positions move on' },
  { key: 'near_pcr', title: 'PCR', hint: 'PE open interest divided by CE open interest, over the two nearest monthly expiries, and for an index the next weekly one too. Point at a figure to see each expiry' }, { key: 'max_pain', title: 'Max pain', hint: 'Expiry price at which option buyers together collect the least' },
  { key: 'change', title: '1 day', extra: true, hint: 'Change of the share or index itself' }, { key: 'change_5d', title: '5 days', extra: true }, { key: 'change_20d', title: '20 days', extra: true },
  { key: 'gap', title: 'IV − actual', hint: '30-day IV minus the last 20 days’ actual volatility, in points', extra: true }, { key: 'lots', title: 'Option lots', hint: 'Option lots traded that day, all expiries', extra: true },
]
const value = (r: ScreenRow, k: Key) => k === 'gap' ? (r.iv != null && r.rv != null ? r.iv - r.rv : null) : r[k]
const countOf = (rows: ScreenRow[]) => [...new Set(rows.map(r => basis(r.oi_live)))].sort().reverse().join(' and ')
const isIndex = (r: ScreenRow) => r.sector === 'Index'
const lastFirst = (a: number | string | null, b: number | string | null, down: boolean) => a == null || b == null ? (a == null ? (b == null ? 0 : 1) : -1) : (a < b ? -1 : a > b ? 1 : 0) * (down ? -1 : 1)
const HEAT: { key: Key; title: string }[] = [{ key: 'future_change', title: 'Change %' }, { key: 'atm_iv', title: 'ATM IV' }, { key: 'atm_iv_change', title: 'IV change' }, { key: 'ivp', title: 'IVP' }, { key: 'oi_change', title: 'OI change %' }, { key: 'near_pcr', title: 'PCR' }, { key: 'volume_ratio', title: 'Volume' }, { key: 'symbol', title: 'Name' }]
const monthName = (id: string) => new Date(id + '-15').toLocaleDateString('en-IN', { month: 'long', ...(id.slice(0, 4) !== String(new Date().getFullYear()) && { year: 'numeric' }) })
const times = (v: number | null) => (v == null ? DASH : `${num(v, 1)}x`)

const none = { q: '', sector: '', month: '', liquid: true, spike: false, events: false, watch: false, kinds: [] as Buildup[], spans: {} as Partial<Record<RangeKey, Span>> }
type Filters = typeof none
let kept = { f: none, view: 'table' as 'table' | 'heat', all: false, size: 20, sort: { key: 'symbol' as Key, down: false }, heat: { key: 'future_change' as Key, down: true } } // while the app is open

function keeps(r: ScreenRow, f: Filters, d: Desk) {
  const words = f.q.trim().toUpperCase()
  return (!words || r.symbol.includes(words) || r.name.toUpperCase().includes(words)) && (!f.sector || r.sector === f.sector) && (!f.liquid || r.liquid) && (!f.spike || (r.volume_ratio ?? 0) >= SPIKE)
    && (!f.events || !!r.event) && (!f.watch || watched(d, r.symbol)) && (!f.kinds.length || (r.oi_action != null && f.kinds.includes(r.oi_action)))
    && RANGES.every(({ key, unit }) => { const [lo, hi] = f.spans[key] ?? ['', ''], v = r[key]; return (lo === '' && hi === '') || (v != null && (lo === '' || v * unit >= +lo) && (hi === '' || v * unit <= +hi)) })
}

function Filter({ s, f, set, desk }: { s: Screen; f: Filters; set: (c: Partial<Filters>) => void; desk: Desk }) {
  const [help, setHelp] = useState(false), sectors = useMemo(() => [...new Set(s.rows.map(r => r.sector))].sort(), [s]), counted = countOf(s.rows)
  const toggle = (label: string, on: boolean, go: (v: boolean) => void, hint?: string) => <label className="check between" title={hint}>{label}<input type="checkbox" role="switch" checked={on} onChange={e => go(e.target.checked)} /></label>
  const span = (key: RangeKey, i: 0 | 1, v: string) => { const now = f.spans[key] ?? ['', '']; set({ spans: { ...f.spans, [key]: i ? [now[0], v] : [v, now[1]] } }) }
  return <div className="form">
    <label className="stacked">Stock<input className="input" type="search" placeholder="Eg: HDFCBANK" value={f.q} onChange={e => set({ q: e.target.value })} /></label>
    <label className="stacked">Sector<select className="input" value={f.sector} onChange={e => set({ sector: e.target.value })}><option value="">All</option>{sectors.map(x => <option key={x}>{x}</option>)}</select></label>
    <label className="stacked">Expiry<select className="input" value={s.month} onChange={e => set({ month: e.target.value })}>{s.months.map(m => <option key={m} value={m}>{monthName(m)}</option>)}</select></label>
    <button className="link" onClick={() => setHelp(true)}>Expiry missing?</button>
    {toggle('Liquid only', f.liquid, v => set({ liquid: v }), s.liquid ? `The 50 stocks with the most money traded in the cash market on each of the last two days (${s.liquid} in all), and the indices` : 'Share volumes are still being downloaded, so nothing is left out yet')}
    {toggle('Volume spike', f.spike, v => set({ spike: v }), `At least ${SPIKE} times the usual number of shares traded. This cut-off is this app’s own.`)}
    {toggle('Upcoming events', f.events, v => set({ events: v }), 'Results, dividend, split or bonus in the next 30 days')}
    {toggle('My watchlist', f.watch, v => set({ watch: v }))}
    <h3 title={ACTION_RULE}>OI action{counted && <small className="mut"> {counted}</small>}</h3>
    {ACTIONS.map(a => <div key={a.side} role="group" aria-label={a.side}><span className={`tag ${a.tone}`}>{a.side}</span>{a.kinds.map(([kind, label]) => <div key={kind}>{toggle(label, f.kinds.includes(kind), v => set({ kinds: v ? [...f.kinds, kind] : f.kinds.filter(k => k !== kind) }))}</div>)}</div>)}
    {RANGES.map(({ key, title, hint }) => <fieldset key={key} title={hint}><legend>{title}{key === 'ivp' && <span className="r"><button type="button" className="link" onClick={() => set({ spans: { ...f.spans, ivp: ['', '20'] } })}>Low</button><button type="button" className="link" onClick={() => set({ spans: { ...f.spans, ivp: ['80', ''] } })}>High</button></span>}</legend>
      <div className="r">{([0, 1] as const).map(i => <input key={i} className="input" type="number" step="any" placeholder={i ? 'Max' : 'Min'} aria-label={`${i ? 'Max' : 'Min'} ${title}`} value={f.spans[key]?.[i] ?? ''} onChange={e => span(key, i, e.target.value)} />)}</div></fieldset>)}
    <button className="btn" onClick={() => set({ ...none, month: s.month })}>Reset filters</button>
    {help && <Dialog title="Which expiries are here" onClose={() => setHelp(false)}><p>The screener compares names, so it uses only expiries that every name has: the monthly ones that also have a future. Three months are listed at a time, and a new one appears the day after the nearest expires.</p>
      <p>Weekly expiries exist only for NIFTY and SENSEX. For those, and for months further out, open the option chain of that index.</p>{desk.error && <p className="error">{desk.error}</p>}</Dialog>}
  </div>
}

function download(rows: ScreenRow[], s: Screen) {
  const fields = ['symbol', 'name', 'sector', 'expiry', 'future', 'future_change', 'atm_iv', 'atm_iv_change', 'ivp', 'result', 'volume_ratio', 'oi_change', 'month_oi_change', 'oi_action', 'oi_live', 'near_pcr', 'month_pcr', 'max_pain', 'close', 'change', 'change_5d', 'change_20d', 'iv', 'rv', 'lots'] as const
  const heads = ['Stock', 'Company', 'Sector', 'Expiry', 'Future', 'Future % change', 'ATM IV %', 'IV change', 'IVP', 'Result', 'Volume x usual', 'OI % change, 3 months', 'OI % change, 1 month', 'OI action', 'OI count', 'PCR', 'PCR of this expiry', 'Max pain', 'Price', '1 day %', '5 days %', '20 days %', '30-day IV %', 'Actual volatility %', 'Option lots']
  const percent = new Set<string>(['future_change', 'atm_iv', 'atm_iv_change', 'ivp', 'oi_change', 'month_oi_change', 'change', 'change_5d', 'change_20d', 'iv', 'rv'])
  const cell = (r: ScreenRow, k: (typeof fields)[number]) => { const v = r[k]; return k === 'oi_live' ? basis(r.oi_live) : v == null ? '' : typeof v === 'number' ? String(Math.round(v * (percent.has(k) ? 100 : 1) * 100) / 100) : `"${String(v).replace(/"/g, '""')}"` }
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob(['\ufeff' + [heads.join(','), ...rows.map(r => fields.map(k => cell(r, k)).join(','))].join('\n')], { type: 'text/csv' })) // the mark makes Excel read it as UTF-8
  a.download = `screener_${s.month}_${(s.at ?? s.day ?? '').slice(0, 16).replace(/[:T]/g, '-')}.csv`
  a.click()
  URL.revokeObjectURL(a.href)
}

const resultOf = (r: ScreenRow): ReactNode => isIndex(r) ? <span className="mut">N/A</span> : r.result ? <span title={day(r.result)}>{shortDay(r.result)}</span> : <span className="mut" title="Not announced yet">TBA</span>
const pcrOf = (r: ScreenRow): ReactNode => r.near_pcr == null ? DASH : <Hint tip={<table><thead><tr><th scope="col">Expiry</th><th scope="col">PCR</th></tr></thead><tbody>{r.pcrs.map(([e, v, counted]) => <tr key={e} className={counted ? undefined : 'mut'}><th scope="row">{shortDay(e)}</th><td>{num(v)}{!counted && ' *'}</td></tr>)}</tbody>{r.pcrs.some(x => !x[2]) && <tfoot><tr><td colSpan={2}>* not in the total</td></tr></tfoot>}</table>}>{num(r.near_pcr)}</Hint>
const label = (r: ScreenRow) => isIndex(r) ? `${r.symbol} (Monthly)` : r.symbol

function Details({ r, onGo, onClose, desk }: { r: ScreenRow; onGo: Go; onClose: () => void; desk: Desk }) {
  const facts: [string, ReactNode][] = [['Future', <>{num(r.future)} <small><Pct v={r.future_change} d={2} /></small></>], ['ATM IV', <>{pct(r.atm_iv)} <small>{signed(r.atm_iv_change == null ? null : r.atm_iv_change * 100, 1)}</small></>], ['IVP', r.ivp == null ? DASH : num(r.ivp * 100, 0)],
    ['OI change, 3 months', <>{signedPct(r.oi_change)} <Basis live={r.oi_live} /></>], ['OI change, 1 month', <>{signedPct(r.month_oi_change)} <Basis live={r.oi_live} /></>], ['PCR', pcrOf(r)], ['Max pain', strike(r.max_pain)], ['Volume', times(r.volume_ratio)], ['Result', resultOf(r)], ['OI action', <span title={ACTION_RULE}><Reading v={r.oi_action} /> {r.oi_action && <Basis live={r.oi_live} />}</span>]]
  return <Dialog title={r.name ? `${r.symbol}, ${r.name}` : label(r)} onClose={onClose}>
    <p className="mut">{r.sector}, {shortDay(r.expiry)} expiry</p><dl className="facts three">{facts.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
    {r.event && <p className="note">{r.event.kind} on {weekday(r.event.day)}: {r.event.detail}</p>}
    <div className="r wrap">{PLACES.map(([id, name]) => <button key={id} className="btn" onClick={() => onGo(r.symbol, id)}>{name}</button>)}<Star desk={desk} symbol={r.symbol} text /></div></Dialog>
}

function HeatMap({ rows, sort, onSort, onOpen, onGo }: { rows: ScreenRow[]; sort: { key: Key; down: boolean }; onSort: (s: { key: Key; down: boolean }) => void; onOpen: (r: ScreenRow) => void; onGo: Go }) {
  const shown = [...rows].sort((a, b) => lastFirst(value(a, sort.key), value(b, sort.key), sort.down))
  const top = Math.max(0.02, ...rows.map(r => Math.abs(r.future_change ?? 0)).sort((a, b) => a - b).slice(0, Math.ceil(rows.length * 0.95))) // one wild share should not wash out the rest
  const paint = (v: number | null) => v == null || Math.abs(v) < 0.00005 ? 'var(--neutral-soft)' : `color-mix(in srgb, var(${v > 0 ? '--up' : '--dn'}) ${Math.round(10 + 45 * Math.sqrt(Math.min(1, Math.abs(v) / top)))}%, var(--card))`
  return <><div className="r wrap switches"><label className="check">Sort by<select className="input" value={sort.key} onChange={e => onSort({ key: e.target.value as Key, down: e.target.value !== 'symbol' })}>{HEAT.map(x => <option key={x.key} value={x.key}>{x.title}</option>)}</select></label>
    <button className="btn mini" onClick={() => onSort({ ...sort, down: !sort.down })}>{sort.down ? 'Highest first ↓' : 'Lowest first ↑'}</button><span className="note">Colour shows the day’s change of the future: green is up, red is down.</span></div>
    <ul className="heat-tiles">{shown.map(r => <li key={r.symbol} style={{ background: paint(r.future_change) }}><button className="tile-main" onClick={() => onGo(r.symbol, 'stockdata')} title={`Open ${r.symbol}`}><span className="r between"><small>Fut. price</small><small>{num(r.future)}</small></span><b className="big">{signedPct(r.future_change, 2)}</b>
      <b>{r.symbol}</b><span className="r between"><small>ATM IV</small><small>{num(r.atm_iv == null ? null : r.atm_iv * 100, 1)} {r.atm_iv_change != null && `(${signed(r.atm_iv_change * 100, 1)})`}</small></span></button>
      <button className="x" aria-label={`All figures of ${r.symbol}`} onClick={() => onOpen(r)}>i</button></li>)}</ul></>
}

export default function Screener({ onGo, desk }: { onGo: Go; desk: Desk }) {
  const [s, setS] = useState<Screen | null>(null), [error, setError] = useState(''), [state, setState] = useState(kept)
  const [page, setPage] = useState(1), [open, setOpen] = useState<ScreenRow | null>(null), [filters, setFilters] = useState(false)
  const change = (c: Partial<typeof kept>) => { setState(kept = { ...state, ...c }); if (!('all' in c)) setPage(1) }
  const { f, view, all, size, sort, heat } = state
  useEffect(() => {
    const abort = new AbortController()
    let timer = 0
    const load = () => {
      if (document.hidden) { timer = window.setTimeout(load, 2000); return }
      api.screener(abort.signal, f.month).then(x => { setS(x); setError(''); if (x.live) timer = window.setTimeout(load, REFRESH_MS) }).catch(e => { if (!abort.signal.aborted) { setError((e as Error).message); timer = window.setTimeout(load, REFRESH_MS) } })
    }
    load()
    return () => { abort.abort(); clearTimeout(timer) }
  }, [f.month])
  const shown = useMemo(() => (s?.rows ?? []).filter(r => keeps(r, f, desk)).sort((a, b) => (sort.key === 'symbol' ? +isIndex(b) - +isIndex(a) : 0) || lastFirst(value(a, sort.key), value(b, sort.key), sort.down)), [s, f, desk, sort])
  useExplain('fno.screener', s && { month: s.month, symbols: shown.length < s.rows.length ? names(shown.map(r => r.symbol)) : null, watch: f.watch })
  if (!s) return <Card><p className="empty">{error || 'Reading a year of closes for every F&O name…'}</p></Card>
  const cols = COLS.filter(c => all || !c.extra), pages = Math.max(1, Math.ceil(shown.length / size)), at = Math.min(page, pages)
  const active = +!!f.q + +!!f.sector + +f.spike + +f.events + +f.watch + f.kinds.length + RANGES.filter(r => f.spans[r.key]?.some(Boolean)).length
  const head = (key: Key, title: ReactNode, hint?: string) => <th key={key} scope="col" title={hint} aria-sort={sort.key === key ? (sort.down ? 'descending' : 'ascending') : undefined}>
    <button className="sort" aria-pressed={sort.key === key} onClick={() => change({ sort: { key, down: sort.key === key ? !sort.down : key !== 'symbol' && key !== 'result' } })}>{title}{sort.key === key && (sort.down ? ' ↓' : ' ↑')}</button></th>
  const cell = (r: ScreenRow, k: Key): ReactNode => {
    const v = value(r, k) as number | null
    if (k === 'future') return <>{num(r.future)} <small><Pct v={r.future_change} d={2} /></small></>
    if (k === 'atm_iv') return num(v == null ? null : v * 100, 1)
    if (k === 'atm_iv_change') return <Move v={v == null ? null : v * 100} d={1} />
    if (k === 'ivp') return num(v == null ? null : v * 100, 0)
    if (k === 'result') return resultOf(r)
    if (k === 'volume_ratio') return isIndex(r) ? <span className="mut">{DASH}</span> : <span className={(v ?? 0) >= SPIKE ? 'strong' : undefined}>{times(v)}</span>
    if (k === 'oi_change') return <span title={[r.oi_action, `${basis(r.oi_live)} count`].filter(Boolean).join(', ')}><Pct v={v} /></span>
    if (k === 'month_oi_change') return <span title={`${basis(r.oi_live)} count`}><Pct v={v} /></span>
    if (k === 'near_pcr') return pcrOf(r)
    if (k === 'max_pain') return strike(v)
    if (k === 'change' || k === 'change_5d' || k === 'change_20d') return <Pct v={v} />
    return k === 'gap' ? num(v == null ? null : v * 100, 1) : num(v, k === 'lots' ? 0 : 2)
  }
  return <div className="screen"><section className={`card filter-side${filters ? ' open' : ''}`} aria-label="Filters"><button className="btn show-filters" aria-expanded={filters} onClick={() => setFilters(!filters)}>Filters{active > 0 && ` (${active})`} {filters ? '▴' : '▾'}</button><Filter s={s} f={f} desk={desk} set={c => change({ f: { ...f, ...c } })} /></section>
    <div className="stack">
      {(error || s.note) && <div className="notice bad" role="alert"><span>{error || s.note}</span></div>}
      <Card title={`${shown.length} ${shown.length === 1 ? 'name' : 'names'}, ${monthName(s.month)} expiry`} sub={s.live && s.at ? `Live from Kite at ${clock(s.at)}, refreshed every 30 seconds. PCR and max pain are from the last close. The exchange’s final open interest can be far below the live count.` : `Closing prices of ${s.day ? weekday(s.day) : 'the last session'}.`} right={<>
        <Seg blue label="View" value={view} onChange={v => change({ view: v })} options={[{ id: 'table', label: 'Table' }, { id: 'heat', label: 'Heat map' }]} />
        {view === 'table' && <button className="btn" aria-pressed={all} onClick={() => change({ all: !all })}>More columns</button>}<button className="btn" disabled={!shown.length} onClick={() => download(shown, s)} title="A CSV file, which Excel opens">Download for Excel</button></>}>
        {!shown.length ? <p className="empty">Nothing matches these filters.</p> : view === 'heat' ? <HeatMap rows={shown} sort={heat} onSort={h => change({ heat: h })} onOpen={setOpen} onGo={onGo} /> : <>
          <div className="scroll"><table className="plain screener"><thead><tr>{head('symbol', 'Stock')}{cols.map(c => head(c.key, c.key === 'oi_change' || c.key === 'month_oi_change' ? <>{c.title}<small className="count">{countOf(shown)}</small></> : c.title, c.hint))}{all && <><th scope="col" className="l">30 days</th><th scope="col" title={ACTION_RULE}>OI action</th></>}</tr></thead>
            <tbody>{shown.slice((at - 1) * size, at * size).map(r => <tr key={r.symbol}><th scope="row"><span className="r"><Star desk={desk} symbol={r.symbol} /><button className="name grow" title={r.name || undefined} onClick={() => onGo(r.symbol, 'stockdata')}>{label(r)}</button><Shortcuts symbol={r.symbol} onGo={onGo} desk={desk} /></span><Quick symbol={r.symbol} onGo={onGo} desk={desk} /></th>
              {cols.map(c => <td key={c.key}>{cell(r, c.key)}</td>)}{all && <><td className="l"><Spark values={r.spark} /></td><td><Reading v={r.oi_action} /> {r.oi_action && <Basis live={r.oi_live} />}</td></>}</tr>)}</tbody></table></div>
          <Pager page={at} pages={pages} size={size} onPage={setPage} onSize={n => change({ size: n })} /></>}
      </Card>
      <details className="card learn"><summary>Read this before you trade on it</summary><p>The screener only sorts and counts. A name at the top of a list is not a suggestion to buy or sell it.</p><p>A cheap or expensive IVP compares a name with its own past year, not with other names. Results, court rulings and other events can justify a high reading, and volatility usually falls right after them.</p>
        <p>Open interest falls in the last week before an expiry simply because positions move to the next month, so a drop in one month says little about direction. The three months together are steadier. While the market is open the count comes live and can be far above the exchange’s final one: on 23 December 2026 NIFTY’s showed +14.1% live and +3.7% in the closing file. In thinly traded names a single trade can move IV, PCR and max pain a lot. Check the option chain for real bids and offers first.</p></details>
    </div>
    {open && <Details r={open} desk={desk} onGo={onGo} onClose={() => setOpen(null)} />}</div>
}
