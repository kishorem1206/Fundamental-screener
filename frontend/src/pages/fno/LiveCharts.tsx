/** Eleven charts of one symbol on a shared time axis: straddles, open interest, PCR, max pain and volatility. */
import { useExplain } from '../../insights/useExplain'
import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import type { ChartLeg, StrategyLine, TimeCharts } from './api'
import { HEIGHT, lineFor, LookDialog, SetList, specs, useLook, useTime, type Within } from './charttools'
import { compact, DASH, num, shortDay, signed, signedCompact, strike } from './format'
import { icons } from './icons'
import { colorOf, movedBy, MoveNote, nameOf, useSets, useStrikes } from './sets'
import { big, ends, inView, Loading, makeHover, plain, TimeChart, TimeNav, TimeStrip, useTimeCharts, type TimeLine } from './timecharts'
import { Card, Dialog, Menu, Seg } from './ui'

const CHARTS = {
  auto: 'Moving ATM straddle', sets: 'Straddles and strangles', oi: 'Open interest, options', oiChange: 'Open interest change, options', pcr: 'PCR', pain: 'Max pain',
  fut: 'Open interest, futures', futChange: 'Open interest change, futures', iv: 'Option IV', vix: 'India VIX', ivp: 'IV percentile',
} as const
type Id = keyof typeof CHARTS
const ABOUT: Record<Id, string> = {
  auto: 'CE and PE at the strike nearest the price at each point, added together',
  sets: 'The strategies you chose, per share',
  oi: 'Contracts still open, in shares',
  oiChange: 'Since the point before, in the same contracts',
  pcr: 'PE open interest divided by CE open interest',
  pain: 'The expiry price at which option holders as a group would receive the least',
  fut: 'Futures contracts still open, in shares',
  futChange: 'Since the point before',
  iv: 'The yearly volatility that option prices imply',
  vix: 'NSE’s 30-day volatility figure for NIFTY',
  ivp: 'Share of the past year’s closes with a lower ATM IV',
}
const MOST_EXPIRIES = 6, MOST_IV = 5
const VWAP = '9 3 2 3', MANY = [5, 10, 15, 20, 30, 50]

const priced = (v: number) => num(v), bigTick = (v: number, step: number) => big(v, step), oiText = (v: number) => compact(v), changeText = (v: number) => signedCompact(v)
const percent = (v: number) => `${num(v * 100, 1)}%`, two = (v: number) => num(v, 2), whole = (v: number) => strike(v), rank = (v: number) => num(v * 100, 0)

type Pick = string[] | null // no list means the nearest expiry at each point
interface Strikes { each: number | null; own: number[] | null } // so many each side of the money, or a list; neither means all

const When = ({ value, onChange }: { value: boolean; onChange: (auto: boolean) => void }) =>
  <Seg blue label="Expiry" value={value ? 'auto' : 'own'} onChange={v => onChange(v === 'auto')} options={[{ id: 'auto', label: 'Automatic', title: 'The nearest expiry at each point' }, { id: 'own', label: 'Manual' }]} />

function Expiries({ list, on, onFlip, one, most = 40 }: { list: string[]; on: string[]; onFlip: (e: string) => void; one?: string; most?: number }) {
  return <div className="ticks" role={one ? 'radiogroup' : 'group'} aria-label="Expiries">{list.map(e =>
    <label key={e} className="check"><input type={one ? 'radio' : 'checkbox'} name={one} checked={on.includes(e)} disabled={!on.includes(e) && !one && on.length >= most} onChange={() => onFlip(e)} />{shortDay(e)}</label>)}</div>
}
const flip = (on: string[], e: string) => (on.includes(e) ? (on.length > 1 ? on.filter(x => x !== e) : on) : [...on, e].sort())

