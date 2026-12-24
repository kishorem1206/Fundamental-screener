/** Open interest five ways: what changed at each strike, what is held at each strike, chosen strikes over time, all options over time, and futures over time. */
import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { api, type Chain, type Kind, type Roll, type StrikesAt } from './api'
import { useTime, type Within } from './charttools'
import { GroupedBars, Legend, LineChart } from './charts'
import { icons } from './icons'
import { compact, DASH, day, num, shortDay, signed, signedCompact, signedPct, strike, weekday } from './format'
import { Beside } from '../../insights/Explain'
import { useExplain } from '../../insights/useExplain'
import { DaySlider, Expiries, FULL_DAY, inReach, StrikeRange, USUAL, type Between, type Reach } from './OiControls'
import { CALL, ChangesTable, PUT, SIDES } from './Overview'
import { MultiStrike } from './MultiStrike'
import { DayPicker, plusDays, RangePicker, type Range } from './RangePicker'
import { useStrikes } from './sets'
import { Buildups, type Past } from './side'
import { big, ends, inView, Loading, makeHover, moment, TimeBars, TimeChart, TimeNav, TimeStrip, useTimeCharts } from './timecharts'
import { Card, Dialog, Seg, Stats } from './ui'

export const OI_TABS = { change: 'OI change', total: 'Open interest', strikes: 'Multi-strike OI', options: 'Option OI over time', futures: 'Futures OI over time' } as const
export type OiTab = keyof typeof OI_TABS
interface Props { symbol: string; within: Within; c: Chain | null; h: Past; expiries: string[]; info: ReactNode }

const RANGE = 6 // stored days in the first custom range
const HELP = {
  change: ['Each strike has two bars: contracts added since the start of the period, or closed if the bar is below zero.',
    'New PE open interest below the price is often read as support, because sellers there expect the price to stay above. New CE open interest above the price is often read as resistance.',
    'That reading assumes sellers opened the contracts. Every contract also has a buyer, and the exchange does not say who started it.',
    'Show OI draws all open contracts behind each bar, so a big change on a small base stands out.'],
  total: ['Each bar is every contract still open at that strike, in shares.',
    'The strikes with the most open interest are watched as resistance (CE) and support (PE). They can hold the price, or give way fast when it gets past them.',
    'Max pain is the price at which option buyers together would collect the least at expiry.'],
  pcr: ['PCR is PE open interest divided by CE open interest, over the expiries and all strikes chosen here.',
    'Above 1 means more PE than CE is open, often read as sellers expecting support below. For the nearest expiry of NIFTY, half of all closes since December 2021 were between 0.70 and 1.07, so 0.7 is not rare. Above 1.25 or below 0.6 happened on about one day in ten each. Explain compares today with days equally far from expiry.', 'It says how positions stand, not where the price goes next.'],
  strikes: ['Each line is every contract still open at one strike, in shares. A group adds up several strikes.', 'A rising line means new contracts are being opened there. A falling line means contracts are being closed.',
    'A CE strike above the price where open interest keeps rising is often read as resistance, and a PE strike below it as support. When the price crosses such a strike and its line falls fast, sellers may be getting out.'],
  options: ['The bars are all CE and all PE contracts still open at each close, for the expiries ticked. The line is PCR, PE divided by CE.', 'Totals drop after every expiry, because those contracts are gone. Compare days that are as far from their expiry.',
    'PCR rising with the price is often read as PE sellers expecting support. It describes positions, not where the price goes next.'],
  futures: ['Long buildup: price up, open interest up. New buyers are leading.', 'Short covering: price up, open interest down. Sellers are closing.', 'Short buildup: price down, open interest up. New sellers are leading.', 'Long unwinding: price down, open interest down. Buyers are closing.',
    'Striped bars are the two where contracts were closed. Around a monthly expiry many positions move to the next month, so a single day there says little.'],
}
const Help = ({ title, lines, onClose }: { title: string; lines: string[]; onClose: () => void }) => <Dialog title={title} onClose={onClose}><ul className="prose">{lines.map(x => <li key={x}>{x}</li>)}</ul></Dialog>
const sum = (v: number[]) => v.reduce((a, b) => a + b, 0)

