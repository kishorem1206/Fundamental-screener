import { useExplain } from '../../insights/useExplain'
import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, type BacktestLeg, type BacktestResult, type Catalogue, type Compared, type Summary } from './api'
import { Legend, LineChart, PROFIT_LOSS, Ranges, Ring } from './charts'
import { compact, day, num, pct, rupees, shortDay, signedCompact, signedRupees, strike, weekday } from './format'
import { monthTicks } from './Overview'
import { Shape } from './strategies'
import { Card, Seg, Stats } from './ui'

interface Timing { min_days: string; max_days: string; exit_days: string; stop: string; target: string; hold: string; spread: string; signal: string; since: string }
/** Weekly expiries exist only for these two; the rest trade month to month. Stock options are
    closed early because they settle in shares. */
const usual = (symbol: string, index: boolean): Timing => ({
  ...(symbol === 'NIFTY' || symbol === 'SENSEX' ? { min_days: '2', max_days: '8', exit_days: '0' } : { min_days: '10', max_days: '35', exit_days: index ? '0' : '2' }),
  stop: '', target: '', hold: '', spread: index ? '1' : '2', signal: 'any', since: '',
})
/** Form text to API values: percentages become shares and blanks are left out. */
const asQuery = (t: Timing) => Object.fromEntries(Object.entries(t).filter(([, v]) => v !== '')
  .map(([k, v]) => [k, ['stop', 'target', 'spread'].includes(k) ? String(Number(v) / 100) : v]))

const legName = (l: BacktestLeg) => `${l.side === 'BUY' ? 'Buy' : 'Sell'} ${l.quantity > 1 ? `${l.quantity} ` : ''}${l.right}`
const NEW_RULES = '2024-11-01' // larger lots, and weekly expiries on one index per exchange
const yearAgo = () => { const d = new Date(); d.setFullYear(d.getFullYear() - 1); return d.toISOString().slice(0, 10) }

/** The server judges the test; this puts its judgement next to the average trade. */
function verdict(s: Summary | null, told: BacktestResult['verdict']): [string, ReactNode] {
  if (!s || told === 'NONE') return ['No trades', 'No stored day met these rules. Widen the days to expiry or loosen the entry condition.']
  const each = <>{signedRupees(s.average)} a trade after charges, one lot at a time.</>
  if (told === 'TOO_FEW') return ['Too few trades to judge', <>{each} With {s.trades} trades, luck decides most of it.</>]
  if (told === 'MADE_MONEY') return ['Made money', <>{each} The range stays above zero, but this is one market, and past trades don’t promise future ones.</>]
  if (told === 'LOST_MONEY') return ['Lost money', <>{each} The whole likely range is below zero.</>]
  return [s.average > 0 ? 'A gain that could be luck' : 'A loss that could be luck', <>{each} The likely range includes zero, so this doesn’t show an edge either way.</>]
}