/** Automatic or a choice of expiries. `single` allows only one. */
function ExpiryPick({ id, list, value, onChange, single }: { id: string; list: string[]; value: Pick; onChange: (v: Pick) => void; single?: boolean }) {
  return <><When value={!value} onChange={auto => onChange(auto ? null : list.slice(0, 1))} />
    {value ? <Expiries list={list} on={value} one={single ? id : undefined} onFlip={e => onChange(single ? [e] : flip(value, e))} /> : <p className="note">Nearest expiry{list[0] && `, now ${shortDay(list[0])}`}</p>}</>
}

function StrikeDialog({ all, atm, on, most, onSave, onClose }: { all: number[]; atm: number; on: number[]; most?: number; onSave: (s: number[]) => void; onClose: () => void }) {
  const [picked, setPicked] = useState(() => new Set(on)), [find, setFind] = useState('')
  const full = !!most && picked.size >= most, shown = all.filter(k => String(k).includes(find.replace(/\D/g, '')))
  const grid = useRef<HTMLDivElement>(null)
  useEffect(() => { const frame = requestAnimationFrame(() => grid.current?.querySelector('.tag')?.scrollIntoView({ block: 'center' })); return () => cancelAnimationFrame(frame) }, [])
  const put = (k: number) => setPicked(was => { const next = new Set(was); if (!next.delete(k)) next.add(k); return next })
  return <Dialog wide title="Choose strikes" onClose={onClose} foot={<><span className="note">{picked.size} chosen{most ? `, up to ${most}` : ''}</span><span className="grow" /><button className="btn" onClick={onClose}>Cancel</button>
    <button className="btn dark" disabled={!picked.size} onClick={() => onSave([...picked].sort((a, b) => a - b))}>Apply</button></>}>
    <div className="r wrap"><input className="input grow" placeholder="Find a strike" aria-label="Find a strike" inputMode="numeric" value={find} onChange={e => setFind(e.target.value)} />
      {!most && <button className="btn" onClick={() => setPicked(new Set([...picked, ...shown]))}>{find ? 'Tick these' : 'Tick all'}</button>}<button className="btn" onClick={() => setPicked(new Set())}>Untick all</button></div>
    <div className="strike-grid" ref={grid}>{shown.map(k => <label key={k} className="check"><input type="checkbox" checked={picked.has(k)} disabled={full && !picked.has(k)} onChange={() => put(k)} />{strike(k)}{k === atm && <span className="tag">ATM</span>}</label>)}</div>
  </Dialog>
}

const around = (all: number[], atm: number, each: number) => { const i = all.indexOf(atm); return i < 0 ? all : all.slice(Math.max(0, i - each), i + each + 1) }
/** The strikes to send: null for all, undefined while the list is still loading. */
const strikesOf = (s: Strikes, known: ReturnType<typeof useStrikes>) => (s.own ?? (s.each == null ? null : known ? around(known.strikes, known.atm, s.each) : undefined))

function StrikePick({ value, onChange, known }: { value: Strikes; onChange: (s: Strikes) => void; known: ReturnType<typeof useStrikes> }) {
  const [open, setOpen] = useState(false), sent = strikesOf(value, known) ?? known?.strikes ?? []
  return <><label className="field"><span>Strikes each side of ATM</span><select className="input" value={value.own ? 'own' : value.each ?? 'all'} onChange={e => (e.target.value === 'own' ? setOpen(true) : onChange({ each: e.target.value === 'all' ? null : +e.target.value, own: null }))}>
      <option value="all">All</option>{MANY.map(n => <option key={n}>{n}</option>)}<option value="own">Chosen</option></select></label>
    <p className="note">{!sent.length ? 'Loading strikes…' : value.own ? `${sent.length} chosen, ${strike(sent[0])} to ${strike(sent[sent.length - 1])}` : `${strike(sent[0])} to ${strike(sent[sent.length - 1])}${value.each != null ? ', around today’s ATM strike' : ''}`}</p>
    <button className="link" disabled={!known} onClick={() => setOpen(true)}>Choose strikes</button>
    {open && known && <StrikeDialog all={known.strikes} atm={known.atm} on={value.own ?? (value.each == null ? [] : sent)} onClose={() => setOpen(false)} onSave={own => { onChange({ each: null, own }); setOpen(false) }} />}</>
}

