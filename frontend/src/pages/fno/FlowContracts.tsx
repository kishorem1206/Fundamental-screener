/** What FII, DII, Pro and Client did in index options and index futures each day, and what they held at the close. */
import { useExplain } from '../../insights/useExplain'
import { useState, type ReactNode } from 'react'
import type { FlowDay, Lean, TwoSides, Who } from './api'
import { BarsUnderLine, Legend } from './charts'
import { DASH, num, shortDay, signed, signedPct, weekday } from './format'
import { Above, Card, Dialog, Seg } from './ui'

type Held = FlowDay & { who: NonNullable<FlowDay['who']> }
type Bars = { name: string; color: string; values: (number | null)[] }[]
type Chart = 'options' | 'futures' | 'options_held' | 'futures_held'

const pale = (color: string) => `color-mix(in srgb, ${color} 42%, var(--card))`
const CE = 'var(--s1)', PE = 'var(--s2)', FUT = 'var(--s7)'
const lakh = (v: number) => (Math.abs(v) >= 1e5 ? `${num(v / 1e5, v % 1e5 ? 1 : 0)}L` : Math.abs(v) >= 1000 ? `${num(v / 1000, v % 1000 ? 1 : 0)}K` : num(v, 0))
const held = (v: number | null) => (v == null ? DASH : Math.abs(v) >= 1e5 ? `${num(v / 1e5)}L` : num(v, 0))
/** The day's view, from what is held and what changed together. One day has one view, the same as on Summary. */
export const ViewTag = ({ v }: { v: Lean }) => v.view && <span className={`tag ${v.view === 'Bullish' ? 'up' : v.view === 'Bearish' ? 'dn' : ''}`} title="From what is held and what changed that day, as on Summary">{v.strength ? `${v.strength} ${v.view.toLowerCase()}` : v.view}</span>

const VIEW = 'The view beside the figures is the one on Summary. It looks at what is held and what changed that day together, so it is the same on every chart.'
const HELP: Record<Chart, { title: string; lines: string[] }> = {
  options: { title: 'Reading buying and selling in index options', lines: [
    'Each bar is the change since the day before in contracts held bought less contracts held sold.',
    'A CE bar above zero means more CE bought, or sold CE closed. Below zero means more CE sold, or bought CE closed.',
    'A PE bar above zero means more PE bought, or sold PE closed. Below zero means more PE sold, or bought PE closed.',
    VIEW, 'It counts contracts, not rupees, so a cheap far strike weighs as much as a costly one.',
    'Show bought and sold splits each bar in two, because the same net change can come from buying or from closing sold contracts.'] },
  futures: { title: 'Reading buying and selling in index futures', lines: [
    'A bar above zero means the net position moved up that day: contracts were bought, or sold ones closed. Below zero means it moved down.', VIEW,
    'Futures are a plainer signal than options, but funds also sell them to protect shares they own.',
    'The settings can split the bar into bought and sold contracts and, for FII, show one index at a time.'] },
  options_held: { title: 'Reading what is held in index options', lines: [
    'Each bar is everything held at the close: contracts bought less contracts sold, over all expiries.',
    VIEW,
    'Positions fall sharply after a big expiry because contracts end, not because someone changed their mind.'] },
  futures_held: { title: 'Reading what is held in index futures', lines: [
    'Each bar is contracts bought less contracts sold at the close. Below zero means more sold than bought.', VIEW,
    'Watch the direction of travel. A large sold position that keeps shrinking is often followed closely, since closing it means buying.'] },
}

