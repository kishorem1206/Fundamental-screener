import { useState } from 'react'
import type { Chain, History, Row } from './api'
import { nearRows } from './ChainTable'
import { GroupedBars, Legend, LineChart, type Ref } from './charts'
import { compact, month, num, pct, shortDay, signed, signedCompact, strike, weekday } from './format'
import type { Past } from './side'
import { Card, Move, Reading, Seg, Stats } from './ui'

export const CALL = 'var(--s1)', PUT = 'var(--s2)'
export const SIDES = [{ name: 'CE', color: CALL, box: true }, { name: 'PE', color: PUT, box: true }]
export const spotRef = (c: Chain): Ref => ({ value: c.spot, label: `${c.live ? 'Now' : 'Close'} ${num(c.spot, 0)}` })

/** First trading day of each month, thinned so labels never touch. */
export function monthTicks(days: string[], most = 9): Ref[] {
  const starts = days.flatMap((d, i) => i && d.slice(0, 7) !== days[i - 1].slice(0, 7) ? [{ value: i, label: month(d) }] : [])
  const every = Math.ceil(starts.length / most)
  return starts.filter((_, i) => i % every === 0)
}

export function ChainStats({ c }: { c: Chain }) {
  return <Stats label="Key figures" items={[
    ...(c.future ? [{ id: 'fut', label: `Future, ${shortDay(c.future.expiry)}`, value: num(c.future.ltp, c.spot < 5000 ? 2 : 0), sub: `${signed(c.future.ltp - c.spot, 1)} vs price` }] : []),
    { id: 'iv', label: 'At-the-money IV', value: pct(c.atm_iv), sub: c.vix && c.kind === 'index' ? `India VIX ${num(c.vix)}` : `${num(c.days, c.days < 10 ? 1 : 0)} days to expiry`, hint: 'Volatility the market is pricing into the nearest strike' },
    { id: 'move', label: 'Expected move', value: c.expected_move ? `±${num(c.expected_move, c.spot < 5000 ? 1 : 0)}` : '–', sub: c.expected_move ? `±${pct(c.expected_move / c.spot)} by ${shortDay(c.expiry)}` : undefined, hint: 'About two times in three, the price should end inside this range' },
    { id: 'straddle', label: 'At-the-money straddle', value: num(c.straddle, c.spot < 5000 ? 2 : 0), sub: `${strike(c.atm_strike)} CE and PE`, hint: 'What a CE and a PE at the nearest strike cost together' },
    { id: 'pcr', label: 'PCR', value: num(c.pcr_oi), sub: `${num(c.pcr_volume)} by volume`, hint: 'PE open interest divided by CE open interest' },
    { id: 'pain', label: 'Max pain', value: strike(c.max_pain), sub: c.max_pain ? `${signed(c.max_pain - c.spot, 0)} from price` : undefined, hint: 'Expiry price at which option buyers together collect the least' },
  ]} />
}

const SPANS = { '3M': 63, '6M': 126, '1Y': 252 }

function PriceCard({ c, h }: { c: Chain; h: History }) {
  const [span, setSpan] = useState<keyof typeof SPANS>('3M')
  const today = c.captured_at.slice(0, 10)
  const past = h.days.filter(d => d.day < today).slice(-SPANS[span])
  const days = [...past.map(d => d.day), today]
  const closes = [...past.map(d => d.close), c.spot]
  // Weekdays from now to expiry; the range widens with the square root of time.
  const ahead: string[] = []
  for (let t = Date.parse(today) + 864e5; t <= Date.parse(c.expiry); t += 864e5) if (![0, 6].includes(new Date(t).getUTCDay())) ahead.push(new Date(t).toISOString().slice(0, 10))
  const n = closes.length, all = [...days, ...ahead], move = c.expected_move ?? 0
  const edge = (sign: number) => all.map((_, i) => i < n - 1 || !move ? null : c.spot + ((c.forward - c.spot) * (i - n + 1)) / (ahead.length || 1) + sign * move * Math.sqrt((i - n + 1) / (ahead.length || 1)))
  const levels = [...(c.call_wall ? [{ value: c.call_wall, label: `Most CE OI ${strike(c.call_wall)}` }] : []), ...(c.put_wall && c.put_wall !== c.call_wall ? [{ value: c.put_wall, label: `Most PE OI ${strike(c.put_wall)}` }] : [])]
  return <Card title={`${c.symbol} and where options expect it to go`} sub={move ? `The shaded range runs to ${weekday(c.expiry)}. The market gives about a two in three chance of ending inside it.` : undefined}
    right={<Seg label="Period" value={span} onChange={setSpan} options={(Object.keys(SPANS) as (keyof typeof SPANS)[]).map(id => ({ id, label: id }))} />}>
    <LineChart label={`${c.symbol} closing price with expected range`} height={310} gutter={132} xs={all.map((_, i) => i)} xTicks={monthTicks(all)}
      series={[{ name: 'close', color: CALL, area: true, values: all.map((_, i) => closes[i] ?? null) }]}
      band={move ? { name: 'expected', color: CALL, lo: edge(-1), hi: edge(1) } : undefined} levels={levels}
      xFormat={i => all[i]} yFormat={v => num(v, 0)} tipFormat={v => num(v)} tipTitle={i => weekday(all[i])} />
  </Card>
}