/** The wanted expiries that can be chosen, or else the usual one. */
function usePicked(expiries: string[], usual: string | undefined) {
  const [picked, setPicked] = useState<string[]>([]), good = picked.filter(e => expiries.includes(e))
  return [good.length ? good : usual ? [usual] : [], setPicked] as const
}

interface Frame { at: string; ce: number[]; pe: number[] }
/** Plays bars from the first frame to the last. `pos` counts frames, with a fraction in between. */
function useReplay() {
  const [run, setRun] = useState<{ frames: Frame[]; pos: number } | null>(null), going = useRef(0), later = useRef(0)
  const stop = () => { cancelAnimationFrame(going.current); clearTimeout(later.current); setRun(null) }
  useEffect(() => () => { cancelAnimationFrame(going.current); clearTimeout(later.current) }, [])
  const play = (frames: Frame[]) => {
    stop()
    const began = performance.now(), each = frames.length > 2 ? 550 : 1800, last = frames.length - 1, jump = matchMedia('(prefers-reduced-motion: reduce)').matches
    const tick = (t: number) => {
      const pos = Math.min(Math.max(t - began, 0) / each, last)
      setRun({ frames, pos: jump ? Math.floor(pos) : pos })
      if (pos < last) going.current = requestAnimationFrame(tick); else later.current = window.setTimeout(() => setRun(null), 900)
    }
    going.current = requestAnimationFrame(tick)
  }
  const mix = (side: 'ce' | 'pe') => { const a = run!.frames[Math.floor(run!.pos)], z = run!.frames[Math.ceil(run!.pos)], part = run!.pos % 1; return a[side].map((v, i) => v + (z[side][i] - v) * part) }
  return { play, stop, now: run && { at: run.frames[Math.floor(run.pos + 1e-6)].at, ce: mix('ce'), pe: mix('pe') } }
}
const REPLAYED = 12 // moments of a day asked for

