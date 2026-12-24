/** What a close says about NIFTY and BANKNIFTY in plain sentences, with room for your own verdict. */
import { useExplain } from '../../insights/useExplain'
import { useEffect, useState } from 'react'
import { api, type MarketDay, type Verdict } from './api'
import { useLoad } from './ChainInfo'
import { type Desk } from './desk'
import { day, shortDay, signedPct } from './format'
import { icons } from './icons'
import { SymbolChart } from './SymbolChart'
import { Card, Seg } from './ui'

const RECENT = 5, CARDS = 8
const YOUTUBE = 'https://www.youtube.com/channel/UCZSgm98OLObgY3D7sn7z2Wg'

function Mine({ at, saved, onSave }: { at: string; saved: Verdict | undefined; onSave: (v: Verdict) => void }) {
  const [verdict, setVerdict] = useState(saved?.verdict ?? ''), [trades, setTrades] = useState(saved?.trades ?? ''), [note, setNote] = useState('')
  const changed = verdict.trim() !== (saved?.verdict ?? '') || trades.trim() !== (saved?.trades ?? '')
  // Leaving with something typed would lose it, so the browser asks first.
  useEffect(() => { if (!changed) return; const stay = (e: BeforeUnloadEvent) => e.preventDefault(); addEventListener('beforeunload', stay); return () => removeEventListener('beforeunload', stay) }, [changed])
  const save = () => { if (!changed) return; onSave({ day: at, verdict: verdict.trim(), trades: trades.trim() }); setNote('Saved') }
  const box = (label: string, value: string, set: (v: string) => void, hint: string) => <label className="stacked">{label}<textarea className="input area" rows={4} maxLength={5000} value={value} placeholder={hint} onChange={e => { set(e.target.value); setNote('') }} onBlur={save} /></label>
  return <Card label="Your verdict" className="mine">{box('Verdict', verdict, setVerdict, 'What you expect, and what would prove it wrong')}{box('Trades?', trades, setTrades, 'What you would trade on it, if anything')}
    <div className="r between"><span className="mut" role="status">{changed ? 'Not saved yet' : note}</span><button className="btn dark" disabled={!changed} onClick={save}>Save</button></div></Card>
}

export default function MarketAnalysis({ desk, onFlows }: { desk: Desk; onFlows: () => void }) {
  const [wanted, setWanted] = useState(''), [symbol, setSymbol] = useState<'NIFTY' | 'BANKNIFTY'>('NIFTY'), [more, setMore] = useState(CARDS), [note, setNote] = useState('')
  const got = useLoad<MarketDay>(s => api.marketDay(wanted, s), wanted), [kept, setKept] = useState<MarketDay | null>(null) // the page before stays while the next one loads
  useEffect(() => { if (got && typeof got !== 'string') setKept(got) }, [got])
  const m = got && typeof got !== 'string' ? got : kept
  useExplain('fno.market', m && { day: m.day })
  if (!m) return <main className="full"><Card><p className={typeof got === 'string' ? 'error' : 'empty'}>{typeof got === 'string' ? got : 'Reading the last close…'}</p></Card></main>
  const at = m.days.find(d => d.day === m.day)!, verdicts = desk.doc?.verdicts ?? [], mine = verdicts.find(v => v.day === m.day)
  const choose = (d: string) => { setWanted(d); setNote('') }
  const dated = (d: string) => { if (!d) return; const x = m.days.find(y => y.for === d); if (x) choose(x.day); else setNote(`There is no page for ${day(d)}: the market was closed, or that day is not stored.`) }
  const save = (v: Verdict) => desk.change(d => ({ ...d, verdicts: [...d.verdicts.filter(x => x.day !== v.day), ...(v.verdict || v.trades ? [v] : [])] }))
  const cards = m.days.filter(d => d.day !== m.day).slice(0, more), then = (d: string) => { const i = m.days.findIndex(x => x.day === d); return i > 0 ? m.days[i - 1].change : null }
  return <main className="full market">{(desk.error || (typeof got === 'string' && got) || note) && <div className="notice bad" role="alert"><span>{desk.error || (typeof got === 'string' && got) || note}</span></div>}
    <div className="r wrap"><Seg blue label="Day" value={m.day} onChange={choose} options={m.days.slice(0, RECENT).map(d => ({ id: d.day, label: shortDay(d.for), title: `From the close of ${shortDay(d.day)}` }))} />
        <input className="input" type="date" aria-label="Another day" min={m.days.at(-1)!.for} max={m.days[0].for} value={at.for} onChange={e => dated(e.target.value)} /></div>
    <div className="market-page"><div className="stack"><Card label="Price chart"><Seg label="Index" value={symbol} onChange={setSymbol} options={[{ id: 'NIFTY', label: 'NIFTY' }, { id: 'BANKNIFTY', label: 'BANKNIFTY' }]} /><SymbolChart symbol={symbol} height={380} /></Card>
      <Card title="History" sub="Your verdicts, and what NIFTY did in the session after each close."><ul className="market-cards">{cards.map(d => { const v = verdicts.find(x => x.day === d.day), next = then(d.day); return <li key={d.day}><button onClick={() => { choose(d.day); document.querySelector('main')?.scrollIntoView({ block: 'start' }) }}>
        <span className="r between"><b>{shortDay(d.for)}</b>{next != null && <span className={next >= 0 ? 'up' : 'dn'} title="NIFTY in that session">{signedPct(next, 2)}</span>}</span><span className={v ? 'said' : 'said mut'}>{v?.verdict || v?.trades || 'No verdict written'}</span></button></li> })}</ul>
        {more < m.days.length - 1 && <div className="r end"><button className="btn mini" onClick={() => setMore(more + 12)}>Show older days</button></div>}</Card></div>
      <div className="stack"><Card title={`NIFTY and BANKNIFTY analysis for ${shortDay(at.for)}`} sub={`From the close of ${day(m.day)}`}><dl className="market-facts">{m.sections.map(s => <div key={s.key}><dt>{s.title}</dt><dd>{s.lines.map((l, i) => <p key={i}>{l}</p>)}</dd></div>)}</dl>
        <div className="r wrap links"><button className="btn mini" onClick={onFlows}>{icons.flows}FII / DII figures</button><a className="btn mini" href={YOUTUBE} target="_blank" rel="noreferrer">Sensibull’s videos on YouTube</a></div></Card>
        {desk.doc && <Mine key={m.day} at={m.day} saved={mine} onSave={save} />}</div></div>
    <p className="note foot">The app writes the facts from stored closing figures and gives no forecast. The verdict is yours and stays on this computer. Not investment advice.</p></main>
}