export function biggestChanges(c: Chain, most: number) {
  return c.rows.flatMap((r: Row) => ([['CE', r.call], ['PE', r.put]] as const).flatMap(([side, v]) => v?.oi_change ? [{ side, strike: r.strike, v }] : []))
    .sort((a, b) => Math.abs(b.v.oi_change!) - Math.abs(a.v.oi_change!)).slice(0, most)
}

export function ChangesTable({ c, most }: { c: Chain; most: number }) {
  const rows = biggestChanges(c, most)
  if (!rows.length) return <p className="empty">Open interest has not changed since {c.oi_change_basis ?? 'the first look'}.</p>
  return <div className="scroll"><table className="plain">
    <thead><tr><th scope="col">Option</th><th scope="col">Price</th><th scope="col">Change</th><th scope="col">Open interest</th><th scope="col">OI change</th><th scope="col">IV</th><th scope="col">Reading</th></tr></thead>
    <tbody>{rows.map(({ side, strike: k, v }) => <tr key={side + k}><th scope="row"><span className="r"><i className="dot" style={{ background: side === 'CE' ? CALL : PUT }} />{strike(k)} {side}</span></th>
      <td>{num(v.price)}</td><td><Move v={v.change} /></td><td>{compact(v.oi)}</td><td>{signedCompact(v.oi_change)}</td><td>{pct(v.iv)}</td><td><Reading v={v.buildup} /></td></tr>)}</tbody>
  </table></div>
}

export function Smile({ c, height = 250 }: { c: Chain; height?: number }) {
  // In-the-money options trade rarely, so their last price is often stale. Each side is drawn only just past the money.
  const near = (v: Chain['rows'][number]['call']) => (v?.iv != null && Math.abs(v.delta ?? 0) <= 0.6 ? v.iv : null)
  // Beyond this the premium is a few paise, so one tick of price moves IV by whole points.
  const rows = c.rows.filter(r => { const d = r.call?.delta ?? (r.put?.delta != null ? r.put.delta + 1 : null); return d != null && d > 0.02 && d < 0.98 })
  if (rows.length < 3) return <p className="empty">There aren’t enough usable prices to draw this.</p>
  return <LineChart label="Implied volatility by strike" height={height} xs={rows.map(r => r.strike)} refs={[spotRef(c)]}
    series={[{ name: 'CE', color: CALL, values: rows.map(r => near(r.call)) }, { name: 'PE', color: PUT, values: rows.map(r => near(r.put)) }]}
    xFormat={strike} yFormat={v => pct(v)} tipFormat={v => pct(v, 2)} tipTitle={v => `Strike ${strike(v)}`} />
}

export default function Overview({ c, h }: { c: Chain; h: Past }) {
  const rows = nearRows(c, 8)
  return <>
    <ChainStats c={c} />
    {h && h.days.length > 20 && <PriceCard c={c} h={h} />}
    <div className="two">
      <Card title="Open interest near the money"><Legend items={SIDES} />
        <GroupedBars label="Open interest near the money" height={250} xs={rows.map(r => r.strike)} refs={[spotRef(c)]} xFormat={strike} yFormat={compact} tipTitle={v => `Strike ${strike(v)}`}
          series={[{ name: 'CE', color: CALL, values: rows.map(r => r.call?.oi ?? null) }, { name: 'PE', color: PUT, values: rows.map(r => r.put?.oi ?? null) }]} /></Card>
      <Card title="Volatility by strike"><Legend items={SIDES} /><Smile c={c} /></Card>
    </div>
    {c.oi_change_basis && <Card title="Biggest changes in open interest" sub={`Since ${c.oi_change_basis}`}><ChangesTable c={c} most={8} /></Card>}
  </>
}