function ByStrike({ kind, symbol, within, c, h, expiries, info }: Props & { kind: 'change' | 'total' }) {
  const change = kind === 'change'
  const [mode, setMode] = useState<'day' | 'range'>('day'), [between, setBetween] = useState<Between>(FULL_DAY), [range, setRange] = useState<Range | null>(null)
  const [on, setOn] = useState<string | null>(null), [split, setSplit] = useState(true), [fetching, setFetching] = useState(false), replay = useReplay()
  const ranged = change && mode === 'range', past = !change && on != null, every = within.fresh && !ranged && !past ? '1m' : '1d'
  // Closed days offer the expiries alive on that day, also ones that have ended since.
  const [alive, setAlive] = useState<string[]>([]), choices = every === '1d' && alive.length ? alive : expiries, usual1 = ranged || past || !choices.includes(expiries[0]) ? choices[0] : expiries[0]
  const [picked, setPicked] = usePicked(choices, usual1), [reach, setReach] = useState<Reach>(USUAL), [behind, setBehind] = useState(false), [help, setHelp] = useState<keyof typeof HELP | null>(null)
  const moments = ranged ? { start: range && plusDays(range[0], -1), end: range?.[1] ?? null } : past ? { start: null, end: on } : every === '1m' ? between : FULL_DAY
  const { d, asked, error } = useTimeCharts({ symbol, every, years: every === '1d' ? 5 : 1, vix: true, by_strike: { expiries: picked, ...moments } })
  const at = d?.at ?? [], n = at.length, usual: Range = [at[Math.max(0, n - RANGE)] ?? '', at[n - 1] ?? '']
  useEffect(() => { if (ranged && !range && n) setRange([at[Math.max(0, n - RANGE)], at[n - 1]]) })
  // The figures on screen are for the last answer, which can be a moment behind the choices.
  const b = d?.by_strike && (asked?.by_strike as { expiries: string[] } | undefined)?.expiries.join() === picked.join() ? d.by_strike : null
  if (d?.by_strike?.expiries.length && d.by_strike.expiries.join() !== alive.join()) setAlive(d.by_strike.expiries)
  const days = useMemo(() => (every === '1d' ? at : [...new Set([...(h?.days ?? []).map(x => x.day), ...at.slice(-1).map(t => t.slice(0, 10))])]), [every, at, h])
  const today = useMemo(() => at.filter(t => t.slice(0, 10) === at[n - 1].slice(0, 10)), [at, n])

  const shown = b ? inReach(b.strikes, ranged || past ? b.spot[1] : d!.atm, reach) : [], from = b && shown.length ? b.strikes.indexOf(shown[0]) : 0, cut = (v: number[]) => v.slice(from, from + shown.length)
  const strikes = { expiries: picked, each: reach.each, low: reach.min ?? null, high: reach.max ?? null }
  useExplain(change ? 'fno.oi.change' : 'fno.oi.total', !shown.length ? null : change ? { symbol, every, mode, ...strikes, ...moments, show_oi: behind }
    : { symbol, every, ...strikes, on, show_change: split, chain: !past && c?.oi_change_basis && picked.includes(c.expiry) ? c.expiry : null })
  const end = b ? { ce: cut(b.now.ce), pe: cut(b.now.pe) } : { ce: [], pe: [] }, now = !change && replay.now?.ce.length === shown.length ? replay.now : end, was = b ? { ce: cut(b.was.ce), pe: cut(b.was.pe) } : now
  const bars = change ? { ce: now.ce.map((v, i) => v - was.ce[i]), pe: now.pe.map((v, i) => v - was.pe[i]) } : now
  const all = b ? { ce: sum(b.now.ce), pe: sum(b.now.pe), ceWas: sum(b.was.ce), peWas: sum(b.was.pe) } : null
  const top = (v: number[]) => (b && v.length ? b.strikes[v.reduce((m, x, i) => (x > v[m] ? i : m), 0)] : null)
  const spot = b?.spot ?? [null, null], endDay = (b?.end ?? '').slice(0, 10), vix = d?.vix ?? [], t = every === '1d' && b ? at.indexOf(b.end) : n - 1, vixNow = vix[t], vixWas = every === '1d' ? vix[t - 1] : null
  const intraday = every === '1m', title = !b ? OI_TABS[kind] : !change ? `Open interest on ${weekday(endDay)}` : ranged && range![0] !== endDay ? `OI change, ${day(range![0])} to ${day(endDay)}` : `OI change on ${weekday(endDay)}`
  const time = (iso: string | null, first: string) => (iso == null ? first : intraday ? moment(iso) : day(iso))
  const refs = [...(spot[1] != null ? [{ value: spot[1], label: `${symbol} ${num(spot[1])}` }] : []), ...(!change && picked.length === 1 && c?.expiry === picked[0] && c.max_pain ? [{ value: c.max_pain, label: `Max pain ${strike(c.max_pain)}` }] : [])]
  const same = (b2: StrikesAt): Frame => { const at2 = new Map(b2.strikes.map((k, i) => [k, i])), of = (v: number[]) => shown.map(k => { const i = at2.get(k); return i == null ? 0 : v[i] }); return { at: b2.end, ce: of(b2.now.ce), pe: of(b2.now.pe) } }
  const start = async () => {
    if (!b) return
    const first = { at: intraday ? b.start ?? today[0] : b.start ?? at[t - 1] ?? b.end, ...was }, i0 = b.start ? today.indexOf(b.start) + 1 : 0, i1 = today.indexOf(b.end)
    if (!intraday || i1 <= i0) { replay.play([first, { at: b.end, ...end }]); return }
    setFetching(true)
    try {
      const by = Math.max(1, (i1 - i0) / REPLAYED), wanted = Array.from({ length: Math.min(REPLAYED, i1 - i0) }, (_, i) => today[Math.round(i0 + by * (i + 1))])
      const got = await Promise.all(wanted.map(x => api.timeCharts({ symbol, every, years: 1, by_strike: { expiries: picked, start: between.start, end: x } }, new AbortController().signal)))
      replay.play([first, ...got.flatMap(x => (x.by_strike ? [same(x.by_strike)] : []))])
    } catch { replay.play([first, { at: b.end, ...end }]) } finally { setFetching(false) }
  }
  const hedge = c && !change ? inReach(c.rows.map(r => r.strike), c.atm_strike, reach).flatMap(k => c.rows.find(r => r.strike === k) ?? []) : [], hedged = (v: Chain['rows'][number]['call']) => (v?.gamma == null ? null : v.gamma * v.oi * c!.spot * 0.01 * c!.spot)
  const trend = h?.expiry_oi ?? []
  return <>
    <div className="oi-head"><span>India VIX <b>{num(vixNow, 1)}</b>{vixNow != null && vixWas != null && <span className={vixNow >= vixWas ? 'dn' : 'up'}> {signed(vixNow - vixWas, 1)}</span>}</span>
      <span>PCR <b>{all?.ce ? num(all.pe / all.ce) : DASH}</b> <button className="link" aria-label="What is PCR?" onClick={() => setHelp('pcr')}>?</button></span>{info}</div>
    <Loading d={d} error={error} />
    {!change && all && <Stats label="Open interest" items={[
      { id: 'c', label: 'CE open interest', value: compact(all.ce), sub: `${signedCompact(all.ce - all.ceWas)} (${signedPct((all.ce - all.ceWas) / (all.ceWas || 1), 0)}) in the day` },
      { id: 'p', label: 'PE open interest', value: compact(all.pe), sub: `${signedCompact(all.pe - all.peWas)} (${signedPct((all.pe - all.peWas) / (all.peWas || 1), 0)}) in the day` },
      { id: 'r', label: 'PCR', value: all.ce ? num(all.pe / all.ce) : DASH, sub: 'PE ÷ CE, all strikes' },
      { id: 'cw', label: 'Most CE OI', value: strike(top(b!.now.ce)), sub: 'watched as resistance' }, { id: 'pw', label: 'Most PE OI', value: strike(top(b!.now.pe)), sub: 'watched as support' }]} />}
    <div className="oi-page">
      <Card label="Choices" className="oi-controls">
        {!change && days.length > 1 && <div className="ctl-group"><span className="mut">Date</span><DayPicker label="Open interest on" days={days} value={on ?? days[days.length - 1]} onChange={x => { replay.stop(); setOn(x === days[days.length - 1] ? null : x) }} /></div>}
        {change && <div className="r wrap" role="radiogroup" aria-label="Period">{(['day', 'range'] as const).map(m => <label key={m} className="check"><input type="radio" name="oi-mode" checked={mode === m} onChange={() => setMode(m)} />{m === 'day' ? (within.fresh ? 'Intraday' : 'Last day') : 'Custom range'}</label>)}</div>}
        {ranged && n > 1 && <><RangePicker label="From and to" days={at} value={range ?? usual} usual={usual} onChange={setRange} /><p className="note">From the start of the first day to the end of the last.</p></>}
        <Expiries all={choices} picked={picked} onPick={setPicked} />
        <StrikeRange strikes={b?.strikes ?? []} atm={(ranged || past ? b?.spot[1] : d?.atm) ?? null} reach={reach} onReach={setReach} />
      </Card>
      <div className="stack">
        <Beside><Card title={title} right={<><button className="link" onClick={() => setHelp(kind)}>How to read this?</button>
          {!change && <button className="btn" disabled={!b || fetching} onClick={() => (replay.now ? replay.stop() : void start())}>{icons.replay}{replay.now ? 'Stop' : fetching ? 'Loading…' : 'Replay change'}</button>}
          {!change && <label className="check"><input type="checkbox" role="switch" checked={split} onChange={e => setSplit(e.target.checked)} />Show OI change</label>}{change && <label className="check"><input type="checkbox" role="switch" checked={behind} onChange={e => setBehind(e.target.checked)} />Show OI</label>}</>}>
          <Legend items={change ? [{ name: 'CE OI change', color: CALL, box: true }, { name: 'PE OI change', color: PUT, box: true }] : split ? [...SIDES, { name: 'CE added', color: CALL, striped: true }, { name: 'PE added', color: PUT, striped: true }, { name: 'CE closed', color: CALL, outline: true }, { name: 'PE closed', color: PUT, outline: true }] : SIDES} />
          {replay.now && <p className="replay" role="status">{intraday ? moment(replay.now.at) : replay.now.at === b?.end ? `Close of ${weekday(endDay)}` : `From the close of ${weekday(replay.now.at)}`}</p>}
          {shown.length > 1 ? <GroupedBars label={title} height={360} xs={shown} refs={refs} xFormat={strike} yFormat={compact} tipTitle={v => `Strike ${strike(v)}`} tipFormat={change ? signedCompact : compact}
            series={[{ name: change ? 'CE change' : 'CE', color: CALL, values: bars.ce }, { name: change ? 'PE change' : 'PE', color: PUT, values: bars.pe }]}
            before={!change && split && b ? [was.ce, was.pe] : undefined} hold={!change ? [...end.ce, ...end.pe] : undefined}
            behind={change && behind ? [{ name: 'CE OI', color: CALL, values: now.ce }, { name: 'PE OI', color: PUT, values: now.pe }] : undefined}
            tipExtra={change ? i => <span className="mut">Open now: CE {compact(now.ce[i])}, PE {compact(now.pe[i])}</span> : i => <>{split && <span className="mut">Change: CE {signedCompact(now.ce[i] - was.ce[i])}, PE {signedCompact(now.pe[i] - was.pe[i])}</span>}<span className="mut">PCR {now.ce[i] ? num(now.pe[i] / now.ce[i]) : DASH}</span></>} />
            : <p className="empty" style={{ minHeight: 360 }}>{b ? 'There is no open interest for these choices.' : error ? 'No figures to show yet.' : 'Loading…'}</p>}
          {!ranged && !past && (intraday && today.length > 1 ? <DaySlider at={today} value={between} onChange={x => { replay.stop(); setBetween(x) }} /> : !intraday && b && change && <p className="note">From the close of the day before to the close of {weekday(endDay)}. Parts of a day need a Kite login.</p>)}
          {b && shown.length > 0 && <dl className="oi-sum"><div><dt>{change ? 'CE OI change' : 'CE OI shown'}</dt><dd>{(change ? signedCompact : compact)(sum(bars.ce))}</dd></div><div><dt>{change ? 'PE OI change' : 'PE OI shown'}</dt><dd>{(change ? signedCompact : compact)(sum(bars.pe))}</dd></div>
            {!change && <><div><dt>PCR</dt><dd>{sum(now.ce) ? num(sum(now.pe) / sum(now.ce)) : DASH}</dd></div><div><dt>{symbol}</dt><dd>{num(spot[1])} {spot[0] != null && spot[1] != null && <small className={spot[1] >= spot[0] ? 'up' : 'dn'}>{signedPct(spot[1] / spot[0] - 1, 2)}</small>}</dd></div></>}
            {change && <><div><dt>{symbol} {time(b.start, intraday ? 'at 9:15 AM' : 'the close before')}</dt><dd>{num(spot[0])}</dd></div><div><dt>{symbol} {time(b.end, '')}</dt><dd>{num(spot[1])}</dd></div></>}
            <p className="mut">Added up over the {shown.length} strikes shown, in shares.</p></dl>}
          {b && b.unlisted.length > 0 && change && <p className="note">{b.unlisted.map(shortDay).join(', ')} had no contracts open at the start, so everything there counts as new.</p>}
        </Card></Beside>
        {!change && !past && c && hedge.length > 1 && <Card title={`Hedging by strike, ${shortDay(c.expiry)} expiry`} sub="Rupees of the underlying that would have to be traded to stay hedged after a 1% move. Moves can speed up or stall near tall bars.">
          <Legend items={SIDES} /><GroupedBars label="Hedging by strike" height={260} xs={hedge.map(r => r.strike)} refs={[{ value: c.spot, label: `${symbol} ${num(c.spot)}` }]} xFormat={strike} yFormat={v => '₹' + compact(v)} tipTitle={v => `Strike ${strike(v)}`}
            series={[{ name: 'CE', color: CALL, values: hedge.map(r => hedged(r.call)) }, { name: 'PE', color: PUT, values: hedge.map(r => hedged(r.put)) }]} /></Card>}
        {!change && !past && c && trend.length > 2 && <Card title={`How the ${shortDay(c.expiry)} expiry has built up`} sub="Total open interest at each close, in shares"><Legend items={SIDES} />
          <LineChart label="Open interest by day" height={230} xs={trend.map((_, i) => i)} zero
            xTicks={trend.flatMap((t, i) => (trend.length - 1 - i) % Math.ceil(trend.length / 8) === 0 ? [{ value: i, label: shortDay(t.day) }] : [])}
            series={[{ name: 'CE', color: CALL, values: trend.map(t => t.call_oi) }, { name: 'PE', color: PUT, values: trend.map(t => t.put_oi) }]}
            xFormat={i => trend[i].day} yFormat={compact} tipTitle={i => weekday(trend[i].day)} tipExtra={i => <span>PCR {num(trend[i].put_oi / (trend[i].call_oi || 1))}</span>} /></Card>}
        {!change && !past && c?.oi_change_basis && <Card title={`Biggest changes, ${shortDay(c.expiry)} expiry`} sub={`Since ${c.oi_change_basis}`}><ChangesTable c={c} most={12} /></Card>}
        {!change && !past && c && <Buildups c={c} />}
        {b && <p className="note foot">{intraday ? <>Open interest up to {moment(b.end)}. Asked for again every 20 seconds, but the exchanges refresh it only about every 3 minutes for many strikes, and nobody gets it in real time.</> : <>Open interest at the close of {day(endDay)}, from the exchange’s daily file.</>}</p>}
      </div>
    </div>
    {help && <Help title={help === 'change' ? 'Reading open interest change' : help === 'total' ? 'Reading open interest' : 'What PCR means'} lines={HELP[help]} onClose={() => setHelp(null)} />}
  </>
}

