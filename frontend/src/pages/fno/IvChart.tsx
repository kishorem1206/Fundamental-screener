import { useExplain } from '../../insights/useExplain'
import { useEffect, useMemo, useState } from 'react'
import { api, type IvDays, type History } from './api'
import { IvPriceChart } from './charts'
import { DASH, day, num, pct, signed, signedPct } from './format'
import { plusDays, RangePicker, type Range } from './RangePicker'
import { Card, Dialog, Seg } from './ui'

const SESSIONS = 30 // shown until a range is picked
type Look = 'line' | 'candle'

export default function IvChart({ symbol, index, h, onOverview }: { symbol: string; index: boolean; h: History | null | undefined; onOverview: () => void }) {
  const [d, setD] = useState<IvDays | null>(null)
  const [error, setError] = useState('')
  const [look, setLook] = useState<Look>('candle')
  const [range, setRange] = useState<Range | null>(null)
  const [info, setInfo] = useState(false)
  useEffect(() => {
    const abort = new AbortController()
    api.ivChart(symbol, abort.signal).then(setD).catch(e => { if (!abort.signal.aborted) setError((e as Error).message) })
    return () => abort.abort()
  }, [symbol])
  const all = useMemo(() => d?.days.map(x => x.day) ?? [], [d])
  const usual: Range = [all[Math.max(0, all.length - SESSIONS)], all[all.length - 1]], shown = range ?? usual
  useExplain('fno.iv', all.length ? { symbol, start: shown[0], end: shown[1] } : null)
  if (!d) return <main className="full"><Card><p className="empty">{error || 'Loading the IV chart…'}</p></Card></main>

  const rows = d.days.filter(x => x.day >= shown[0] && x.day <= shown[1])
  const plain = rows.every(x => x.open == null), gaps = rows.filter(x => x.open == null).length
  return <main className="full">
    <Card title="IV chart" sub={`${symbol} price with at-the-money (ATM) volatility drawn over it, ${day(shown[0])} to ${day(shown[1])}`} right={<button className="btn" onClick={() => setInfo(true)}>{symbol} info</button>}>
      <div className="filters iv-filters">
        <div><span className="mut">Graph</span><Seg label="Graph" value={look} onChange={setLook} options={[{ id: 'line', label: 'Line' }, { id: 'candle', label: 'Candle' }]} /></div>
        <div><span className="mut">ATM IV from</span><RangePicker label="ATM IV dates" days={all} value={shown} usual={usual} onChange={r => setRange(r[0] === usual[0] && r[1] === usual[1] ? null : r)} /></div>
      </div>
      <IvPriceChart symbol={symbol} days={rows} candles={look === 'candle' && !plain} />
      {gaps > 0 && <p className="note">{plain ? 'Daily candles have not been downloaded for these days yet, so closing prices are shown.' : `${gaps} of these days ${gaps === 1 ? 'has' : 'have'} no candle stored.`}</p>}
      <p className="note">Up to the close of {day(all[all.length - 1])}. A new day is added each evening.</p>
    </Card>
    <Card><details className="learn"><summary>Learn more</summary>
      <p><b>Implied volatility (IV)</b> is how much movement option prices are paying for, as a yearly percentage. ATM IV is read from the CE and the PE at the strike nearest the market price, at each day’s close.</p>
      <p><b>Which expiry.</b> Each day uses the nearest expiry after that day. {index ? 'On expiry day the chart moves on to the next expiry.' : 'Shares have monthly expiries only, so the chart moves to the next month on expiry day.'}</p>
      <p><b>Reading it.</b> High IV means options are expensive: a buyer needs a bigger move to profit, and a seller is paid more for the risk. IV often rises before a known event, such as results or a policy decision, and drops once it is over. It also tends to jump when the price falls fast.</p>
      <p><b>Take care near expiry.</b> In the last day or two a small change in an option’s price moves its IV a lot, so a spike or dip there says little. The Friday dots help compare the same point in each week.</p>
      <p><b>Limits.</b> Old prices are adjusted for splits and bonuses. IV depends on the exact method and time of day, so it can differ from other sites by a point or so, and by more on the day before expiry.</p>
    </details></Card>
    {info && <Info d={d} h={h} onClose={() => setInfo(false)} onOverview={onOverview} />}
    <p className="note foot">Analysis only. This app can’t place orders. Not investment advice.</p>
  </main>
}

function Info({ d, h, onClose, onOverview }: { d: IvDays; h: History | null | undefined; onClose: () => void; onOverview: () => void }) {
  const last = d.days[d.days.length - 1], before = d.days[d.days.length - 2]
  const known = (v: (number | null)[]) => v.filter((x): x is number => x != null)
  const year = d.days.filter(x => x.day > plusDays(last.day, -366))
  const high = Math.max(...known(year.map(x => x.high ?? x.close))), low = Math.min(...known(year.map(x => x.low ?? x.close)))
  const s = h?.standing
  const rows: [string, string][] = [
    ['Last close', num(last.close)],
    ['Change', before ? `${signed(last.close - before.close)} (${signedPct(last.close / before.close - 1, 2)})` : DASH],
    ['Day’s range', last.low == null ? DASH : `${num(last.low)} to ${num(last.high)}`],
    ['Range, past 52 weeks', `${num(low)} to ${num(high)}`],
    ['ATM IV', pct(last.iv)],
    ['Next expiry', last.expiry ? day(last.expiry) : DASH],
    ['IV percentile (30-day IV, past year)', s ? num(s.percentile * 100, 0) : DASH],
    ['Stored since', day(d.days[0].day)],
    ['Lot size', d.lot == null ? DASH : num(d.lot, 0)],
  ]
  return <Dialog title={d.symbol} onClose={onClose} foot={<><span className="grow" /><button className="btn" onClick={onOverview}>Open overview</button></>}>
    <p className="mut">At the close of {day(last.day)}</p>
    <ul className="levels">{rows.map(([k, v]) => <li key={k}><span className="grow">{k}</span><b>{v}</b></li>)}</ul></Dialog>
}