const last = (v: (number | null)[] | null | undefined) => v?.[v.length - 1]

export default function LiveCharts({ symbol, within, onBuilder, onStraddles, info }: { symbol: string; within: Within; onBuilder: (legs: ChartLeg[]) => void; onStraddles: () => void; info: ReactNode }) {
  const [look, setLook] = useLook(), time = useTime(within), { every } = time
  const [hover] = useState(makeHover), [settings, setSettings] = useState(false)
  const [autos, setAutos] = useState<{ expiry: string | null; slot: number }[]>([{ expiry: null, slot: 0 }])
  const [show, setShow] = useState<Record<'auto' | 'sets', [ltp: boolean, vwap: boolean]>>({ auto: [true, false], sets: [true, false] })
  const [oiAt, setOiAt] = useState<Record<'oi' | 'oiChange' | 'pcr', Pick>>({ oi: null, oiChange: null, pcr: null })
  const [oiStrikes, setOiStrikes] = useState<Record<'oi' | 'oiChange' | 'pcr', Strikes>>({ oi: { each: null, own: null }, oiChange: { each: null, own: null }, pcr: { each: null, own: null } })
  const [oneAt, setOneAt] = useState<Record<'pain' | 'iv' | 'ivp', Pick>>({ pain: null, iv: null, ivp: null })
  const [months, setMonths] = useState<Record<'fut' | 'futChange', Pick>>({ fut: null, futChange: null })
  const [ivStrikes, setIvStrikes] = useState<number[] | null>(null), [choosing, setChoosing] = useState(false)
  const [known, setKnown] = useState<{ expiries: string[]; futures: string[]; atm: number | null }>({ expiries: [], futures: [], atm: null })
  const [sets, setSets] = useSets(symbol, known.expiries[0], known.atm)

  const near = known.expiries.slice(0, 1), list = known.expiries.slice(0, 8)
  const grids = { oi: useStrikes(symbol, oiAt.oi ?? near), oiChange: useStrikes(symbol, oiAt.oiChange ?? near), pcr: useStrikes(symbol, oiAt.pcr ?? near) }
  const ivGrid = useStrikes(symbol, oneAt.iv ?? near)
  const on = (id: Id) => !look.off.includes(id)
  const oiAsk = (id: 'oi' | 'oiChange' | 'pcr') => { const s = strikesOf(oiStrikes[id], grids[id]); return on(id) && s !== undefined ? { expiries: oiAt[id], strikes: s } : undefined }
  const month = (id: 'fut' | 'futChange') => (on(id) ? months[id] ?? known.futures.slice(0, 1) : undefined)
  const expiry = (id: 'pain' | 'iv' | 'ivp') => oneAt[id]?.[0] ?? null
  const autoSpecs = on('auto') ? autos.map(a => ({ expiry: a.expiry, legs: null })) : []
  const wanted = {
    symbol, every, years: +time.years, strategies: [...autoSpecs, ...(on('sets') ? specs(sets) : [])], oi: oiAsk('oi'), oi_change: oiAsk('oiChange'), pcr: oiAsk('pcr'),
    max_pain: on('pain') ? { expiry: expiry('pain') } : undefined, futures: month('fut'), futures_change: month('futChange'),
    iv: on('iv') ? { expiry: expiry('iv'), strikes: ivStrikes } : undefined, ivp: on('ivp') ? { expiry: expiry('ivp') } : undefined, vix: on('vix') }
  const { d, asked, lineOf, error } = useTimeCharts(wanted)
  const autoShown = show.auto[0] ? autoSpecs : [] // the summary gives prices, so a chart that draws only VWAP is left out
  useExplain('fno.live', !d?.at.length || d.loading ? null : { ...wanted, strategies: [...autoShown, ...(on('sets') && show.sets[0] ? specs(sets.filter(s => !s.hidden)) : [])], autos: autoShown.length, ...inView(time.span, d.at) })
  if (d && (d.expiries.join() !== known.expiries.join() || (d.futures_listed.length > 0 && d.futures_listed.join() !== known.futures.join()) || (known.atm == null && d.atm != null)))
    setKnown({ expiries: d.expiries, futures: d.futures_listed.length ? d.futures_listed : known.futures, atm: known.atm ?? d.atm })

  const span = d ? ends(time.span, d.at.length) : ([0, 0] as [number, number]), n = d?.at.length ?? 0
  const spot = useMemo(() => d && { name: symbol, values: d.spot, before: d.spot_before }, [d, symbol])
  const level = useMemo(() => spot && { ...spot, shared: true }, [spot])

  /** LTP solid, VWAP broken, both in the colour of the strategy. */
  const drawn = (id: 'auto' | 'sets', items: { name: string; color: string; line: StrategyLine | null }[]): TimeLine[] => items.flatMap(({ name, color, line }) => (!line ? [] : [
    ...(show[id][0] ? [{ name, color, values: line.price, note: (i: number) => <><MoveNote v={movedBy(line, i)} />{id === 'auto' && line.strike[i] != null && <span className="mut">at {strike(line.strike[i])}</span>}</> }] : []),
    ...(show[id][1] && every !== '1d' ? [{ name: `${name}, VWAP`, color, values: line.vwap, dash: VWAP }] : [])]))
  const autoLines = useMemo(() => drawn('auto', autos.map(a => ({ name: a.expiry ? shortDay(a.expiry) : 'Nearest expiry', color: colorOf(a.slot), line: lineOf({ expiry: a.expiry, legs: null }) }))), [autos, lineOf, show, every]) // eslint-disable-line react-hooks/exhaustive-deps
  const setLines = useMemo(() => drawn('sets', sets.filter(s => !s.hidden).map(s => ({ name: nameOf(s), color: colorOf(s.slot), line: lineFor(lineOf, s) }))), [sets, lineOf, show, every]) // eslint-disable-line react-hooks/exhaustive-deps
  const rest = useMemo(() => {
    const one = (name: string, v: (number | null)[] | null | undefined, color = 'var(--s1)'): TimeLine[] => (v ? [{ name, color, values: v }] : [])
    const both = (v: { ce: (number | null)[]; pe: (number | null)[] } | undefined): TimeLine[] => (v ? [{ name: 'CE', color: 'var(--s1)', values: v.ce }, { name: 'PE', color: 'var(--s2)', values: v.pe }] : [])
    const at = (asked?.iv as { strikes: number[] | null } | undefined)?.strikes
    return { oi: both(d?.oi), oiChange: both(d?.oi_change), pcr: one('PCR', d?.pcr?.pcr), pain: one('Max pain', d?.max_pain), fut: one('Futures', d?.futures), futChange: one('Futures', d?.futures_change),
      iv: (d?.iv ?? []).map((values, i) => ({ name: at ? `${strike(at[i])} IV` : 'ATM IV', color: colorOf(i), values })), vix: one('India VIX', d?.vix), ivp: one('IV percentile', d?.ivp) }
  }, [d, asked])

  const chart = (id: Id, lines: TimeLine[], format: (v: number) => string, more: { tick?: (v: number, step: number) => string; zero?: boolean; ready?: boolean; empty?: string } = {}) =>
    d ? <TimeChart label={CHARTS[id]} at={d.at} span={span} hover={hover} lines={lines} spot={look.noSpot.includes(id) ? undefined : (id === 'pain' ? level : spot) ?? undefined} format={format} tick={more.tick} zero={more.zero} height={HEIGHT[look.size]}
      waiting={!!d.loading && more.ready === false} empty={more.empty} /> : <p className="empty" style={{ minHeight: HEIGHT[look.size] }}>{error ? 'No figures to show yet.' : 'Loading…'}</p>
  const shareBox = (id: Id) => <label className="check"><input type="checkbox" checked={!look.noSpot.includes(id)} onChange={e => setLook({ noSpot: e.target.checked ? look.noSpot.filter(x => x !== id) : [...look.noSpot, id] })} />Show {symbol} price</label>
  const priceBoxes = (id: 'auto' | 'sets') => <div className="r wrap">{(['LTP', 'VWAP'] as const).map((name, i) => <label key={name} className="check" title={i ? (every === '1d' ? 'Needs prices within the day' : 'Average price paid since the day began, weighted by volume') : 'Last traded price'}>
    <input type="checkbox" checked={show[id][i] && !(i && every === '1d')} disabled={!!i && every === '1d'} onChange={e => setShow({ ...show, [id]: show[id].map((x, j) => (j === i ? e.target.checked : x)) as [boolean, boolean] })} />{name}</label>)}</div>
  const now = (value: ReactNode) => <p className="now"><span>Now</span><b>{value}</b></p>
  const oiSide = (id: 'oi' | 'oiChange' | 'pcr') => <><ExpiryPick id={id} list={list} value={oiAt[id]} onChange={v => setOiAt({ ...oiAt, [id]: v })} /><StrikePick value={oiStrikes[id]} known={grids[id]} onChange={v => setOiStrikes({ ...oiStrikes, [id]: v })} />{shareBox(id)}</>
  const futSide = (id: 'fut' | 'futChange', value: string) => <>{now(value)}{every === '1d' ? <p className="note">All months together. A month’s contracts drop out when it expires.</p> : <Expiries list={known.futures} on={month(id) ?? []} onFlip={e => setMonths({ ...months, [id]: flip(month(id) ?? [], e) })} />}{shareBox(id)}</>
  const single = (id: 'pain' | 'iv' | 'ivp') => <ExpiryPick id={id} single list={list} value={oneAt[id]} onChange={v => setOneAt({ ...oneAt, [id]: v })} />
  const shown = (v: number | null | undefined, f: (v: number) => string) => (v == null ? DASH : f(v))
  const straddle = lineOf({ expiry: autos[0]?.expiry ?? null, legs: null }), usedAtm = last(straddle?.strike) ?? d?.atm

  const cards: Record<Id, () => [side: ReactNode, chart: ReactNode]> = {
    auto: () => [<>{priceBoxes('auto')}
      <div className="ticks" role="group" aria-label="Expiries">{[null, ...list].map(e => { const held = autos.find(a => a.expiry === e); return <label key={e ?? 'near'} className="check"><input type="checkbox" checked={!!held} disabled={!held && autos.length >= MOST_EXPIRIES}
        onChange={() => setAutos(held ? (autos.length > 1 ? autos.filter(a => a !== held) : autos) : [...autos, { expiry: e, slot: Array.from({ length: 8 }, (_, i) => i).find(i => !autos.some(a => a.slot === i))! }])} />{e ? shortDay(e) : 'Nearest'}</label> })}</div>
      <p className="note">ATM strike {usedAtm ? strike(usedAtm) : DASH}</p>{shareBox('auto')}</>, chart('auto', autoLines, priced, { tick: plain, ready: autoLines.length > 0, empty: !show.auto[0] && !show.auto[1] ? 'Tick LTP or VWAP to draw a line.' : undefined })],
    sets: () => [<>{priceBoxes('sets')}<SetList symbol={symbol} sets={sets} change={setSets} d={d} lineOf={lineOf} onBuilder={onBuilder} />{shareBox('sets')}<button className="link" onClick={onStraddles}>Leg prices, open interest and VWAP</button></>,
      chart('sets', setLines, priced, { tick: plain, ready: setLines.length > 0, empty: sets.some(s => !s.hidden) ? undefined : 'Add or show a strategy to draw it.' })],
    oi: () => [oiSide('oi'), chart('oi', rest.oi, oiText, { tick: bigTick, ready: !!d?.oi })],
    oiChange: () => [oiSide('oiChange'), chart('oiChange', rest.oiChange, changeText, { tick: bigTick, zero: true, ready: !!d?.oi_change })],
    pcr: () => [<>{now(shown(last(d?.pcr?.pcr), two))}{oiSide('pcr')}</>, chart('pcr', rest.pcr, two, { tick: plain, ready: !!d?.pcr })],
    pain: () => [<>{now(shown(last(d?.max_pain), whole))}{single('pain')}{shareBox('pain')}</>, chart('pain', rest.pain, whole, { ready: !!d?.max_pain })],
    fut: () => [futSide('fut', shown(last(d?.futures), oiText)), chart('fut', rest.fut, oiText, { tick: bigTick, ready: last(d?.futures) != null })],
    futChange: () => [futSide('futChange', shown(last(d?.futures_change), v => signed(v, 0))), chart('futChange', rest.futChange, changeText, { tick: bigTick, zero: true, ready: last(d?.futures) != null })],
    iv: () => [<>{now(shown(last(d?.iv?.[0]), percent))}{single('iv')}
      <Seg blue label="Strikes" value={ivStrikes ? 'own' : 'atm'} onChange={v => (v === 'atm' ? setIvStrikes(null) : setChoosing(true))} options={[{ id: 'atm', label: 'ATM strike' }, { id: 'own', label: 'Chosen' }]} />
      <p className="note">{ivStrikes ? ivStrikes.map(k => strike(k)).join(', ') : `ATM strike ${usedAtm ? strike(usedAtm) : DASH}`}</p>{ivStrikes && <button className="link" onClick={() => setChoosing(true)}>Choose strikes</button>}{shareBox('iv')}</>, chart('iv', rest.iv, percent, { ready: !!d?.iv })],
    vix: () => [<>{now(shown(last(d?.vix), two))}{shareBox('vix')}</>, chart('vix', rest.vix, two, { tick: plain })],
    ivp: () => [<>{now(shown(last(d?.ivp), rank))}{single('ivp')}<p className="note">ATM strike {usedAtm ? strike(usedAtm) : DASH}</p>{shareBox('ivp')}</>, chart('ivp', rest.ivp, rank, { ready: !!d?.ivp })],
  }
  const ids = (Object.keys(CHARTS) as Id[]).filter(on)
  return <>
    <TimeNav every={every} onEvery={time.setEvery} within={within.on} d={d} span={time.span} onSpan={time.setSpan} years={time.years} onYears={time.setYears}>
      {info}<button className="btn" onClick={() => setSettings(true)}>{icons.gear}Settings</button>
      <Menu label="Jump to a chart" button="Jump to ▾" items={ids.map(id => ({ label: CHARTS[id], go: () => document.getElementById(`chart-${id}`)?.scrollIntoView({ block: 'start' }) }))} /></TimeNav>
    <Loading d={d} error={error} />
    {ids.map(id => { const [side, plot] = cards[id](); return <section key={id} id={`chart-${id}`} className="card split" aria-label={CHARTS[id]}><div className="ctl"><h2>{CHARTS[id]}</h2><p className="note">{ABOUT[id]}</p>{side}</div><div className="plot">{plot}</div></section> })}
    {!ids.length && <Card><p className="empty">Every chart is switched off. Turn some on in Settings.</p></Card>}
    {n > 0 && <TimeStrip d={d as TimeCharts} span={time.span} onSpan={time.setSpan} hover={hover} />}
    {settings && <LookDialog look={look} change={setLook} charts={CHARTS} onClose={() => setSettings(false)} />}
    {choosing && ivGrid && <StrikeDialog all={ivGrid.strikes} atm={ivGrid.atm} on={ivStrikes ?? (ivGrid.atm ? [ivGrid.atm] : [])} most={MOST_IV} onClose={() => setChoosing(false)} onSave={s => { setIvStrikes(s); setChoosing(false) }} />}
  </>
}