interface TimeProps extends Props { help: ReactNode }
const plotEmpty = (error: string) => <p className="empty" style={{ minHeight: 380 }}>{error ? 'No figures to show yet.' : 'Loading…'}</p>
const TOTALS = [{ id: 'total', label: 'Total' }, { id: 'change', label: 'Change' }] as const
const Ticks = <T extends string>({ label, names, on, onChange }: { label: string; names: [T, string][]; on: T[]; onChange: (on: T[]) => void }) => <fieldset className="ctl-group"><legend>{label}</legend>
  {names.map(([id, name]) => <label key={id} className="check"><input type="checkbox" checked={on.includes(id)} disabled={on.length === 1 && on[0] === id} onChange={() => onChange(on.includes(id) ? on.filter(x => x !== id) : [...on, id])} />{name}</label>)}</fieldset>

const ROLLS: [Roll, string][] = [['week', 'Current week'], ['next_week', 'Next week'], ['month', 'Current month'], ['next_month', 'Next month']]
function OptionsOverTime({ symbol, within, expiries, info, help }: TimeProps) {
  const time = useTime(within), { every } = time, daily = every === '1d', [hover] = useState(makeHover)
  const [basis, setBasis] = useState<'rolling' | 'fixed'>('rolling'), rolling = daily && basis === 'rolling', [rolls, setRolls] = useState<Roll[]>([]), [weekly, setWeekly] = useState(true)
  const [picked, setPicked] = usePicked(expiries, expiries[0]), [reach, setReach] = useState<Reach>({ each: null }), [moves, setMoves] = useState<'total' | 'change'>('total'), listed = useStrikes(symbol, rolling ? [] : picked)
  const names = weekly ? ROLLS : ROLLS.slice(2), kept = rolls.filter(r => names.some(([id]) => id === r)), wanted = kept.length ? kept : names.slice(0, 2).map(([id]) => id)
  const strikes = listed && (reach.each != null || reach.min != null) ? inReach(listed.strikes, listed.atm, reach) : null, q = { expiries: picked, strikes }
  const { d, error } = useTimeCharts({ symbol, every, years: +time.years, ...(rolling ? { rolling: { options: wanted, futures: [] } } : { oi: q, oi_change: q, pcr: q }) })
  if (d?.rolling && d.rolling.weekly !== weekly) setWeekly(d.rolling.weekly)
  const span = d ? ends(time.span, d.at.length) : ([0, 0] as [number, number]), spot = useMemo(() => d && { name: symbol, values: d.spot, before: d.spot_before }, [d, symbol])
  const view = { symbol, every, years: +time.years, ...inView(time.span, d?.at ?? []) }
  useExplain('fno.oi.options', !d?.at.length || !(rolling ? d.rolling : d.oi) ? null : rolling ? { ...view, rolls: wanted } : { ...view, expiries: picked, strikes })
  const held = d?.[moves === 'total' ? 'oi' : 'oi_change'], lines = held && [...held.ce, ...held.pe].some(v => v != null) ? [{ name: 'CE OI', color: CALL, values: held.ce }, { name: 'PE OI', color: PUT, values: held.pe }] : [], r = d?.rolling
  return <>
    <TimeNav every={every} onEvery={time.setEvery} within={within.on} d={d} span={time.span} onSpan={time.setSpan} years={time.years} onYears={time.setYears}>{info}</TimeNav>
    <Loading d={d} error={error} />
    <div className="oi-page">
      <Card label="Choices" className="oi-controls">
        {daily && <Seg blue label="Expiries" value={basis} onChange={setBasis} options={[{ id: 'rolling', label: 'Week or month', title: 'Whatever was the current or next one on each day' }, { id: 'fixed', label: 'By date', title: 'The same expiries on every day' }]} />}
        {rolling ? <><Ticks label="Expiries included" names={names} on={wanted} onChange={setRolls} /><p className="note">Each day counts the {weekly ? 'weeks and ' : ''}months that were current then, and an expiry through its last day.</p></>
          : <><Expiries all={expiries} picked={picked} onPick={setPicked} /><StrikeRange strikes={listed?.strikes ?? []} atm={listed?.atm ?? null} reach={reach} onReach={setReach} /></>}
      </Card>
      <div className="stack">
        {rolling ? <Beside><Card title="Option open interest over time" sub={`In shares, on the left. PCR is on the right. The dashed line is ${symbol}, on its own scale.`} right={help}>
          {d && r ? <TimeBars label={OI_TABS.options} at={d.at} span={span} hover={hover} spot={spot!} format={compact} tick={big} empty="There is no open interest for this period."
            bars={[{ name: 'CE OI', color: CALL, values: r.ce }, { name: 'PE OI', color: PUT, values: r.pe }]} line={{ name: 'PCR', color: 'var(--s7)', values: r.pcr, format: v => num(v) }} /> : plotEmpty(error)}</Card></Beside>
          : <><Beside><Card title={`Option open interest, ${moves === 'total' ? 'all contracts still open' : 'change since the point before'}`} sub={`In shares. The dashed line is ${symbol}.`} right={<>{help}<Seg blue label="Show" value={moves} onChange={setMoves} options={[...TOTALS]} /></>}>
            {d ? <TimeChart label={OI_TABS.options} at={d.at} span={span} hover={hover} lines={lines} spot={spot!} format={moves === 'change' ? signedCompact : compact} tick={big} height={380} zero={moves === 'change'} waiting={!!d.loading && !lines.length} empty="There is no open interest for this period." /> : plotEmpty(error)}</Card></Beside>
            <Card title="PCR over time" sub="PE open interest divided by CE open interest, for the same choices">
              {d ? <TimeChart label="PCR" at={d.at} span={span} hover={hover} lines={d.pcr?.pcr.some(v => v != null) ? [{ name: 'PCR', color: 'var(--s7)', values: d.pcr.pcr }] : []} spot={spot!} format={v => num(v)} height={220} waiting={!!d.loading && !d.pcr} /> : plotEmpty(error)}</Card></>}
      </div>
    </div>
    {d && d.at.length > 0 && <TimeStrip d={d} span={time.span} onSpan={time.setSpan} hover={hover} />}
  </>
}

