/** Option strategies explained one by one, each with an example made from the latest prices. The text is in lessons.ts. */
import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, type Chain, type Leg, type Margin, type Payoff } from './api'
import { PanelFacts, Tabs, useMargin, usePayoff, type Tab } from './Analysis'
import { useWidth } from './charts'
import { clock, DASH, day, exposure, num, rupees, shortDay, signedPct, signedRupees, strike, tone } from './format'
import { atExpiry, holds, LESSONS, netOf, WORDS, type Lesson, type Sum } from './lessons'
import { contractName, type Held } from './portfolios'
import { fromPlan, lower, PLANS, Shape, type Outlook } from './strategies'
import { Card, Confirm, Seg } from './ui'

export const LESSON_IDS = Object.keys(PLANS).filter(id => id in LESSONS)
const GROUP: Record<Outlook, { name: string; when: string; tone: string }> = {
  bullish: { name: 'Bullish', when: 'For when you expect a rise', tone: 'up' }, bearish: { name: 'Bearish', when: 'For when you expect a fall', tone: 'dn' },
  neutral: { name: 'Neutral', when: 'For when you expect little movement', tone: '' }, others: { name: 'Others', when: 'For a big move either way, and other views', tone: '' },
}
const GROUPS = (Object.keys(GROUP) as Outlook[]).filter(k => LESSON_IDS.some(id => PLANS[id].kind === k)) // a group shows once it has a lesson
const daysTo = (d: string) => Math.round((Date.parse(d) - Date.parse(new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' }))) / 86_400_000)
const SOON = 3 // days. An option about to expire teaches little.

interface Snap { key: string; chain: Chain; next: Chain | null }
const priceAt = (r: Payoff, price: number) => {
  const c = r.curve, i = c.findIndex(p => p.underlying >= price)
  if (i <= 0) return c[i === 0 ? 0 : c.length - 1].at_expiry
  const a = c[i - 1], b = c[i]
  return a.at_expiry + ((price - a.underlying) / (b.underlying - a.underlying)) * (b.at_expiry - a.at_expiry)
}
const list = (x: string[]) => (x.length < 2 ? x.join('') : `${x.slice(0, -1).join(', ')} and ${x[x.length - 1]}`)

/** What one share of the trades gains for each point of a deep fall. Not zero means it goes on until the price is zero. */
const inFall = (legs: Leg[]) => legs.reduce((a, l) => a + (l.right === 'CE' ? 0 : (l.right === 'PE' ? 1 : -1) * (l.side === 'BUY' ? 1 : -1) * l.lots), 0)

/** The payoff at expiry with its parts named. */
function Diagram({ r, legs, spot }: { r: Payoff; legs: Leg[]; spot: number }) {
  const [ref, width] = useWidth()
  const options = legs.filter(l => l.right !== 'FUT'), known = [spot, ...options.map(l => l.strike), ...r.breakevens], room = Math.max(0.8 * r.sd, 0.004 * spot)
  const lo = Math.max(Math.min(...known) - room, r.curve[0].underlying), hi = Math.min(Math.max(...known) + room, r.curve[r.curve.length - 1].underlying)
  const curve = [{ x: lo, v: priceAt(r, lo) }, ...r.curve.filter(p => p.underlying > lo && p.underlying < hi).map(p => ({ x: p.underlying, v: p.at_expiry })), ...r.breakevens.filter(b => b > lo && b < hi).map(b => ({ x: b, v: 0 })), { x: hi, v: priceAt(r, hi) }].sort((a, b) => a.x - b.x)
  const TOP = 46, BOTTOM = 222, top = Math.max(...curve.map(p => p.v), 0), low = Math.min(...curve.map(p => p.v), 0)
  const x = (v: number) => 10 + ((v - lo) / (hi - lo)) * (width - 20), y = (v: number) => TOP + ((top - v) / (top - low || 1)) * (BOTTOM - TOP), zero = y(0)
  const evens = r.breakevens.filter(b => b > lo && b < hi), brief = evens.length > 2 || (evens.length === 2 && x(evens[1]) - x(evens[0]) < 250) // no room to write “Break-even” at each
  const part = (up: boolean) => { const run = curve.map(p => (up ? Math.max(p.v, 0) : Math.min(p.v, 0))); return { line: curve.slice(1).map((p, i) => ((curve[i].v + p.v >= 0) === up ? `M${x(curve[i].x)} ${y(curve[i].v)}L${x(p.x)} ${y(p.v)}` : '')).join(''), area: `M${x(lo)} ${zero}${curve.map((p, i) => `L${x(p.x)} ${y(run[i])}`).join('')}L${x(hi)} ${zero}Z` } }
  /** Where the best or worst of the drawn part is: the middle of each flat stretch, or each peak. */
  const middles = (level: number) => { const found: number[] = []; let from = -1; curve.forEach((p, i) => { const on = Math.abs(p.v - level) < (top - low) * 0.004; if (on && from < 0) from = i; if (from >= 0 && (!on || i === curve.length - 1)) { found.push((curve[from].x + curve[on ? i : i - 1].x) / 2); from = -1 } }); return found }
  const label = (text: string, at: number, yy: number, kind: string) => { const w = text.length * 6.7, px = Math.min(Math.max(x(at), 8 + w / 2), width - 8 - w / 2); return <text x={px} y={yy} textAnchor="middle" className={kind}>{text}</text> }
  const strikes = [...new Set(options.map(l => l.strike))].sort((a, b) => a - b), named = (s: number) => options.filter(l => l.strike === s).map(l => `${l.side === 'BUY' ? 'Buy' : 'Sell'} ${l.lots > 1 ? `${l.lots} ` : ''}${l.right}`)
  const close = strikes.some((s, i) => i > 0 && x(s) - x(strikes[i - 1]) < 50) // names side by side would touch, so every second one goes a row lower
  // The line can run on beyond the drawing: without end on the right, and down to a price of zero on the left.
  const down = inFall(legs), falls = [...(down < 0 ? [lo] : []), ...(r.max_loss == null ? [hi] : [])], rises = [...(down > 0 ? [lo] : []), ...(r.max_profit == null ? [hi] : [])]
  /** Said once at each place it is true, and shorter where two would touch. */
  const say = (long: string, short: string, places: number[], yy: number, kind: string) => { const w = long.length * 6.7 + 24, tight = places.length > 1 && (Math.abs(x(places[1]) - x(places[0])) < w || width < 2 * w); return places.map(at => <g key={at}>{label(tight ? short : long, at, yy, kind)}</g>) }
  return <div className="chart diagram" ref={ref}>{width > 0 && <svg width={width} height={close ? 304 : 286} role="img" aria-label="Profit or loss at expiry, with the strikes and break-even named">
    <path d={part(true).area} fill="var(--up)" opacity={0.14} /><path d={part(false).area} fill="var(--dn)" opacity={0.14} />
    <line x1={6} x2={width - 6} y1={zero} y2={zero} className="axis" />
    {strikes.map(s => <line key={s} x1={x(s)} x2={x(s)} y1={Math.min(TOP, zero)} y2={BOTTOM + 18} className="ref" />)}
    <line x1={x(spot)} x2={x(spot)} y1={22} y2={BOTTOM + 18} stroke="var(--blue)" strokeDasharray="1 4" />
    <path d={part(false).line} fill="none" stroke="var(--dn)" strokeWidth={3} strokeLinecap="round" /><path d={part(true).line} fill="none" stroke="var(--up)" strokeWidth={3} strokeLinecap="round" />
    {label(`Price now ${num(spot, 0)}`, spot, 14, 'said')}
    {evens.map((b, i) => { const falling = priceAt(r, b + room / 20) < 0, dot = <circle cx={x(b)} cy={zero} r={5} fill="var(--card)" stroke="var(--text)" strokeWidth={2} />
      // Three or more, or two close together: the figure alone, on the empty side of its circle. The card says what the circles are.
      if (brief) { const down = !falling && i > 0 && x(b) - x(evens[i - 1]) < 130; return <g key={b}>{dot}<text x={x(b) + (falling || down ? 8 : -8)} y={zero + (down ? 18 : -9)} textAnchor={falling || down ? 'start' : 'end'} className="said strong">{num(b, 0)}</text></g> }
      const text = `Break-even ${num(b, 0)}`, long = text.length * 6.8 + 14, flip = x(b) + long > width, below = falling === flip; return <g key={b}>{dot}
      <text x={x(b) + (flip ? -8 : 8)} y={zero + (below ? 18 : -9)} textAnchor={flip ? 'end' : 'start'} className="said strong">{text}</text></g> })}
    {rises.length ? say('Profit keeps growing', 'Keeps growing', rises, y(top) - 8, 'said up') : say(`Most you can make ${rupees(r.max_profit!)}`, `Most ${rupees(r.max_profit!)}`, middles(top), y(top) - 9, 'said up')}
    {falls.length ? say('Loss keeps growing', 'Loss grows', falls, y(low) + 17, 'said dn') : label(`Most you can lose ${rupees(-r.max_loss!)}`, middles(low)[0], y(low) + 17, 'said dn')}
    {strikes.map((s, n) => { const from = BOTTOM + 34 + (close && n % 2 ? 30 : 0); return <g key={s}>{named(s).map((t, i) => <text key={t + i} x={x(s)} y={from + i * 13} textAnchor="middle" className="said">{t}</text>)}<text x={x(s)} y={from + named(s).length * 13} textAnchor="middle" className="said strong">{strike(s)}</text></g> })}
  </svg>}</div>
}

/** What the trades cost in rupees. Minus means you receive it. */
const cost = (legs: Leg[]) => legs.reduce((a, l) => a + (l.right === 'FUT' ? 0 : (l.side === 'BUY' ? 1 : -1) * l.entry * l.lots * l.lot_size), 0)
/** A near and a later chain that make a true calendar: one strike priced in both, and the same lot size. Looks a little further when the nearest two do not. */
async function calendar(id: string, expiries: string[], from: string, fixed: boolean, get: (e: string) => Promise<Chain>): Promise<[Chain, Chain | null]> {
  const at = expiries.indexOf(from)
  for (const near of expiries.slice(at, at + (fixed ? 1 : 3))) for (const far of expiries.slice(expiries.indexOf(near) + 1, expiries.indexOf(near) + 5)) {
    const [a, b] = await Promise.all([get(near), get(far)])
    if (lotOf(a) === lotOf(b) && fromPlan(a, PLANS[id].legs, b)) return [a, b]
  }
  const next = expiries[at + 1]
  return Promise.all([get(from), next ? get(next) : null])
}
const lotOf = (c: Chain) => c.rows.flatMap(r => r.call ?? r.put ?? [])[0]?.lot_size
/** What the example costs, as a sum anyone can follow. */
function InWords({ legs, symbol }: { legs: Leg[]; symbol: string }) {
  const net = netOf(legs), lot = legs[0].lot_size, options = legs.filter(l => l.right !== 'FUT')
  if (!options.length) { const buys = legs[0].side === 'BUY'; return <p>There is no premium. You {buys ? 'buy' : 'sell'} one lot of {lot} at {num(legs[0].entry)}, which is {rupees(legs[0].entry * lot)} worth of {symbol}. Each point it {buys ? 'rises' : 'falls'} is ₹{lot} gained, and each point it {buys ? 'falls' : 'rises'} is ₹{lot} lost. Your broker holds a part of the amount as margin.</p> }
  const said = (side: Leg['side']) => list(options.filter(l => l.side === side).map(l => `${l.lots > 1 ? `${l.lots} × ` : ''}${num(l.entry)}`)), paid = said('BUY'), got = said('SELL')
  if (options.some(l => l.lot_size !== lot)) return <p>{list(options.map(l => `${l.side === 'BUY' ? 'pay' : 'receive'} ${num(l.entry)} × ${l.lot_size}`)).replace(/^./, x => 'You ' + x)}, so in all you <b>{cost(legs) >= 0 ? 'pay' : 'receive'} {rupees(Math.abs(cost(legs)))}</b>. The lot size changes between the two expiries, so these trades do not cover each other fully and the figures differ from the usual ones. Choose a later expiry for a true example.</p>
  const each = paid && got ? <>For each share, you pay {paid} and receive {got}. That leaves {num(Math.abs(net))} {net >= 0 ? 'to pay' : 'to receive'}.</> : <>You {paid ? 'pay' : 'receive'} {paid || got} a share.</>
  return <p>{each} One lot is {lot} shares, so you <b>{net >= 0 ? 'pay' : 'receive'} {num(Math.abs(net))} × {lot} = {rupees(Math.abs(net) * lot)}</b>.</p>
}

/** Profit or loss at a few prices worth knowing: strikes, break-even, no move, and a usual and a large move. */
function Endings({ c, legs, r, gap }: { c: Chain; legs: Leg[]; r: Payoff; gap: number }) {
  const near = legs.filter(l => l.right !== 'FUT' && l.expiry === r.horizon), round = (v: number) => Math.round(v / gap) * gap
  const all: [number, string][] = [...r.breakevens.map(b => [b, 'Break-even'] as [number, string]), ...legs.filter(l => l.right !== 'FUT').map(l => [l.strike, `The strike you ${l.side === 'BUY' ? 'bought' : 'sold'}`] as [number, string]), [c.spot, 'It stays where it is'],
    ...(r.sd ? [[round(c.spot - 2 * r.sd), 'A large fall'], [round(c.spot - r.sd), 'A usual fall'], [round(c.spot + r.sd), 'A usual rise'], [round(c.spot + 2 * r.sd), 'A large rise']] as [number, string][] : [])]
  const rows = all.reduce<{ price: number; says: string[] }[]>((a, [price, says]) => { const held = a.find(x => Math.abs(x.price - price) < 0.005 * gap); if (!held) a.push({ price, says: [says] }); else if (!held.says.includes(says)) held.says.push(says); return a }, []).sort((a, b) => a.price - b.price)
  return <><div className="scroll"><table className="plain endings"><thead><tr><th scope="col">{c.symbol} ends at</th><th scope="col">What happened</th><th scope="col">You make or lose</th>{near.map((l, i) => <th key={i} scope="col">{strike(l.strike)} {l.right} is worth</th>)}</tr></thead>
    <tbody>{rows.map(({ price, says }) => { const v = says.includes('Break-even') ? 0 : priceAt(r, price); return <tr key={price}><th scope="row">{num(price, Math.round(price * 100) % 100 ? 2 : 0)} <small>{signedPct(price / c.spot - 1)}</small></th><td>{says.map((s, i) => (i ? s[0].toLowerCase() + s.slice(1) : s)).join(', ')}</td><td className={tone(v)}><b>{Math.abs(v) < 0.5 ? '₹0' : signedRupees(v)}</b></td>
      {near.map((l, i) => <td key={i}>{num(Math.max(0, l.right === 'CE' ? price - l.strike : l.strike - price))}</td>)}</tr> })}</tbody></table></div>
    <p className="note">For one lot, held until {day(r.horizon)}. A usual move is one that prices stay within about 68 times in 100, going by today’s volatility. A large one is twice that.{legs.length > near.length && near.length > 0 && ' The option of the later expiry is valued at today’s volatility.'}</p></>
}

const said = (s: Sum, lot: number): ReactNode => s.points == null ? 'No limit' : <>{s.how ? `${s.how} = ${num(s.points)}` : `${num(s.points)} a share`}. One lot: <b>{rupees(s.points * lot)}</b>{s.note && `, ${s.note}`}</>
/** Each part of the strategy as a rule, with the rule worked out on the example. */
function Works({ lesson, legs, r, c, margin }: { lesson: Lesson; legs: Leg[]; r: Payoff; c: Chain; margin: Margin | string | null }) {
  const ok = holds(lesson, legs), lot = legs[0].lot_size, options = legs.some(l => l.right !== 'FUT'), paid = cost(legs)
  const money = (v: number | null, none: string) => (v == null ? none : <b>{rupees(Math.abs(v))}</b>)
  const rows: [string, ReactNode, ReactNode][] = [
    ['The trade', <ul className="dots">{lesson.trade.map(t => <li key={t}>{t}</li>)}</ul>, legs.map(l => <span key={l.id} className="line">{l.side === 'BUY' ? 'Buy' : 'Sell'} {l.lots > 1 && `${l.lots} × `}{contractName(l)} at {num(l.entry)}</span>)],
    ['Break-even', lesson.breakeven, ok ? lesson.evens!(legs).map(e => <span key={e.at} className="line">{e.how && `${e.how} = `}<b>{num(e.at)}</b></span>) : r.breakevens.length ? <>About <b>{list(r.breakevens.map(b => num(b, 0)))}</b></> : 'None'],
    ['Max profit', lesson.profit, ok ? said(lesson.most!(legs), lot) : <>About {money(r.max_profit, 'no limit')} on one lot</>],
    ['Max loss', lesson.loss, ok ? said(lesson.least!(legs), lot) : <>About {money(r.max_loss, 'no limit')} on one lot</>],
    ['Premium', lesson.premium, options ? <>{paid >= 0 ? 'Pay' : 'Receive'} <b>{rupees(Math.abs(paid))}</b></> : 'None'],
    ['Margin', lesson.margin, lesson.brief.margin === 'None' ? 'None' : typeof margin === 'string' ? margin : margin ? <b>{rupees(margin.initial)}</b> : DASH],
    ['Effect of time', lesson.time, Math.abs(r.theta) < 0.5 ? 'Almost nothing now' : <>Now about <b className={tone(r.theta)}>{exposure(r.theta)}</b> a day</>],
    ['Effect of volatility', lesson.volatility, Math.abs(r.vega) < 0.5 ? 'Almost nothing now' : <>Now about <b className={tone(r.vega)}>{exposure(r.vega)}</b> for a 1-point rise</>],
    ['On expiry day', c.kind === 'index' ? 'Index options and futures settle in cash. Nothing is delivered.' : 'Stock options that end in the money, and stock futures, settle in shares. You must have the money or the shares, so close the trade before expiry if you do not want that.', day(r.horizon)],
  ]
  return <dl className="works">{rows.map(([name, rule, now]) => <div key={name}><dt>{name}</dt><dd>{rule}</dd><dd className="eg">{now}</dd></div>)}</dl>
}

/** One line above each of the five views on how to read it, with this example's figures. */
function reading(tab: Tab, c: Chain, legs: Leg[], r: Payoff, kind: Outlook): ReactNode {
  const evens = list(r.breakevens.map(b => num(b, 0))), effect = (v: number) => (Math.abs(v) < 0.5 ? 'hardly changes it' : `${v > 0 ? 'gains' : 'loses'} you about ${rupees(Math.abs(v))}`)
  if (tab === 'chart') return <>Read it from left to right. Green is profit and red is loss for each price {c.symbol} could end at on {shortDay(r.horizon)}. {evens && `It crosses zero at ${evens}. `}The thin line is your profit or loss on the day you pick below, before expiry.</>
  if (tab === 'table') { const goal = c.spot + (kind === 'bearish' ? -0.6 : 0.6) * r.sd, row = r.table.filter(p => p.underlying % 1 === 0 && p.underlying !== c.spot).reduce((a, b) => (Math.abs(b.underlying - goal) < Math.abs(a.underlying - goal) ? b : a), r.table[0]), v = row.at_expiry
    return <>The same figures as numbers. If {c.symbol} ends at {num(row.underlying, 0)}, you {v >= 0 ? 'make' : 'lose'} {rupees(Math.abs(v))}. Press a price to use it as the target.</> }
  if (tab === 'pnl') return <>What each trade adds. Entry price is what you dealt at. Target price is what it should be worth at the price and day you pick below. {legs.length > 1 ? 'Move the price slider to see one trade gain while another loses.' : 'Move the price slider to see it change.'}</>
  if (tab === 'greeks') return <>On one lot now: a 1-point rise in {c.symbol} {effect(r.delta)}, one day passing {effect(r.theta)}, and a 1-point rise in volatility {effect(r.vega)}. The table shows what each trade adds.</>
  if (legs.every(l => l.right === 'FUT')) return <>What this future cost on past days. {legs[0].side === 'BUY' ? 'After you buy, you gain when this line rises.' : 'After you sell, you gain when this line falls.'}</>
  return <>What these trades together cost on past days, with the future below. {netOf(legs) >= 0 ? 'After you buy, you gain when this line rises.' : 'You receive this amount, so after you deal you gain when the line falls.'}</>
}

interface Props {
  symbol: string; c: Chain | null; expiries: string[]; kite: boolean; id: string; building: boolean; notice: ReactNode
  onLesson: (id: string) => void; onBuilder: (rows: Held[]) => void; onTest: (id: string) => void
}

function Example({ snap, id, again, busy, why, p, expiry, onExpiry }: { snap: Snap; id: string; why: string; again: () => void; busy: boolean; p: Props; expiry: string; onExpiry: (e: string) => void }) {
  const lesson = LESSONS[id], plan = PLANS[id], c = snap.chain, [asking, setAsking] = useState(false)
  const legs = useMemo<Leg[]>(() => (fromPlan(c, plan.legs, snap.next) ?? []).map((l, i) => ({ ...l, id: i + 1 })), [snap, plan])
  const forwards = useMemo(() => Object.fromEntries([c, snap.next].flatMap(x => (x ? [[x.expiry, x.forward]] : []))), [snap])
  const w = usePayoff(c, c.symbol, legs, forwards, true), r = w.error ? null : w.result, margin = useMargin(c.symbol, w, p.kite)
  const open = () => p.onBuilder(legs.map(l => ({ symbol: c.symbol, right: l.right, strike: l.strike, expiry: l.expiry, lot_size: l.lot_size, qty: (l.side === 'BUY' ? 1 : -1) * l.lots * l.lot_size, avg: l.entry, iv: l.iv })))
  const moved = !!w.tune.ahead || !!w.tune.shift || w.tune.target != null, i = LESSON_IDS.indexOf(id), before = LESSON_IDS[i - 1], after = LESSON_IDS[i + 1]
  const when = c.live ? `Prices at ${clock(c.captured_at)}, ${c.source}` : `Closing prices of ${day(c.captured_at)}`
  return <>
    <div className="pair">
      <Card title="Today’s example" sub={`${when}. ${c.symbol} is at ${num(c.spot)}.${why}`} right={<label className="check">Expiry<select className="input" value={expiry} onChange={e => onExpiry(e.target.value)}>{p.expiries.map(e => <option key={e} value={e}>{shortDay(e)}</option>)}</select></label>}>
        {!legs.length ? <p className="empty">{plan.legs[0][0] === 'FUT' ? `There is no futures price for ${c.symbol} right now.` : `There are not enough priced strikes for this example from ${shortDay(expiry)}. Try another expiry.`}</p> : <>
          <div className="scroll"><table className="plain example"><thead><tr><th scope="col">Trade</th><th scope="col">Quantity</th><th scope="col">Price</th></tr></thead>
            <tbody>{legs.map(l => <tr key={l.id}><th scope="row"><span className="r"><span className={`tag ${l.side === 'BUY' ? 'buy' : 'sell'}`}>{l.side}</span>{c.symbol} {contractName(l)}</span></th><td>{num(l.lots * l.lot_size, 0)}{l.lots > 1 && <small> {l.lots} lots</small>}</td><td>{num(l.entry)}</td></tr>)}</tbody></table></div>
          <div className="words"><InWords legs={legs} symbol={c.symbol} /></div>
          <div className="r wrap"><button className="btn dark" onClick={() => (p.building ? setAsking(true) : open())}>Open in builder</button><button className="btn" disabled={busy} onClick={again}>{busy ? 'Reading prices…' : 'Use the latest prices'}</button>{!plan.untested && <button className="btn" onClick={() => p.onTest(id)}>Test on past prices</button>}</div></>}
      </Card>
      <Card title="The shape of it" sub={r ? `Profit or loss for one lot if you hold until ${shortDay(r.horizon)}${r.breakevens.length > 1 ? '. The circles are the break-evens.' : ''}` : undefined}>{r ? <Diagram r={r} legs={legs} spot={c.spot} /> : <p className="empty">{w.error || (legs.length ? 'Working it out…' : 'Nothing to draw yet.')}</p>}</Card>
    </div>
    {r && <>
      <Card title="Summary" right={<label className="check" title="Brokerage, STT, exchange fees, GST and stamp duty, in and out"><input type="checkbox" checked={w.tune.charged} onChange={e => w.set({ charged: e.target.checked })} />Take off charges</label>}><PanelFacts c={c} w={w} r={r} margin={margin} kite={p.kite} />{(inFall(legs) > 0 ? r.max_profit : inFall(legs) < 0 ? r.max_loss : null) != null && <p className="note">The max {inFall(legs) > 0 ? 'profit' : 'loss'} here would need {c.symbol} to fall to zero, so do not plan with it, or with the reward / risk worked out from it.</p>}</Card>
      <Card title="See it work" sub="Move the price, the day and the volatility under each view" right={moved && <button className="btn" onClick={() => w.set({ ahead: 0, shift: 0, target: null })}>Reset</button>}><Tabs c={c} w={w} r={r} margin={margin} height={330} about={tab => reading(tab, c, legs, r, plan.kind)} /></Card>
      <Card title={`If ${c.symbol} ends at…`}><Endings c={c} legs={legs} r={r} gap={w.gap} /></Card>
      <Card title="How it works" sub="The rule on the left, today’s example on the right, before charges"><Works lesson={lesson} legs={legs} r={r} c={c} margin={margin} /></Card></>}
    <div className="pair">
      <Card title="Good and bad"><h3 className="up">Good</h3><ul className="dots">{lesson.good.map(x => <li key={x}>{x}</li>)}</ul><h3 className="dn">Bad</h3><ul className="dots">{lesson.bad.map(x => <li key={x}>{x}</li>)}</ul></Card>
      <Card title="In short"><ul className="levels">{([['Market view', lesson.brief.view], ['Premium', lesson.brief.premium], ['Max profit', lesson.brief.profit], ['Max loss', lesson.brief.loss], ['Margin', lesson.brief.margin], ['Time', lesson.brief.time], ['Volatility', lesson.brief.volatility]] as const).map(([k, v]) => <li key={k}><span className="grow mut">{k}</span><b>{v}</b></li>)}</ul></Card>
    </div>
    <div className="r between">{before ? <button className="btn" onClick={() => p.onLesson(before)}>‹ {PLANS[before].name}</button> : <span />}{after && <button className="btn" onClick={() => p.onLesson(after)}>{PLANS[after].name} ›</button>}</div>
    {asking && <Confirm title="Replace your trades?" action="Replace" onClose={() => setAsking(false)} onYes={open}>The builder already holds trades in {c.symbol}. Opening this {lower(plan.name)} replaces them.</Confirm>}
  </>
}

export default function Learn(p: Props) {
  const { symbol, c, expiries, id } = p, lesson = LESSONS[id], plan = PLANS[id]
  const [own, setOwn] = useState(''), wanted = own || (expiries.find(e => daysTo(e) >= SOON) ?? expiries.at(-1) ?? '')
  const [snap, setSnap] = useState<Snap | null>(null), [error, setError] = useState(''), [busy, setBusy] = useState(false), [turn, setTurn] = useState(0)
  // Prices are read once for each lesson and then stay still, so nothing changes while you read.
  useEffect(() => {
    if (!wanted) return
    const abort = new AbortController(), asked = new Map<string, Promise<Chain>>()
    const get = (e: string) => { const held = asked.get(e) ?? api.chain(symbol, e, abort.signal); asked.set(e, held); return held }
    setBusy(true)
    const read: Promise<[Chain, Chain | null]> = PLANS[id].legs.some(l => l[4]) ? calendar(id, expiries, wanted, !!own, get) : get(wanted).then(x => [x, null])
    read.then(([chain, next]) => {
      const key = [id, symbol, wanted].join()
      setSnap(s => (s && s.key === key && s.chain.captured_at === chain.captured_at && s.chain.expiry === chain.expiry && s.next?.expiry === next?.expiry ? s : { key, chain, next })); setError('')
    }).catch(e => { if (!abort.signal.aborted) setError((e as Error).message) }).finally(() => { if (!abort.signal.aborted) setBusy(false) })
    return () => abort.abort()
  }, [symbol, wanted, own, expiries, id, turn])
  useEffect(() => { document.querySelector('.fno main')?.scrollTo({ top: 0 }) }, [id])
  const shown = snap?.key === [id, symbol, wanted].join() ? snap : null, expiry = shown?.chain.expiry ?? wanted, ready = !!shown
  useEffect(() => { document.querySelector('.lesson-list [aria-current]')?.scrollIntoView({ block: 'nearest', inline: 'nearest' }) }, [id, ready]) // again once the page has settled
  return <main className="full lessons">
    <Card label="Strategies" className="lesson-list"><Seg blue label="Market view" value={plan.kind} onChange={k => p.onLesson(LESSON_IDS.find(x => PLANS[x].kind === k)!)} options={GROUPS.map(id => ({ id, label: GROUP[id].name }))} /><p className="note">{GROUP[plan.kind].when}</p>
      <ul>{LESSON_IDS.filter(x => PLANS[x].kind === plan.kind).map(x =><li key={x}><button aria-current={x === id ? 'page' : undefined} onClick={() => p.onLesson(x)}><Shape id={x} /><span>{PLANS[x].name}<small>{PLANS[x].view}</small></span></button></li>)}</ul></Card>
    <article className="stack lesson" key={id}>
      {p.notice}
      <Card className="lesson-top"><div className="r wrap"><h2>{plan.name}</h2><span className={`tag ${GROUP[plan.kind].tone}`}>{plan.view}</span><span className="mut">Also called {lesson.also.charAt(0).toLowerCase() + lesson.also.slice(1)}</span></div><p className="lead">{lesson.idea}</p><p className="lead mut"><b>Use it when:</b> {lesson.view.charAt(0).toLowerCase() + lesson.view.slice(1)}</p></Card>
      {error && <div className="notice bad" role="alert"><span>{error}</span><button className="btn" onClick={() => setTurn(turn + 1)}>Try again</button></div>}
      {shown ? <Example key={`${id} ${symbol} ${expiry}`} snap={shown} id={id} again={() => setTurn(turn + 1)} busy={busy} why={expiry === wanted ? '' : ` It starts from ${shortDay(expiry)}, because ${shortDay(wanted)} has no later expiry with the same lot size and a price at the same strike.`} p={p} expiry={expiry} onExpiry={setOwn} /> : !error && <Card><p className="empty">Reading today’s prices…</p></Card>}
      <Card label="Words used here"><details className="glossary"><summary>Words used here</summary><dl>{WORDS.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl></details></Card>
      <p className="note foot">These lessons explain how each strategy works. They are not advice to trade it. This app can’t place orders{c?.live ? '' : ', and the prices above are the last close'}.</p>
    </article>
  </main>
}
