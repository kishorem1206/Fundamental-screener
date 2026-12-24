import { useExplain } from '../../insights/useExplain'
import { LoginButton } from './broker'
import { useEffect, useState } from 'react'
import { api, type Check, type Signal, type Signals, type Study, type Tested } from './api'
import { CandleChart, Legend, Ranges } from './charts'
import { clock, day, num, pct, shortDay, signed } from './format'
import { Card, Move, Pct, Seg } from './ui'

const REFRESH_MS = 20000
const time = (iso: string) => iso.slice(11, 16)
const ENDED: Record<string, string> = { stop: 'Stop', 'middle band': 'Middle band', 'close of day': '15:15 exit', open: 'Still running' }
const DIRECTION = { 1: 'Long', [-1]: 'Short' } as Record<number, string>

const CHECKS: { id: Check; name: string; now: (n: Signals['now']) => string }[] = [
  { id: 'squeeze', name: 'Squeeze in the last 5 candles', now: () => 'Band width in its lowest 20%' },
  { id: 'band', name: 'Close outside the band', now: n => `${num(n.close)}; bands ${num(n.lower)} to ${num(n.upper)}` },
  { id: 'previous', name: 'Close beyond the previous candle', now: n => `Its range was ${num(n.low_before)} to ${num(n.high_before)}` },
  { id: 'rsi', name: 'RSI above 60, or below 40', now: n => num(n.rsi) },
  { id: 'macd', name: 'MACD on the right side of its signal', now: n => `Histogram ${signed(n.hist)}` },
  { id: 'histogram', name: 'Histogram growing that way', now: n => `${signed(n.hist_before)} to ${signed(n.hist)}` },
]

/** What the stored test showed, as the server worked it out: never typed in here. */
const TESTED = { PASSED: 'Passed its test', LOST: 'Lost money after costs', NO_EDGE: 'No edge found' }
const AVERAGE = { BELOW: 'In testing, these signals lost money on average after costs.', ABOVE: 'In testing, these signals made money on average after costs.', MIXED: 'In testing, the average after costs was above zero in one period and below it in the other.' }

function Checklist({ s, tested }: { s: Signals; tested: string }) {
  const mark = (met: boolean) => <td>{met ? <b className="met">✓<span className="sr">Met</span></b> : <span className="mut">–<span className="sr">Not met</span></span>}</td>
  const met = (side: 'long' | 'short') => CHECKS.filter(c => s.checks[side][c.id]).length
  const news = s.fresh[0]
  return <Card title={news ? `${DIRECTION[news.side]} signal at ${time(news.at)}` : 'No new signal'} sub={`5-minute candle closed ${shortDay(s.closed)}, ${time(s.closed)}`}>
    {news && <p className="notice">Close {num(news.price)}. The rules put the stop at {num(news.stop)}. {tested}</p>}
    <table className="plain checks"><thead><tr><th scope="col">Rule</th><th scope="col">Long</th><th scope="col">Short</th></tr></thead>
      <tbody>{CHECKS.map(c => <tr key={c.id}><th scope="row">{c.name}<small>{c.now(s.now)}</small></th>{mark(s.checks.long[c.id])}{mark(s.checks.short[c.id])}</tr>)}</tbody>
      <tfoot><tr><th scope="row">Rules met</th><td>{met('long')} of 6</td><td>{met('short')} of 6</td></tr></tfoot></table>
    {!s.in_hours && <p className="note">Signals only count between 09:30 and 14:45.</p>}
  </Card>
}

function Recent({ s, index }: { s: Signals; index: boolean }) {
  return <Card title="Recent signals" sub={`Base rules on the last ${new Set(s.signals.map(t => t.in.slice(0, 10))).size} days that had one. Results are after charges and slippage.`}>
    {s.signals.length ? <div className="scroll short"><table className="plain">
      <thead><tr><th scope="col">Signal</th><th scope="col" className="l">Side</th><th scope="col">Close</th><th scope="col">Stop</th><th scope="col">Exit</th><th scope="col" className="l">Ended by</th><th scope="col">Furthest ahead</th><th scope="col">Result</th></tr></thead>
      <tbody>{s.signals.map(t => <tr key={t.in}><th scope="row">{shortDay(t.in)}, {time(t.in)}</th><td className="l">{DIRECTION[t.side]}</td><td>{num(t.entry)}</td><td>{num(t.stop)}</td>
        <td>{num(t.exit)}</td><td className="l">{ENDED[t.reason] ?? t.reason}{t.reason !== 'open' && `, ${time(t.out)}`}</td><td>{num(t.best, 1)} × ATR</td><td><Result t={t} index={index} /></td></tr>)}</tbody>
    </table></div> : <p className="empty">No signals in the stored candles.</p>}
  </Card>
}
const Result = ({ t, index }: { t: Signal; index: boolean }) => index ? <Move v={t.net} d={1} /> : <Pct v={t.net_pct / 100} d={2} />

