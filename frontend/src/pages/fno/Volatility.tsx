import { useExplain } from '../../insights/useExplain'
import { useEffect, useState } from 'react'
import { api, type Chain, type History } from './api'
import { GroupedBars, Legend, LineChart } from './charts'
import { day, num, pct, shortDay, signed, strike, weekday } from './format'
import { CALL, monthTicks, PUT, SIDES, Smile } from './Overview'
import { straddleNote, type Past } from './side'
import { Card, Seg, Stats } from './ui'

type Years = '1' | '3' | '5'
const PAST = { 1: 'past year', 3: 'past 3 years', 5: 'past 5 years' }

export default function Volatility({ c, h: year }: { c: Chain; h: Past }) {
  const [years, setYears] = useState<Years>('1')
  const [longer, setLonger] = useState<{ key: string; h: History } | null>(null)
  const [error, setError] = useState('')
  const key = `${c.symbol} ${c.expiry} ${years}`
  useEffect(() => {
    setError('')
    if (years === '1') return
    const abort = new AbortController()
    api.history(c.symbol, c.expiry, abort.signal, years).then(h => setLonger({ key, h })).catch(e => { if (!abort.signal.aborted) setError((e as Error).message) })
    return () => abort.abort()
  }, [c.symbol, c.expiry, years, key])
  const h = years !== '1' && longer?.key === key ? longer.h : year, loading = years !== '1' && longer?.key !== key && !error
  useExplain('fno.volatility', h && !loading ? { symbol: c.symbol, expiry: c.expiry, years: +years } : null)
  const s = h?.standing
  const term = h?.term ?? [], score = (h?.scorecard ?? []).slice(-26)
  const paid = h && h.scorecard.length > 3 ? straddleNote(h) : null
  const weeks = (h?.scorecard ?? []).map(x => Date.parse(x.expiry) - Date.parse(x.start) < 15 * 864e5)
  const kind = weeks.every(Boolean) ? 'weekly ' : weeks.some(Boolean) ? '' : 'monthly ' // weekly contracts of some indices have ended
  const span = h === year ? PAST[1] : PAST[years]
  return <>
    <Stats label="Volatility" items={[
      { id: 'atm', label: `At the money, ${shortDay(c.expiry)}`, value: pct(c.atm_iv), sub: c.live ? 'live' : 'at the close' },
      ...(s ? [
        { id: 'iv', label: '30-day IV', value: pct(s.iv), sub: `close of ${shortDay(s.day)}`, hint: 'Volatility priced in for the next 30 days, so days can be compared fairly' },
        { id: 'pc', label: 'IV percentile', value: num(s.percentile * 100, 0), sub: `of ${s.days} days`, hint: `Share of days in the ${span} with a lower 30-day IV` },
        { id: 'rank', label: 'IV rank', value: s.rank == null ? '–' : num(s.rank * 100, 0), sub: 'between low and high', hint: `0 is the lowest 30-day IV of the ${span}, 100 the highest` },
        { id: 'rv', label: 'Actual volatility', value: pct(s.rv), sub: 'last 20 days', hint: 'How much the price has really moved, on the same yearly scale' },
        { id: 'gap', label: 'IV minus actual', value: s.rv == null ? '–' : signed((s.iv - s.rv) * 100, 1), sub: 'points', hint: 'Above zero, option buyers are paying for more movement than there has been lately' }] : []),
    ]} />
    {h && s && <Card title="Priced-in volatility against what happened" sub={`30-day implied volatility and the last 20 days’ actual volatility, at each close since ${day(h.days[0].day)}`}
      right={<><span className="mut" role="status">{loading ? 'Loading…' : error}</span><Seg blue label="Period" value={years} onChange={setYears} options={(['1', '3', '5'] as const).map(id => ({ id, label: `${id}Y`, title: PAST[id] }))} /></>}>
      <Legend items={[{ name: '30-day implied', color: CALL }, { name: '20-day actual', color: PUT }]} />
      <LineChart label={`Implied and actual volatility over the ${span}`} height={280} xs={h.days.map((_, i) => i)} xTicks={monthTicks(h.days.map(d => d.day))}
        series={[{ name: 'implied', color: CALL, values: h.days.map(d => d.iv) }, { name: 'actual', color: PUT, values: h.days.map(d => d.rv) }]}
        xFormat={i => h.days[i].day} yFormat={v => pct(v, 0)} tipFormat={v => pct(v)} tipTitle={i => weekday(h.days[i].day)} tipExtra={i => <span>{c.symbol} {num(h.days[i].close)}</span>} /></Card>}
    <div className="two">
      <Card title="By strike" sub="Higher ends mean more is paid for protection on that side"><Legend items={SIDES} /><Smile c={c} /></Card>
      <Card title="By expiry" sub="At-the-money volatility for each expiry, at the last close">
        {term.length > 1 ? <LineChart label="Volatility by expiry" height={272} xs={term.map(t => t.days)} series={[{ name: 'at the money', color: CALL, area: true, values: term.map(t => t.iv) }]}
          xFormat={v => `${num(v, 0)}d`} yFormat={v => pct(v)} tipTitle={v => { const t = term.find(q => q.days === v)!; return `${shortDay(t.expiry)}, ${t.days} days` }} />
          : <p className="empty">{h === undefined ? 'Loading…' : 'Only one expiry traded at the money.'}</p>}</Card>
    </div>
    {paid && <Card title="Did buying a straddle pay?" sub={`The at-the-money CE and PE, bought at the close of one expiry and held to the next. Real closing prices, before charges.`}>
      <p className="lead" style={{ marginBottom: 12 }}>The price moved more than the straddle cost in <b>{paid.won} of {paid.of}</b> {kind}expiries over the {span}. A buyer averaged <b>{paid.average} points</b> each time, and a seller the opposite.{paid.of < 20 && ' That is too few to read much into.'}</p>
      <Legend items={[{ name: 'What it cost', color: CALL, box: true }, { name: 'How far the price ended from the strike', color: PUT, box: true }]} />
      <GroupedBars label="Straddle cost and actual move by expiry" height={260} xs={score.map((_, i) => i)} xFormat={i => shortDay(score[i].expiry)} yFormat={v => num(v, 0)} tipFormat={v => num(v, 1)}
        series={[{ name: 'cost', color: CALL, values: score.map(x => x.cost) }, { name: 'move', color: PUT, values: score.map(x => x.move) }]}
        tipTitle={i => `${shortDay(score[i].start)} to ${shortDay(score[i].expiry)}`} tipExtra={i => <span>Strike {strike(score[i].strike)}, ended {num(score[i].close, 0)}</span>} />
    </Card>}
  </>
}
