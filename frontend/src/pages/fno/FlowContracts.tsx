/** What FII, DII, Pro and Client did in index options and index futures each day, and what they held at the close. */
import { useState, type ReactNode } from 'react'
import type { FlowDay, Lean, TwoSides, Who } from './api'
import { BarsUnderLine, Legend } from './charts'
import { DASH, num, shortDay, signed, signedPct, weekday } from './format'
import { Card, Dialog, Seg } from './ui'

type Held = FlowDay & { who: NonNullable<FlowDay['who']> }
type Bars = { name: string; color: string; way: 1 | -1 | 0; values: (number | null)[] }[]
type Chart = 'options' | 'futures' | 'options_held' | 'futures_held'

const pale = (color: string) => `color-mix(in srgb, ${color} 42%, var(--card))`
const CE = 'var(--s1)', PE = 'var(--s2)', FUT = 'var(--s7)'
const lakh = (v: number) => (Math.abs(v) >= 1e5 ? `${num(v / 1e5, v % 1e5 ? 1 : 0)}L` : Math.abs(v) >= 1000 ? `${num(v / 1000, v % 1000 ? 1 : 0)}K` : num(v, 0))
const held = (v: number | null) => (v == null ? DASH : Math.abs(v) >= 1e5 ? `${num(v / 1e5)}L` : num(v, 0))
const way = (v: number | null, up: number): 'Bullish' | 'Bearish' | null => (!v || !up ? null : v * up > 0 ? 'Bullish' : 'Bearish')
const Tag = ({ v, net }: { v: 'Bullish' | 'Bearish' | null; net?: boolean }) => v && <span className={`tag ${v === 'Bullish' ? 'up' : 'dn'}`}>{net ? `Net ${v.toLowerCase()}` : v}</span>

const HELP: Record<Chart, { title: string; lines: string[] }> = {
  options: { title: 'Reading buying and selling in index options', lines: [
    'Each bar is the change since the day before in contracts held bought less contracts held sold.',
    'A CE bar above zero means more CE bought, or sold CE closed. That is bullish. Below zero is bearish.',
    'A PE bar above zero means more PE bought, or sold PE closed. That is bearish. Below zero is bullish.',
    'Net bullish or bearish is the CE change less the PE change. It counts contracts, not rupees, so a cheap far strike weighs as much as a costly one.',
    'Show bought and sold splits each bar in two, because the same net change can come from buying or from closing sold contracts.'] },
  futures: { title: 'Reading buying and selling in index futures', lines: [
    'A bar above zero means the net position moved up that day: contracts were bought, or sold ones closed. That is bullish. Below zero is bearish.',
    'Futures are a plainer signal than options, but funds also sell them to protect shares they own.',
    'The settings can split the bar into bought and sold contracts and, for FII, show one index at a time.'] },
  options_held: { title: 'Reading what is held in index options', lines: [
    'Each bar is everything held at the close: contracts bought less contracts sold, over all expiries.',
    'CE above zero is bullish and below zero bearish. PE is the other way round.',
    'Positions fall sharply after a big expiry because contracts end, not because someone changed their mind.'] },
  futures_held: { title: 'Reading what is held in index futures', lines: [
    'Each bar is contracts bought less contracts sold at the close. Below zero means more sold than bought.',
    'Watch the direction of travel. A large sold position that keeps shrinking is often followed closely, since closing it means buying.'] },
}

function Panel({ days, title, bars, kind, picked, onPick, right, net }: {
  days: Held[]; title: string; bars: Bars; kind: Chart; picked: number | null; onPick: (i: number | null) => void; right?: ReactNode; net?: (i: number) => number | null
}) {
  const [help, setHelp] = useState(false)
  const i = Math.min(picked ?? days.length - 1, days.length - 1), d = days[i], total = net?.(i) ?? null, text = kind.endsWith('held') ? held : (v: number | null) => (v == null ? DASH : signed(v, 0))
  return <Card title={title} right={<><button className="link" onClick={() => setHelp(true)}>How to read this?</button>{right}</>}>
    <Legend items={[...bars.map(b => ({ name: b.name, color: b.color, box: true })), { name: 'NIFTY', color: 'var(--soft)' }]} />
    <p className="readout" aria-live="polite"><b>{weekday(d.day)}</b>{total != null && <Tag net v={way(total, 1)} />}
      {bars.map(b => <span key={b.name}><i style={{ background: b.color }} />{b.name} <b>{text(b.values[i])}</b> <Tag v={way(b.values[i], b.way)} /></span>)}
      <span>NIFTY <b>{num(d.nifty?.close)}</b> {d.nifty?.change != null && <span className={d.nifty.change >= 0 ? 'up' : 'dn'}>({signedPct(d.nifty.change, 2)})</span>}</span></p>
    <BarsUnderLine label={`${title}, with NIFTY, ${shortDay(days[0].day)} to ${shortDay(days.at(-1)!.day)}`} axis="Contracts" labels={days.map(x => shortDay(x.day))} picked={picked} onPick={onPick}
      line={{ name: 'NIFTY', color: 'var(--soft)', values: days.map(x => x.nifty?.close ?? null) }} lineFormat={v => num(v, 0)} barFormat={lakh} bars={bars} />
    {help && <Dialog title={HELP[kind].title} onClose={() => setHelp(false)}><ul className="prose">{HELP[kind].lines.map(x => <li key={x}>{x}</li>)}</ul></Dialog>}
  </Card>
}