function Tests({ study, index }: { study: Study; index: boolean }) {
  const [group, setGroup] = useState<'NIFTY' | 'stocks'>(index ? 'NIFTY' : 'stocks')
  const [when, setWhen] = useState<'dev' | 'held'>('held')
  const nifty = group === 'NIFTY', digits = nifty ? 1 : 3
  const money = (v: number) => signed(v, digits) + (nifty ? '' : '%')
  const rows = study.names.filter(n => study.dev[group][n.id]?.n && study.held[group][n.id]?.n)
  const range = (t: Tested) => `${money(t.range[0])} to ${money(t.range[1])}`
  const passed = rows.filter(n => study.dev[group][n.id].range[0] > 0 && study.held[group][n.id].mean > 0).length
  const span = (d: string[]) => `${day(d[0])} to ${day(d[d.length - 1])}`
  const days = (p: 'dev' | 'held') => (nifty ? study[p].nifty_days : study[p].stock_days)
  return <>
    <Card title="Did any version make money?" sub={`Average result per signal after costs, in ${nifty ? 'NIFTY points' : 'percent of the trade'}. ${passed ? `${passed} of ${rows.length}` : `None of the ${rows.length}`} versions passed.`}
      right={<Seg blue label="Market" value={group} onChange={setGroup} options={[{ id: 'NIFTY', label: 'NIFTY' }, { id: 'stocks', label: `${study.stocks.length} stocks` }]} />}>
      <Legend items={[{ name: `First nine months (${span(days('dev'))})`, color: 'var(--s1)' }, { name: `Held-back three months (${span(days('held'))})`, color: 'var(--s2)' }]} />
      <Ranges unit={nifty ? 'Points per signal' : 'Percent per signal'} format={money} short={v => signed(v, nifty ? 0 : 2)} rows={rows.map(n => {
        const a = study.dev[group][n.id], b = study.held[group][n.id]
        return { id: n.id, name: n.name, sub: `${num(a.n, 0)} and ${num(b.n, 0)} signals`, title: `${n.note && `${n.note}. `}First nine months ${money(a.mean)} (${range(a)}). Held back ${money(b.mean)} (${range(b)}).`,
          points: [a, b].map((t, i) => ({ color: `var(--s${i + 1})`, at: t.mean, lo: t.range[0], hi: t.range[1] })) }
      })} />
      <p className="note">Dots are averages, lines are the likely range (95%), and the figure on the right is the first nine months. To pass, the whole range had to be above zero in the first nine months and the average above zero in the held-back three. That bar was set before the results were seen.</p>
    </Card>
    <Card title="The numbers" sub={span(days(when))} right={<Seg blue label="Period" value={when} onChange={setWhen} options={[{ id: 'dev', label: 'First nine months' }, { id: 'held', label: 'Held-back three' }]} />}>
      <div className="scroll"><table className="plain">
        <thead><tr><th scope="col">Version</th><th scope="col">Signals</th><th scope="col">Winners</th><th scope="col">Net</th><th scope="col">Per signal</th><th scope="col">Before costs</th><th scope="col">Profit factor</th><th scope="col">Drawdown</th><th scope="col">False signals</th><th scope="col">2 × ATR (random)</th></tr></thead>
        <tbody>{rows.map(n => {
          const t = study[when][group][n.id]
          return <tr key={n.id} title={n.note}><th scope="row">{n.name}</th><td>{num(t.n, 0)}</td><td>{pct(t.win_rate, 0)}</td><td>{signed(t.net, nifty ? 0 : 1)}{!nifty && '%'}</td><td>{money(t.mean)}</td><td>{money(t.before_costs)}</td>
            <td>{num(t.profit_factor)}</td><td>{num(t.drawdown, nifty ? 0 : 1)}{!nifty && '%'}</td><td>{pct(t.false, 0)}</td><td>{pct(t.reach, 0)} <span className="mut">({pct(t.usual, 0)})</span></td></tr>
        })}</tbody></table></div>
      <p className="note">{nifty ? 'Points on one futures lot.' : 'Percentages are of a ₹5 lakh share trade, added up across all ten stocks.'} A false signal never got 1 × ATR ahead before its exit. The last column is how often price moved 2 × ATR the signal’s way within 10 candles, with random candles in brackets.</p>
    </Card></>
}

