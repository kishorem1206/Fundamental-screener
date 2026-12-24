/** The right-hand column: cards that keep the same reading in view across pages. */
import type { Chain, History, OptionView, Buildup } from './api'
import { Ring } from './charts'
import { compact, num, pct, shortDay, signed, signedPct } from './format'
import { Card, READING } from './ui'

/** Undefined while the past year is loading; null when none is stored. */
export type Past = History | null | undefined

const STANDING = { LOW: 'Low', USUAL: 'Usual', HIGH: 'High' }
export function VolHero({ h }: { h: Past }) {
  const s = h?.standing
  const word = h === undefined ? 'Loading…' : !s ? 'Not enough history' : STANDING[s.place]
  return <Card hero label="Priced-in volatility">
    <div className="r" style={{ gap: 18 }}>
      <Ring share={s?.percentile ?? null}>{s ? num(s.percentile * 100, 0) : '–'}</Ring>
      <div><small>Against the past year</small><h2>{word}</h2>
        <p>{s ? <>30-day volatility is {pct(s.iv)}, higher than on {pct(s.percentile, 0)} of the past year’s days.</> : h === undefined ? 'Reading the past year of closes.' : 'This needs at least 60 trading days of closes.'}</p></div>
    </div>
  </Card>
}

export function VolBars({ h }: { h: Past }) {
  const s = h?.standing
  if (!s) return null
  const rows = [['Priced in now', s.iv], ['Actual, 20 days', s.rv], ['Past year low', s.low], ['Past year high', s.high]] as const
  const top = Math.max(s.high, s.rv ?? 0)
  const gap = s.rv == null ? null : s.iv - s.rv
  return <Card title="Volatility" right={<span className="mut">{shortDay(s.day)}</span>}>
    <ul className="bars">{rows.map(([name, v], i) => <li key={name}><span className="lab">{name}</span>
      <span className="bar"><i style={{ width: `${((v ?? 0) / top) * 100}%`, background: i > 1 ? 'var(--neutral)' : undefined }} /></span><span className="val">{pct(v)}</span></li>)}</ul>
    {gap != null && <p className="note" style={{ marginTop: 8 }}>{Math.abs(gap) < 0.005 ? 'The market is pricing in about the movement it has recently had.'
      : gap > 0 ? `Buyers are paying for ${num(gap * 100, 1)} points more movement than there has been lately.` : `Options price in ${num(-gap * 100, 1)} points less movement than there has been lately.`}</p>}
  </Card>
}

export function Levels({ c }: { c: Chain }) {
  const d = c.spot < 5000 ? 1 : 0
  const move = c.expected_move
  const rows: { name: string; v: number; hint: string; color?: string; now?: boolean }[] = [
    { name: c.live ? 'Price now' : 'Closing price', v: c.spot, hint: '', now: true },
    ...(c.call_wall ? [{ name: 'Most CE OI', v: c.call_wall, color: 'var(--s1)', hint: 'Often watched as resistance' }] : []),
    ...(c.put_wall ? [{ name: 'Most PE OI', v: c.put_wall, color: 'var(--s2)', hint: 'Often watched as support' }] : []),
    ...(c.max_pain ? [{ name: 'Max pain', v: c.max_pain, hint: 'Expiry price at which option buyers together collect the least' }] : []),
    ...(move ? [{ name: 'Expected high', v: c.forward + move, hint: 'About two times in three, the price should end between the expected low and high' },
      { name: 'Expected low', v: c.forward - move, hint: 'About two times in three, the price should end between the expected low and high' }] : []),
  ]
  return <Card title="Key levels" right={<span className="mut">{shortDay(c.expiry)} expiry</span>}>
    <ul className="levels">{rows.sort((a, b) => b.v - a.v).map(r => <li key={r.name} className={r.now ? 'now' : undefined} title={r.hint}>
      <i className="dot" style={{ background: r.now ? 'currentColor' : r.color }} /><span className={r.now ? 'grow' : 'grow mut'}>{r.name}</span>
      <b>{num(r.v, d)}</b><span className="val mut">{r.now ? '' : signedPct(r.v / c.spot - 1)}</span></li>)}</ul>
  </Card>
}

export function Returns({ c, h }: { c: Chain; h: Past }) {
  if (!h || h.days.length < 6) return null
  const last = h.days[h.days.length - 1]
  const past = c.live && last.day < c.captured_at.slice(0, 10) ? h.days : h.days.slice(0, -1)
  const rows = ([['1D', 1], ['1W', 5], ['1M', 21], ['3M', 63], ['6M', 126], ['1Y', past.length]] as const)
    .filter(([, n]) => past.length >= n).map(([name, n]) => ({ name, v: c.spot / past[past.length - n].close - 1 }))
  const top = Math.max(...rows.map(r => Math.abs(r.v)), 0.001)
  return <Card title="Price change" sub={`${c.symbol}, adjusted for splits`}>
    <ul className="moves">{rows.map(r => <li key={r.name}><span>{r.name}</span>
      <span className="mid"><i style={{ width: `${(Math.abs(r.v) / top) * 50}%`, background: r.v < 0 ? 'var(--dn)' : 'var(--up)', ...(r.v < 0 ? { right: '50%' } : { left: '50%' }) }} /></span>
      <span className={`val ${r.v < 0 ? 'dn' : 'up'}`}>{signedPct(r.v)}</span></li>)}</ul>
  </Card>
}

export function Buildups({ c }: { c: Chain }) {
  if (c.oi_change_basis !== 'the previous close') return null
  const side = (pick: 'call' | 'put') => {
    const sums = Object.fromEntries(Object.keys(READING).map(k => [k, 0])) as Record<Buildup, number>
    for (const v of c.rows.map(r => r[pick]).filter((x): x is OptionView => !!x?.buildup)) sums[v.buildup!] += Math.abs(v.oi_change!)
    return sums
  }
  const both = { CE: side('call'), PE: side('put') }
  const top = Math.max(1, ...Object.values(both).flatMap(s => Object.values(s)))
  return <Card title="What traders did" sub="Open interest added or closed since the previous close, in shares">
    {Object.entries(both).map(([name, sums]) => <div key={name}><p className="note" style={{ marginTop: 6 }}>{name}</p>
      <ul className="bars">{(Object.keys(READING) as Buildup[]).map(k => <li key={k} style={{ minHeight: 27 }} title={READING[k].means}><span className="lab">{k}</span>
        <span className="bar"><i style={{ width: `${(sums[k] / top) * 100}%`, background: name === 'CE' ? 'var(--s1)' : 'var(--s2)' }} /></span><span className="val">{compact(sums[k])}</span></li>)}</ul></div>)}
  </Card>
}

export const straddleNote = (h: History) => {
  const won = h.scorecard.filter(x => x.move > x.cost)
  const average = h.scorecard.reduce((a, x) => a + x.move - x.cost, 0) / h.scorecard.length
  return { won: won.length, of: h.scorecard.length, average: signed(average, average < 100 && average > -100 ? 1 : 0) }
}