export default function FlowContracts({ days, people, month }: { days: Held[]; people: Record<Who, string>; month: ReactNode }) {
  const [who, setWho] = useState<Who>('fii')
  const [picked, setPicked] = useState<number | null>(null) // one day across all four charts
  const [split, setSplit] = useState(false), [parts, setParts] = useState(false), [setup, setSetup] = useState(false), [index, setIndex] = useState('all')
  const name = people[who], of = (pick: (w: Held['who'][Who]) => Lean & TwoSides) => (key: 'net' | 'change' | 'bought_change' | 'sold_change') => days.map(d => pick(d.who[who])[key])
  const ce = of(w => w.index_options.ce), pe = of(w => w.index_options.pe), fut = of(w => w.index_futures)
  const both = (what: string, color: string, up: 1 | -1, get: ReturnType<typeof of>): Bars => [
    { name: `${what} bought`, color, way: up, values: get('bought_change') }, { name: `${what} sold`, color: pale(color), way: up === 1 ? -1 : 1, values: get('sold_change') }]
  const indices = [...new Set(days.flatMap(d => d.fii_futures?.split.map(x => x.name) ?? []))], one = who === 'fii' && index !== 'all'
  const futures: Bars = one ? [{ name: `FII ${index} futures`, color: FUT, way: 1, values: days.map(d => d.fii_futures?.split.find(x => x.name === index)?.change ?? null) }]
    : parts ? both('Futures', FUT, 1, fut) : [{ name: `${name} index futures`, color: FUT, way: 1, values: fut('change') }]
  const shared = { days, picked, onPick: setPicked }
  if (!days.length) return <main className="full"><Card><p className="empty">No figures are stored for this month.</p></Card></main>
  return <main className="full">
    <div className="r wrap between flow-bar"><Seg blue label="Participant" value={who} onChange={setWho} options={(['fii', 'dii', 'pro', 'client'] as Who[]).map(id => ({ id, label: people[id] }))} />{month}</div>
    <Panel {...shared} kind="options" title={`Daily ${name} buying and selling in index options`} net={i => { const a = ce('change')[i], b = pe('change')[i]; return a == null || b == null ? null : a - b }}
      right={<label className="check"><input type="checkbox" role="switch" checked={split} onChange={e => setSplit(e.target.checked)} />Show bought and sold</label>}
      bars={split ? [...both('CE', CE, 1, ce), ...both('PE', PE, -1, pe)] : [{ name: `${name} CE change`, color: CE, way: 1, values: ce('change') }, { name: `${name} PE change`, color: PE, way: -1, values: pe('change') }]} />
    <Panel {...shared} kind="futures" title={`Daily ${name} buying and selling in index futures`} bars={futures} right={<button className="btn" onClick={() => setSetup(true)}>Chart settings</button>} />
    <Panel {...shared} kind="options_held" title={`${name} open interest in index options`}
      bars={[{ name: `${name} CE OI`, color: CE, way: 1, values: ce('net') }, { name: `${name} PE OI`, color: PE, way: -1, values: pe('net') }]} />
    <Panel {...shared} kind="futures_held" title={`${name} open interest in index futures`} bars={[{ name: `${name} futures OI`, color: FUT, way: 1, values: fut('net') }]} />
    <p className="note foot">Contracts at the close, from NSE each evening. Index options and futures only.</p>
    {setup && <Dialog title="Index futures chart" onClose={() => setSetup(false)}>
      <label className="check"><input type="checkbox" checked={parts} disabled={one} onChange={e => setParts(e.target.checked)} />Show bought and sold contracts apart</label>
      {who === 'fii' && indices.length > 0 && <label className="check">Index<select className="input" value={index} onChange={e => setIndex(e.target.value)}><option value="all">All indices</option>{indices.map(x => <option key={x}>{x}</option>)}</select></label>}
      <p className="note">{who === 'fii' ? 'NSE publishes the split by index for FII only, and only as the day’s net change.' : 'NSE publishes the split by index for FII only.'}</p></Dialog>}
  </main>
}