export default function Backtest({ symbol, index, strategy, onStrategy }: { symbol: string; index: boolean; strategy: string; onStrategy: (id: string) => void }) {
  const [known, setKnown] = useState<Catalogue | null>(null)
  const [timing, setTiming] = useState(() => usual(symbol, index))
  const [deltas, setDeltas] = useState<Record<string, string[]>>({})
  const [result, setResult] = useState<BacktestResult | null>(null)
  const [others, setOthers] = useState<Compared[] | null>(null)
  const [error, setError] = useState('')
  const [all, setAll] = useState(false)
  useEffect(() => { api.strategies().then(setKnown).catch(e => setError(e.message)) }, [])

  const chosen = known?.strategies.find(s => s.id === strategy) ?? known?.strategies[0]
  const wanted = chosen && (deltas[chosen.id] ?? chosen.legs.map(l => String(l.delta)))
  const query = JSON.stringify({ symbol, ...asQuery(timing) })
  const legs = JSON.stringify(wanted)
  useEffect(() => {
    if (!chosen) return
    const abort = new AbortController()
    const wait = setTimeout(() => api.backtest({ ...JSON.parse(query), strategy: chosen.id, deltas: JSON.parse(legs) }, abort.signal)
      .then(r => { setResult(r); setError('') }).catch(e => { if (!abort.signal.aborted) setError(e.message) }), 250)
    return () => { clearTimeout(wait); abort.abort() }
  }, [query, chosen, legs])
  useEffect(() => {
    if (!known) return
    const abort = new AbortController()
    const wait = setTimeout(() => api.compare(JSON.parse(query), abort.signal).then(setOthers).catch(() => { if (!abort.signal.aborted) setOthers(null) }), 400)
    return () => { clearTimeout(wait); abort.abort() }
  }, [query, known])

  const s = result?.summary ?? null
  const curve = useMemo(() => {
    let total = 0
    const closed = [...(result?.trades ?? [])].sort((a, b) => (a.closed < b.closed ? -1 : 1))
    return { days: [result?.first ?? '', ...closed.map(t => t.closed)], totals: [0, ...closed.map(t => (total += t.net))], trades: closed }
  }, [result])
  const years = useMemo(() => {
    const by = new Map<string, number[]>()
    for (const t of result?.trades ?? []) by.set(t.opened.slice(0, 4), [...(by.get(t.opened.slice(0, 4)) ?? []), t.net])
    return [...by].sort(([a], [b]) => (a < b ? 1 : -1)).map(([year, nets]) => ({ year, n: nets.length, won: nets.filter(x => x > 0).length / nets.length, total: nets.reduce((a, b) => a + b, 0), worst: Math.min(...nets) }))
  }, [result])
  const ranked = useMemo(() => (others ?? []).flatMap(o => o.summary ? [{ ...o, summary: o.summary }] : []).sort((a, b) => b.summary.average - a.summary.average), [others])

  useExplain('fno.backtest', result && chosen ? { ...JSON.parse(query), strategy: chosen.id, deltas: JSON.parse(legs) } : null)
  if (!known || !chosen || !wanted) return <main><Card><p className="empty">{error || 'Loading the strategies…'}</p></Card></main>
  const name = (id: string) => known.strategies.find(x => x.id === id)!.name
  const set = (k: keyof Timing) => (e: { target: { value: string } }) => setTiming({ ...timing, [k]: e.target.value })
  const field = (label: string, k: keyof Timing, unit = '', hint?: string, blank?: string) => <label className="field" title={hint}><span>{label}</span>
    <span className="box"><input type="number" min={0} step="any" value={timing[k]} placeholder={blank} onChange={set(k)} />{unit && <em>{unit}</em>}</span></label>
  const [headline, why] = verdict(s, result?.verdict ?? 'NONE')
  const rows = all ? [...curve.trades].reverse() : [...curve.trades].reverse().slice(0, 12)

  return <>
    <main>
      {error && <div className="notice bad" role="alert">{error}</div>}
      <Seg label="Trades opened" value={timing.since === '' ? 'all' : timing.since === NEW_RULES ? 'rules' : 'year'} onChange={v => setTiming({ ...timing, since: v === 'all' ? '' : v === 'rules' ? NEW_RULES : yearAgo() })}
        options={[{ id: 'all', label: 'All stored years' }, { id: 'rules', label: 'Since Nov 2024', title: 'Under today’s lot sizes and weekly expiry rules' }, { id: 'year', label: 'Last year' }]} />
      {s && result && <>
        <Stats label="Results" items={[
          { id: 'avg', label: 'Average trade', value: <span className={s.average >= 0 ? 'up' : 'dn'}>{signedRupees(s.average)}</span>, sub: 'after charges' },
          { id: 'range', label: 'Likely true average', value: s.range ? `${num(s.range[0] / 1000, 1)} to ${num(s.range[1] / 1000, 1)}K` : '–', sub: s.range ? '95% range' : 'needs 10 trades', hint: 'Where the long-run average probably lies, given how much the trades vary' },
          { id: 'n', label: 'Trades', value: s.trades, sub: `${pct(s.win_rate, 0)} made money` },
          { id: 'total', label: 'Total', value: <span className={s.total >= 0 ? 'up' : 'dn'}>{signedRupees(s.total)}</span>, sub: `charges ${rupees(s.charges)}` },
          { id: 'worst', label: 'Worst trade', value: signedRupees(s.worst), sub: `best ${signedRupees(s.best)}` },
          { id: 'dd', label: 'Deepest fall', value: rupees(s.drawdown), sub: 'from a previous high', hint: 'Largest drop in the running total, counted when trades close' },
        ]} />
        <Card title={`${chosen.name} on ${result.symbol}`} sub="Running total after charges, one lot at a time, at each trade’s close">
          <Legend items={[{ name: 'Profit or loss so far', color: PROFIT_LOSS }]} />
          <LineChart label="Running profit or loss" height={290} zero xs={curve.totals.map((_, i) => i)} xTicks={monthTicks(curve.days)}
            series={[{ name: 'total', color: '', split: true, values: curve.totals }]} xFormat={i => curve.days[i]} yFormat={v => (v < 0 ? '−₹' : '₹') + compact(Math.abs(v))} tipFormat={signedRupees} tipTitle={i => weekday(curve.days[i])}
            tipExtra={i => i > 0 && <span>{signedRupees(curve.trades[i - 1].net)} on this trade ({curve.trades[i - 1].reason.toLowerCase()})</span>} /></Card>
      </>}
      {result && !s && <Card><p className="empty">No trade in {result.sessions} trading days met these rules.</p></Card>}
      <Card title="The same rules with every strategy" sub={`Average result per trade on ${symbol}, with its 95% likely range, at each strategy’s usual strikes. Click one to open it.`}>
        {ranked.length ? <>
          <Ranges unit="₹ per trade" format={v => signedRupees(Math.round(v))} short={signedCompact} rows={ranked.map(o => ({
            id: o.strategy, name: <span className="r"><Shape id={o.strategy} />{name(o.strategy)}</span>, sub: `${o.summary.trades} trades, ${pct(o.summary.win_rate, 0)} won`,
            points: [{ color: 'var(--s1)', at: o.summary.average, lo: o.summary.range?.[0] ?? o.summary.average, hi: o.summary.range?.[1] ?? o.summary.average }],
            title: `${name(o.strategy)}: average ${signedRupees(o.summary.average)}, total ${signedRupees(o.summary.total)}, worst ${signedRupees(o.summary.worst)}` }))}
            selected={chosen.id} onPick={onStrategy} />
          <p className="note" style={{ marginTop: 10 }}>With this many strategies side by side, the top one often got there by chance. A range that crosses zero could be luck.</p></>
          : <p className="empty">{others ? 'No strategy found a trade under these rules.' : 'Testing every strategy…'}</p>}
      </Card>
      {years.length > 1 && <Card title="Year by year" sub="By the day each trade was opened. An edge that is real shows up in most years, not one."><div className="scroll"><table className="plain">
        <thead><tr><th scope="col">Year</th><th scope="col">Trades</th><th scope="col">Made money</th><th scope="col">Average</th><th scope="col">Total</th><th scope="col">Worst</th></tr></thead>
        <tbody>{years.map(y => <tr key={y.year}><th scope="row">{y.year}</th><td>{y.n}</td><td>{pct(y.won, 0)}</td><td className={y.total >= 0 ? 'up' : 'dn'}>{signedRupees(y.total / y.n)}</td><td className={y.total >= 0 ? 'up' : 'dn'}><b>{signedRupees(y.total)}</b></td><td>{signedRupees(y.worst)}</td></tr>)}</tbody></table></div></Card>}
      {s && <Card title="Trades" sub="Latest first. Prices are per share and include the cost of the spread." right={curve.trades.length > 12 && <button className="btn" aria-pressed={all} onClick={() => setAll(!all)}>{all ? 'Latest 12' : `All ${curve.trades.length}`}</button>}>
        <div className="scroll"><table className="plain">
          <thead><tr><th scope="col">Opened</th><th scope="col">Closed</th><th scope="col" className="l">Legs, price in → out</th><th scope="col">Lot</th><th scope="col">Before charges</th><th scope="col">Charges</th><th scope="col">Result</th><th scope="col">Closed by</th></tr></thead>
          <tbody>{rows.map(t => <tr key={t.opened}><th scope="row">{day(t.opened)}</th><td>{shortDay(t.closed)}</td>
            <td className="l legs-cell">{t.legs.map((l, i) => <span key={i}>{l.side === 'BUY' ? '+' : '−'}{l.quantity > 1 ? `${l.quantity}×` : ''}{strike(l.strike)} {l.right} <span className="mut">{num(l.entry, 1)} → {num(l.exit, 1)}</span></span>)}</td>
            <td>{t.lot}</td><td>{signedRupees(t.gross)}</td><td>{rupees(t.charges)}</td><td className={t.net >= 0 ? 'up' : 'dn'}><b>{signedRupees(t.net)}</b></td>
            <td title={t.estimated ? 'At least one leg hardly traded that day, so its exit price is estimated' : undefined}>{t.reason}{t.estimated && ' *'}</td></tr>)}</tbody>
        </table></div>
        {s.estimated > 0 && <p className="note" style={{ marginTop: 8 }}>* Exit price estimated for at least one leg, because fewer than 10 lots traded that day.</p>}</Card>}
    </main>
    <aside>
      <Card hero label="Verdict"><div className="r" style={{ gap: 18 }}>
        <Ring share={s?.win_rate ?? null}>{s ? pct(s.win_rate, 0) : '–'}</Ring>
        <div><small>{s ? 'of trades made money' : 'Result'}</small><h2>{headline}</h2></div></div><p>{why}</p></Card>
      <Card title="Rules" right={<button className="btn" onClick={() => { setTiming(usual(symbol, index)); setDeltas({}) }}>Reset</button>}>
        <div className="form">
          <label className="field"><span>Strategy</span><select className="input" value={chosen.id} onChange={e => onStrategy(e.target.value)}>
            {[...new Set(known.strategies.map(x => x.view))].map(v => <optgroup key={v} label={v}>{known.strategies.filter(x => x.view === v).map(x => <option key={x.id} value={x.id}>{x.name}</option>)}</optgroup>)}</select></label>
          <h3>Strikes, by delta</h3>
          {chosen.legs.map((l, i) => <label key={i} className="field"><span>{legName(l)}</span><span className="box"><input type="number" min={0.02} max={0.95} step={0.05} value={wanted[i]}
            onChange={e => setDeltas({ ...deltas, [chosen.id]: wanted.map((d, j) => (j === i ? e.target.value : d)) })} /></span></label>)}
          <p className="note">0.5 is at the money. Lower is further out and cheaper.</p>
          <h3>When to open</h3>
          <div className="pair">{field('Expiry at least', 'min_days', 'days')}{field('and at most', 'max_days', 'days', 'Calendar days, up to 60')}</div>
          <label className="field"><span>Only on</span><select className="input" value={timing.signal} onChange={set('signal')}>{Object.entries(known.signals).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
          <h3>When to close</h3>
          {field('Before expiry', 'exit_days', 'days', '0 holds to expiry. If that day is a holiday, it closes on the trading day before.')}
          <div className="pair">{field('Stop at a loss of', 'stop', '%', 'Share of the premium paid or received', 'none')}{field('Take a gain of', 'target', '%', 'Share of the premium paid or received', 'none')}</div>
          {field('After holding', 'hold', 'days', 'Calendar days', 'any')}
          <h3>Costs</h3>
          {field('Spread lost on each fill', 'spread', '%', 'Closing files have no bid and ask, so this is an assumption. At least one 5 paise tick.')}
        </div></Card>
      {result && <Card title="How far to trust this"><ul className="prose note">
        <li><b>{day(result.first)} to {day(result.last)}</b>, {result.sessions} trading days.{result.restarted && ` Earlier days are left out because a dividend, demerger or similar event reset ${symbol}’s contracts.`}</li>
        <li>Trades open and close at <b>daily closing prices</b>. Stops and targets are checked once a day, so a fast fall can go past a stop, and intraday rules can’t be tested here.</li>
        <li>Real NSE and BSE prices with brokerage, STT and other charges. The spread is your assumption above.{s && s.estimated > 0 && ` ${s.estimated} of ${s.trades} exits used an estimated price.`}</li>
        {result.unmatched_days > 0 && <li>On {result.unmatched_days} of {result.allowed_days} possible days no suitable contracts were trading, so nothing was opened.</li>}
        {result.first < NEW_RULES && !timing.since && <li><b>Older years ran under other rules.</b> Lots were smaller, more indices had weekly expiries, and STT and exchange charges were different. Each trade uses the lot size and main charges of its own day. “Since Nov 2024” leaves those years out.</li>}
        <li>One trade at a time, in the nearest expiry allowed. Margin for sold options isn’t counted.</li>
        {!index && timing.exit_days === '0' && <li>Stock options settle in shares. This test assumes cash at the closing price.</li>}
        <li>Entries, exits and strikes are worked out by <a href="https://github.com/goldspanlabs/optopsy" target="_blank" rel="noreferrer">optopsy</a>.</li>
      </ul></Card>}
    </aside>
  </>
}