function Panel({ days, title, bars, kind, picked, onPick, right, view, name }: {
  days: Held[]; title: string; bars: Bars; kind: Chart; picked: number | null; onPick: (i: number | null) => void; right?: ReactNode; view: (d: Held) => Lean; name: string
}) {
  const [help, setHelp] = useState(false)
  const i = Math.min(picked ?? days.length - 1, days.length - 1), d = days[i], text = kind.endsWith('held') ? held : (v: number | null) => (v == null ? DASH : signed(v, 0))
  return <Card title={title} right={<><button className="link" onClick={() => setHelp(true)}>How to read this?</button>{right}</>}>
    <Legend items={[...bars.map(b => ({ name: b.name, color: b.color, box: true })), { name: 'NIFTY', color: 'var(--soft)' }]} />
    <p className="readout" aria-live="polite"><b>{weekday(d.day)}</b>      {bars.map(b => <span key={b.name}><i style={{ background: b.color }} />{b.name} <b>{text(b.values[i])}</b></span>)}
      {view(d).view && <span>{name} view that day <ViewTag v={view(d)} /></span>}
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
  const both = (what: string, color: string, get: ReturnType<typeof of>): Bars => [
    { name: `${what} bought`, color, values: get('bought_change') }, { name: `${what} sold`, color: pale(color), values: get('sold_change') }]
  const indices = [...new Set(days.flatMap(d => d.fii_futures?.split.map(x => x.name) ?? []))], one = who === 'fii' && index !== 'all'
  const futures: Bars = one ? [{ name: `FII ${index} futures`, color: FUT, values: days.map(d => d.fii_futures?.split.find(x => x.name === index)?.change ?? null) }]
    : parts ? both('Futures', FUT, fut) : [{ name: `${name} index futures`, color: FUT, values: fut('change') }]
  const shared = { days, picked, onPick: setPicked, name }
  const options = (d: Held) => d.who[who].index_options, futuresView = (d: Held) => d.who[who].index_futures
  useExplain('fno.flows.contracts', days.length ? { day: days[picked ?? days.length - 1]?.day ?? days.at(-1)!.day, who } : null)
  if (!days.length) return <main className="full"><Card><p className="empty">No figures are stored for this month.</p></Card></main>
  return <main className="full">
    <Above><div className="r wrap between flow-bar"><Seg blue label="Participant" value={who} onChange={setWho} options={(['fii', 'dii', 'pro', 'client'] as Who[]).map(id => ({ id, label: people[id] }))} />{month}</div></Above>
    <Panel {...shared} kind="options" title={`Daily ${name} buying and selling in index options`} view={options}
      right={<label className="check"><input type="checkbox" role="switch" checked={split} onChange={e => setSplit(e.target.checked)} />Show bought and sold</label>}
      bars={split ? [...both('CE', CE, ce), ...both('PE', PE, pe)] : [{ name: `${name} CE change`, color: CE, values: ce('change') }, { name: `${name} PE change`, color: PE, values: pe('change') }]} />
    <Panel {...shared} kind="futures" view={futuresView} title={`Daily ${name} buying and selling in index futures`} bars={futures} right={<button className="btn" onClick={() => setSetup(true)}>Chart settings</button>} />
    <Panel {...shared} kind="options_held" view={options} title={`${name} open interest in index options`}
      bars={[{ name: `${name} CE OI`, color: CE, values: ce('net') }, { name: `${name} PE OI`, color: PE, values: pe('net') }]} />
    <Panel {...shared} kind="futures_held" view={futuresView} title={`${name} open interest in index futures`} bars={[{ name: `${name} futures OI`, color: FUT, values: fut('net') }]} />
    <p className="note foot">Contracts at the close, from NSE each evening. Index options and futures only.</p>
    {setup && <Dialog title="Index futures chart" onClose={() => setSetup(false)}>
      <label className="check"><input type="checkbox" checked={parts} disabled={one} onChange={e => setParts(e.target.checked)} />Show bought and sold contracts apart</label>
      {who === 'fii' && indices.length > 0 && <label className="check">Index<select className="input" value={index} onChange={e => setIndex(e.target.value)}><option value="all">All indices</option>{indices.map(x => <option key={x}>{x}</option>)}</select></label>}
      <p className="note">{who === 'fii' ? 'NSE publishes the split by index for FII only, and only as the day’s net change.' : 'NSE publishes the split by index for FII only.'}</p></Dialog>}
  </main>
}