export default function StudyView({ symbol, index, login }: { symbol: string; index: boolean; login: boolean }) {
  const [now, setNow] = useState<Signals | null>(null)
  const [error, setError] = useState('')
  const [study, setStudy] = useState<Study | null>(null)
  const [noStudy, setNoStudy] = useState('')
  useEffect(() => {
    const abort = new AbortController()
    let timer = 0
    const load = async () => {
      let again = true
      if (!document.hidden) {
        try {
          const s = await api.signals(symbol, abort.signal)
          setNow(s); setError(''); again = s.live
        } catch (e) {
          if (abort.signal.aborted) return
          setError((e as Error).message)
        }
      }
      if (again && !abort.signal.aborted) timer = window.setTimeout(load, REFRESH_MS)
    }
    load()
    api.study(symbol, abort.signal).then(setStudy).catch(e => { if (!abort.signal.aborted) setNoStudy(e.message) })
    return () => { abort.abort(); clearTimeout(timer) }
  }, [symbol])

  useExplain('fno.study', now && { symbol })
  const own = study && (index ? symbol === 'NIFTY' && study.held.NIFTY.base : study.held.by_stock[symbol])
  const base = study && study.held[index ? 'NIFTY' : 'stocks'].base
  const first = study && study.dev[index ? 'NIFTY' : 'stocks'].base
  const told = study?.verdicts[index ? 'NIFTY' : 'stocks'], tested = told ? AVERAGE[told.average] : ''
  const money = (t: Tested) => index ? `${signed(t.mean, 1)} points` : `${signed(t.mean, 3)}%`
  return <>
    <main>
      {error && <div className="notice bad" role="alert"><span>{error}{now && ` Showing candles up to ${time(now.until)}.`}</span>{login && /log(ged)? in/i.test(error) && <LoginButton />}</div>}
      {now && !now.live && <div className="notice"><span><b>Stored candles up to {shortDay(now.until)}, {time(now.until)}, not live.</b> {now.note ?? 'Live signals need a Kite login, with a key that has Zerodha’s market-data plan.'}</span>{login && <LoginButton />}</div>}
      {now ? <>
        <Card title={`${symbol}, 5-minute candles`} sub={`The last two trading days, with base-rule signals. ${tested}`.trim()} right={now.live && <span className="tag">Live, {clock(now.until)}</span>}>
          <CandleChart candles={now.candles} label={`${symbol} 5-minute candles with Bollinger Bands and signals`} marks={[
            ...now.signals.map(t => ({ at: t.in, side: t.side, text: `${DIRECTION[t.side]} signal, ${ENDED[t.reason]?.toLowerCase()} ${t.reason === 'open' ? '' : time(t.out)}`.trim() })),
            ...now.fresh.map(f => ({ at: f.at, side: f.side, text: `${DIRECTION[f.side]} signal` }))]} />
        </Card>
        <Recent s={now} index={index} />
      </> : !error && <Card><p className="empty">Loading candles…</p></Card>}
      {study ? <Tests key={String(index)} study={study} index={index} /> : <Card><p className="empty">{noStudy || 'Loading the test results…'}</p></Card>}
      <p className="note foot">Signals only. This app can’t place orders. Not investment advice.</p>
    </main>
    <aside>
      {told && base && first && <Card hero label="Verdict"><small>Tested on a year of 1-minute candles</small><h2>{TESTED[told!.verdict]}</h2>
        <p>After costs, the base rules averaged {money(first)} per signal on {index ? 'NIFTY' : 'ten stocks'} in the first nine months and {money(base)} in the held-back three.</p>
        {own && !index && <p>{symbol} alone, held-back months: {money(own)} over {own.n} signals.</p>}
        {!own && <p>{symbol} itself was not in the test.</p>}</Card>}
      {now && <Checklist s={now} tested={tested} />}
      {study && <Card title="Your two check cases" sub="NIFTY, 23 Dec 2026"><ul className="prose note">
        <li><b>11:40, failed.</b> The rules skipped it: RSI was 56.4, below 60.</li>
        <li><b>12:20, followed through.</b> The rules missed it by a hair: RSI was 59.98. They signalled at 12:35 instead, and the stop was hit at 13:32, before the later rise. The 3-minute version caught it at 12:24 but left at 13:35, down 38 points.</li>
      </ul></Card>}
      {study && <Card title="How far to trust this"><ul className="prose note">
        <li><b>The held-back months were not fully unseen.</b> Your 60-day test and an earlier study had already covered them for this idea.</li>
        <li><b>Your 60-day test:</b> on the same days I count {study.earlier.n} trades against your 58, and {signed(study.earlier.points, 0)} points after costs ({signed(study.earlier.points_before_costs, 0)} before) against your −494. The exits or costs must differ.</li>
        <li><b>Costs matter.</b> NIFTY is costed as one futures lot, about {num(study.held.NIFTY.base.cost, 0)} points a round trip in the held-back months. Stocks are costed as intraday shares, about {num(study.held.stocks.base.cost, 2)}%. An option buyer would also pay time decay.</li>
        <li><b>The six numbered versions</b> change one thing each. Hover over a row for what it changes. The stop is watched on 1-minute candles.</li>
        <li><b>Stocks tested:</b> {study.stocks.join(', ')}. They were the most traded in options in December 2025, before the test began.</li>
      </ul></Card>}
    </aside>
  </>
}