/** Fewer open contracts are striped, so the four can also be told apart without colour. */
export const KINDS: Record<Kind, { color: string; striped?: boolean; tone?: 'up' | 'dn' }> = {
  'Long buildup': { color: 'var(--k-lb)', tone: 'up' }, 'Short covering': { color: 'var(--k-sc)', striped: true, tone: 'up' },
  'Short buildup': { color: 'var(--k-sb)', tone: 'dn' }, 'Long unwinding': { color: 'var(--k-lu)', striped: true, tone: 'dn' }, 'No change': { color: 'var(--neutral)' },
}
const MONTHS: [Roll, string][] = ROLLS.slice(2)
function FuturesOverTime({ symbol, within, info, help }: TimeProps) {
  const time = useTime(within), { every } = time, daily = every === '1d', [hover] = useState(makeHover)
  const [rolls, setRolls] = useState<Roll[]>(['month', 'next_month']), [months, setMonths] = useState<string[]>([]), [front, setFront] = useState<string[]>([]), [moves, setMoves] = useState<'total' | 'change'>('total')
  const kept = months.filter(m => front.includes(m)), wanted = kept.length ? kept : front.slice(0, 1)
  const { d, error } = useTimeCharts({ symbol, every, years: +time.years, ...(daily ? { rolling: { options: [], futures: rolls } } : { futures: wanted, futures_change: wanted }) })
  if (d && d.futures_listed.length && d.futures_listed.join() !== front.join()) setFront(d.futures_listed)
  const span = d ? ends(time.span, d.at.length) : ([0, 0] as [number, number]), spot = useMemo(() => d && { name: symbol, values: d.spot, before: d.spot_before }, [d, symbol])
  useExplain('fno.oi.futures', !d?.at.length || !(daily ? d.rolling && rolls.length : d.futures && wanted.length) ? null : { symbol, every, years: +time.years, ...inView(time.span, d.at), ...(daily ? { rolls } : { months: wanted }) })
  const r = d?.rolling, held = moves === 'total' ? d?.futures : d?.futures_change, format = moves === 'change' ? signedCompact : compact, title = `Futures open interest${moves === 'change' ? ', change since the point before' : ' over time'}`
  const fills = useMemo(() => r?.kinds.map(k => k && KINDS[k]), [r])
  return <>
    <TimeNav every={every} onEvery={time.setEvery} within={within.on} d={d} span={time.span} onSpan={time.setSpan} years={time.years} onYears={time.setYears}>{info}</TimeNav>
    <Loading d={d} error={error} />
    <div className="oi-page">
      <Card label="Choices" className="oi-controls">
        {daily ? <Ticks label="Expiries included" names={MONTHS} on={rolls} onChange={setRolls} />
          : <Ticks label="Months included" names={front.map(e => [e, day(e)])} on={wanted} onChange={on => setMonths([...on].sort())} />}
      </Card>
      <div className="stack"><Beside><Card title={title} sub={`In shares${daily ? ', on the left' : ''}. The dashed line is ${symbol}${daily ? ', on the right' : ''}.`} right={<>{help}<Seg blue label="Show" value={moves} onChange={setMoves} options={[...TOTALS]} /></>}>
        {daily && <Legend items={(Object.keys(KINDS) as Kind[]).map(k => ({ name: k, box: true, ...KINDS[k] }))} />}
        {!d ? plotEmpty(error) : daily ? (r ? <TimeBars label={OI_TABS.futures} at={d.at} span={span} hover={hover} spot={spot!} format={format} tick={big} empty={rolls.length ? 'There is no futures open interest for this period.' : undefined}
          bars={[{ name: moves === 'total' ? 'Futures OI' : 'Change', color: 'var(--neutral)', values: moves === 'total' ? r.futures : r.futures_change, fills, note: i => <>{moves === 'total' && r.futures_change[i] != null && ` (${signedCompact(r.futures_change[i])})`} {r.kinds[i]}</> }]} /> : plotEmpty(error))
          : <TimeChart label={OI_TABS.futures} at={d.at} span={span} hover={hover} lines={held?.some(v => v != null) ? [{ name: 'Futures OI', color: 'var(--s7)', values: held }] : []} spot={spot!} format={format} tick={big} height={380} zero={moves === 'change'} waiting={!!d.loading && !held} empty="There is no open interest for this period." />}
        {daily && d && r && (r.since == null || d.at[span[0]] < r.since) && <p className="note">{r.since ? `Before ${day(r.since)} the` : 'The'} bars count every month, because open interest by month is stored for the last year only.</p>}
      </Card></Beside></div>
    </div>
    {d && d.at.length > 0 && <TimeStrip d={d} span={time.span} onSpan={time.setSpan} hover={hover} />}
  </>
}

export default function OpenInterest({ tab, ...p }: Props & { tab: OiTab }) {
  const [help, setHelp] = useState(false), ask = <button className="link" onClick={() => setHelp(true)}>How to read this?</button>
  if (tab === 'change' || tab === 'total') return <ByStrike key={tab} kind={tab} {...p} />
  return <>
    {tab === 'strikes' ? <MultiStrike {...p} help={ask} /> : tab === 'options' ? <OptionsOverTime {...p} help={ask} /> : <FuturesOverTime {...p} help={ask} />}
    {help && <Help title={{ strikes: 'Reading several strikes', options: 'Reading option open interest', futures: 'Reading futures open interest' }[tab]} lines={HELP[tab]} onClose={() => setHelp(false)} />}
  </>
}
