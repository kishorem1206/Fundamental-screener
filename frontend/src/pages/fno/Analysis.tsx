/** Working out a set of trades: its payoff at a chosen price and day, as a chart, tables, Greeks and past prices. */
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, useSyncExternalStore, type ReactNode } from 'react'
import { again, api, type Chain, type Leg, type Margin, type OptionView, type PastPrices, type Payoff } from './api'
import { pastFrom } from './broker'
import { Legend, LineChart, PROFIT_LOSS, TwoPanels } from './charts'
import { clock, compact, DASH, day, num, pct, rupees, shortDay, signed, signedPct, signedRupees, strike, tone, weekday } from './format'
import { CALL, PUT, spotRef } from './Overview'
import { contractName } from './portfolios'
import { Seg } from './ui'

export interface Tune { ahead: number; shift: number; target: number | null; interval: number | null; charged: boolean; booked: number; ivs: Record<string, number> /* points added to one strike's volatility */ }
const STILL: Tune = { ivs: {}, ahead: 0, shift: 0, target: null, interval: null, charged: true, booked: 0 }
/** A lesson starts before charges, so its formulas give the same figures, and its prices stay as they were. */
const LESSON: Tune = { ...STILL, charged: false }
export interface Work {
  all: Leg[] // with the ones left out
  legs: Leg[]; result: Payoff | null; error: string; tune: Tune; set: (change: Partial<Tune>) => void
  chains: Record<string, Chain>; chainFor: (expiry: string) => Promise<Chain>; gap: number
}
const REFRESH_MS = 15_000

/** How trades are shown and what is drawn on the payoff chart. Kept in this browser, and the same wherever trades are worked out. */
export interface Setup { qty: boolean; manual: boolean; sd: boolean; oi: boolean }
const SETUP = 'fno:builder', heard = new Set<() => void>()
let setup: Setup = { qty: false, manual: true, sd: true, oi: true }
try { setup = { ...setup, ...JSON.parse(localStorage.getItem(SETUP) ?? '{}') } } catch { /* private window */ }
export function useSetup() {
  const now = useSyncExternalStore(f => { heard.add(f); return () => { heard.delete(f) } }, () => setup)
  return [now, (change: Partial<Setup>) => {
    setup = { ...setup, ...change }
    try { localStorage.setItem(SETUP, JSON.stringify(setup)) } catch { /* lasts until the page closes */ }
    heard.forEach(f => f())
  }] as const
}

/** Distance between strikes near the money. */
export function strikeGap(c: Chain) {
  const i = c.rows.findIndex(r => r.strike === c.atm_strike), a = c.rows[i + 1] ?? c.rows[i], b = c.rows[i + 1] ? c.rows[i] : c.rows[i - 1]
  return a && b ? a.strike - b.strike : c.spot * 0.01
}
export const viewOf = (c: Chain | undefined, l: Leg): OptionView | null => { const r = c?.rows.find(x => x.strike === l.strike); return (l.right === 'CE' ? r?.call : l.right === 'PE' ? r?.put : null) ?? null }
export const priceNow = (w: Work, l: Leg): number | null => {
  const c = w.chains[l.expiry]
  if (l.right === 'FUT') return Object.values(w.chains).find(x => x.future?.expiry === l.expiry)?.future?.ltp ?? null
  const v = viewOf(c, l)
  return v?.price ?? v?.ltp ?? null
}

/** Chains of every expiry the legs use. The one on screen is refreshed by the page itself. */
function useChains(chain: Chain | null, symbol: string, legs: Leg[], once: boolean) {
  const [held, setHeld] = useState<{ symbol: string; by: Record<string, Chain> }>({ symbol, by: {} })
  const others = [...new Set(legs.filter(l => l.right !== 'FUT').map(l => l.expiry))].filter(e => e !== chain?.expiry).sort().join()
  const keep = useCallback((c: Chain) => setHeld(h => ({ symbol: c.symbol, by: { ...(h.symbol === c.symbol ? h.by : {}), [c.expiry]: c } })), [])
  useEffect(() => {
    if (!others) return
    const abort = new AbortController()
    let timer = 0
    const load = async () => {
      let live = true, wait = REFRESH_MS
      if (!document.hidden) {
        const got = await Promise.all(others.split(',').map(e => api.chain(symbol, e, abort.signal).catch(() => null)))
        if (abort.signal.aborted) return
        got.forEach(c => c && keep(c))
        live = got.some(c => c?.live)
        wait = again(got.find(c => c?.streaming), REFRESH_MS)
      }
      if (live && !once) timer = window.setTimeout(load, wait)
    }
    load()
    return () => { abort.abort(); clearTimeout(timer) }
  }, [symbol, others, keep, once])
  const chains = useMemo(() => ({ ...(held.symbol === symbol ? held.by : {}), ...(chain && { [chain.expiry]: chain }) }), [held, symbol, chain])
  const latest = useRef(chains)
  latest.current = chains
  const chainFor = useCallback(async (expiry: string) => {
    const c = latest.current[expiry] ?? await api.chain(symbol, expiry, new AbortController().signal)
    keep(c)
    return c
  }, [symbol, keep])
  return { chains, chainFor }
}

type Contract = Pick<Leg, 'right' | 'strike' | 'expiry' | 'iv'>
export const strikeKey = (l: Contract) => `${l.expiry} ${l.strike}`
const ivNow = (chains: Record<string, Chain>, l: Contract) => chains[l.expiry]?.rows.find(r => r.strike === l.strike)?.iv || l.iv || chains[l.expiry]?.atm_iv || null

export function usePayoff(chain: Chain | null, symbol: string, all: Leg[], forwards: Record<string, number>, lesson = false): Work {
  const START = lesson ? LESSON : STILL
  const legs = useMemo(() => all.filter(l => !l.off), [all])
  const [result, setResult] = useState<Payoff | null>(null)
  const [error, setError] = useState('')
  const [held, setHeld] = useState({ symbol, tune: START })
  const tune = held.symbol === symbol && all.length ? held.tune : START
  const set = useCallback((change: Partial<Tune>) => setHeld(h => ({ symbol, tune: { ...(h.symbol === symbol ? h.tune : START), ...change } })), [symbol, START])
  const { chains, chainFor } = useChains(chain, symbol, legs, lesson)
  const gap = chain ? strikeGap(chain) : 0
  const valid = legs.every(l => Number.isInteger(l.lots) && l.lots >= 1 && l.entry >= 0)
  const empty = !all.length
  useEffect(() => { if (empty) setHeld({ symbol, tune: START }) }, [empty, symbol, START])
  useEffect(() => {
    if (!legs.length || !chain) { setResult(null); setError(''); return }
    if (!valid) { setError('Lots must be a whole number of at least 1, and prices cannot be negative.'); return }
    const abort = new AbortController()
    const wait = setTimeout(() => {
      const known = Object.fromEntries(Object.values(chains).map(c => [c.expiry, c.forward]))
      api.payoff({
        symbol: chain.symbol, spot: chain.spot, now: chain.captured_at, atm_iv: chain.atm_iv, forwards: { ...forwards, ...known },
        legs: legs.map(({ id: _, off: __, ...l }) => (l.right === 'FUT' ? l : { ...l, iv: ivNow(chains, l), iv_shift: (tune.ivs[strikeKey(l)] ?? 0) / 100 })),
        days_ahead: tune.ahead, iv_shift: tune.shift / 100, target: tune.target, interval: tune.interval ?? gap, charged: tune.charged, booked: tune.booked,
      }, abort.signal).then(r => { setResult(r); setError('') }).catch(e => { if (!abort.signal.aborted) setError(e.message) })
    }, 100)
    return () => { clearTimeout(wait); abort.abort() }
  }, [legs, chain, chains, forwards, valid, tune, gap])
  return { all, legs, result: legs.length ? result : null, error, tune, set, chains, chainFor, gap }
}

const contracts = (legs: Leg[], withPrice: boolean) => legs.map(l => [l.right, l.strike, l.expiry, l.side, l.lots, l.lot_size, withPrice && l.entry].join()).join('|')

/** Margin from the broker's calculator. Bought options need only their premium, so that works without a login. */
export function useMargin(symbol: string, w: Work, kite: boolean): Margin | string | null {
  const [got, setGot] = useState<{ key: string; m: Margin | string } | null>(null)
  const sold = w.legs.some(l => l.side === 'SELL' || l.right === 'FUT'), ask = w.legs.length > 0 && !w.error && (kite || !sold), key = symbol + contracts(w.legs, !sold)
  const legs = useRef(w.legs)
  legs.current = w.legs
  useEffect(() => {
    if (!ask) return
    const abort = new AbortController()
    const wait = setTimeout(() => api.margin(symbol, legs.current, abort.signal).then(m => setGot({ key, m })).catch(e => { if (!abort.signal.aborted) setGot({ key, m: (e as Error).message }) }), 400)
    return () => { clearTimeout(wait); abort.abort() }
  }, [symbol, key, ask])
  return !ask ? 'Log in to Kite to see it' : got?.key === key ? got.m : null
}
/** What is free to trade with in the Kite account. Asked again whenever the margin is. */
function useFunds(kite: boolean, margin: unknown): number | string | null {
  const [got, setGot] = useState<number | string | null>(null)
  useEffect(() => {
    if (!kite) { setGot('Log in to Kite to see it'); return }
    const abort = new AbortController()
    api.funds(abort.signal).then(f => setGot(f.available)).catch(e => { if (!abort.signal.aborted) setGot((e as Error).message) })
    return () => abort.abort()
  }, [kite, margin])
  return got
}
const funds = (m: Margin | string | null) => (m && typeof m !== 'string' && m.initial > 0 ? m.initial : null)

export function PanelFacts({ c, w, r, margin, kite }: { c: Chain; w: Work; r: Payoff; margin: Margin | string | null; kite: boolean }) {
  const free = useFunds(kite, margin)
  const [turned, setTurned] = useState(false), [when, setWhen] = useState<'target' | 'expiry'>('expiry'), evens = when === 'expiry' ? r.breakevens : r.target_breakevens
  const need = funds(margin), share = (v: number) => need ? <small> ({signedPct(v / need, 0)})</small> : null
  const gain = r.max_profit, loss = r.max_loss == null ? null : Math.min(r.max_loss, 0)
  const ratio = gain == null || loss == null || !loss || gain <= 0 ? null : turned ? -loss / gain : gain / -loss
  const money = (v: number | undefined) => typeof margin === 'string' ? <small>{margin}</small> : margin ? rupees(v) : DASH
  const options = w.legs.filter(l => l.right !== 'FUT').map(l => ({ l, now: priceNow(w, l) })), worth = options.length && options.every(x => x.now != null) ? options.reduce((a, { l, now }) => {
    const n = (l.side === 'BUY' ? 1 : -1) * l.lots * l.lot_size, own = Math.max(0, l.right === 'CE' ? c.spot - l.strike : l.strike - c.spot)
    return { own: a.own + n * own, time: a.time + n * (now! - own) }
  }, { own: 0, time: 0 }) : null
  const toggle = <span className="seg tiny" role="group" aria-label="Break-even on">{(['target', 'expiry'] as const).map(x => <button key={x} aria-pressed={when === x} title={x === 'target' ? `On ${shortDay(r.when)}, the date chosen below` : `On ${shortDay(r.horizon)}`} onClick={() => setWhen(x)}>{x === 'target' ? 'Target' : 'Expiry'}</button>)}</span>
  const rows: [string, ReactNode, string][] = [
    ['Max profit', gain == null ? <span className="up">Unlimited</span> : <span className={gain > 0 ? 'up' : 'dn'}>{signedRupees(gain)}{share(gain)}</span>, 'At the first expiry'],
    ['Max loss', loss == null ? <span className="dn">Unlimited</span> : <span className="dn">{rupees(loss)}{share(loss)}</span>, 'At the first expiry'],
    ['Reward / risk', <>{ratio == null ? 'Not defined' : `${num(ratio)} to 1`} <button className="btn mini" aria-pressed={turned} aria-label="Show risk against reward" title="Show risk against reward instead" onClick={() => setTurned(!turned)}>1/x</button></>, turned ? 'Most you can lose for each rupee you can make' : 'Most you can make for each rupee you can lose'],
    ['Chance of profit', pct(r.prob_profit, 0), 'At expiry, from today’s at-the-money volatility. An estimate, not a forecast.'],
    ['Time value', worth ? rupees(worth.time) : DASH, 'The part of today’s prices above what the options would pay if they ended now. Bought ones plus, sold ones minus.'],
    ['Intrinsic value', worth ? rupees(worth.own) : DASH, 'What the options would pay if they ended now. Bought ones plus, sold ones minus.'],
    ['Break-even', <>{evens.length ? evens.map(b => <span key={b} className="even">{num(b, c.spot < 5000 ? 1 : 0)} <small>({signedPct(b / c.spot - 1)})</small></span>) : <span className="even">None</span>}</>, 'Price where profit turns into loss, on the target date or at expiry'],
    [r.net_premium >= 0 ? 'You pay' : 'You receive', rupees(Math.abs(r.net_premium)), 'Premium for all lots'],
    ['Funds to place it', money(typeof margin === 'object' ? margin?.initial : undefined), 'What the broker blocks while the trades go in, one by one'],
    ['Margin once placed', money(typeof margin === 'object' ? margin?.final : undefined), 'What stays blocked when all trades are in, including the benefit of hedges'],
    ['Margin available', typeof free === 'number' ? <span className={need != null && free < need ? 'dn' : undefined}>{rupees(free)}{need != null && free < need && <small> short by {rupees(need - free)}</small>}</span> : free ? <small>{free}</small> : DASH, 'Free funds in your Kite account now'],
    ['Charges, in and out', rupees(r.entry_charges + r.exit_charges), 'Brokerage, STT, exchange fees, GST and stamp duty'],
  ]
  return <dl className="facts three">{rows.map(([k, v, hint]) => <div key={k} title={hint}><dt>{k}{k === 'Break-even' && toggle}</dt><dd>{v}</dd></div>)}</dl>
}

const moment = (iso: string) => `${weekday(iso)}, ${clock(iso).replace(/:\d\d /, ' ')}`
const upTo = (r: Payoff) => Math.max(0, Math.round((Date.parse(r.horizon + 'T15:30:00+05:30') - Date.parse(r.grid.times[0])) / 864e5))

/** The target price, day and volatility that every tab is worked out at. */
export function Tuner({ c, w, r }: { c: Chain; w: Work; r: Payoff }) {
  const { tune, set, gap } = w, target = tune.target ?? c.spot, left = upTo(r), ahead = Math.min(tune.ahead, left)
  const reach = Math.max(4 * r.sd, 0.05 * c.spot), lo = Math.max(c.spot - reach, gap), hi = c.spot + reach, fine = c.spot < 5000 ? 0.05 : 0.5
  const go = (v: number) => { if (v > 0) set({ target: Math.abs(v - c.spot) < fine / 2 ? null : v }) }
  return <div className="tuner">
    <div><header><span>{c.symbol} target</span><button className="link" disabled={tune.target == null} onClick={() => set({ target: null })}>Reset</button><span className="grow" /><b>{signedPct(target / c.spot - 1)}</b>
      <span className="step"><button aria-label={`Target down ${strike(gap)} points`} onClick={() => go(target - gap)}>−</button><input type="number" aria-label="Target price" step={fine} value={Math.round(target * 100) / 100} onChange={e => go(e.target.valueAsNumber)} /><button aria-label={`Target up ${strike(gap)} points`} onClick={() => go(target + gap)}>+</button></span></header>
      <input type="range" aria-label="Target price slider" min={lo} max={hi} step={fine} value={Math.min(Math.max(target, lo), hi)} onChange={e => go(e.target.valueAsNumber)} /></div>
    <div><header><span>Date, {left - ahead === 0 ? 'on expiry day' : `${left - ahead} ${left - ahead === 1 ? 'day' : 'days'} to expiry`}</span><button className="link" disabled={!ahead} onClick={() => set({ ahead: 0 })}>Reset</button><span className="grow" />
      <span className="step"><button aria-label="A day earlier" disabled={!ahead} onClick={() => set({ ahead: ahead - 1 })}>‹</button><b>{moment(r.when)}</b><button aria-label="A day later" disabled={ahead >= left} onClick={() => set({ ahead: ahead + 1 })}>›</button></span></header>
      <input type="range" aria-label="Date slider" min={0} max={left} value={ahead} disabled={!left} onChange={e => set({ ahead: +e.target.value })} /></div>
    <div><header><span>Change in volatility</span><button className="link" disabled={!tune.shift} onClick={() => set({ shift: 0 })}>Reset</button><span className="grow" /><b>{tune.shift === 0 ? 'None' : `${tune.shift > 0 ? '+' : '−'}${Math.abs(tune.shift)} points`}</b></header>
      <input type="range" aria-label="Change in volatility slider" min={-10} max={20} value={tune.shift} onChange={e => set({ shift: +e.target.value })} /></div>
  </div>
}

const LATER = 'var(--s7)' // the open interest bars use the CE and PE colours
function PayoffChart({ c, w, r, height }: { c: Chain; w: Work; r: Payoff; height: number }) {
  const [near, setNear] = useState(false)
  const reach = Math.max(1.6 * r.sd, 1.5 * w.gap, 1.15 * Math.max(0, ...r.breakevens.map(b => Math.abs(b - c.spot)).filter(d => d < 3 * r.sd)))
  const curve = near ? r.curve.filter(p => Math.abs(p.underlying - c.spot) <= reach) : r.curve, xs = curve.map(p => p.underlying)
  const at = `On ${shortDay(r.when)}`, moved = w.tune.target != null, [look, setLook] = useSetup(), sd = look.sd && r.sd > 0
  const chain = w.chains[r.horizon] ?? c, held = look.oi ? chain.rows.filter(x => (x.call?.oi || x.put?.oi) && x.strike >= xs[0] && x.strike <= xs[xs.length - 1]) : []
  const oiAt = (v: number) => { const x = held.reduce<(typeof held)[number] | null>((a, b) => (!a || Math.abs(b.strike - v) < Math.abs(a.strike - v) ? b : a), null); return x && <span className="mut">OI at {strike(x.strike)}: CE {compact(x.call?.oi ?? 0)}, PE {compact(x.put?.oi ?? 0)}</span> }
  return <>
    <div className="r wrap between"><Legend items={[{ name: `At expiry, ${day(r.horizon)}`, color: PROFIT_LOSS }, { name: at, color: LATER }, ...(held.length ? [{ name: `CE OI, ${shortDay(chain.expiry)}`, color: `color-mix(in srgb, ${CALL} 38%, var(--card))`, box: true }, { name: 'PE OI', color: `color-mix(in srgb, ${PUT} 38%, var(--card))`, box: true }] : [])]} />
      <span className="r"><label className="check"><input type="checkbox" checked={look.sd} onChange={e => setLook({ sd: e.target.checked })} />SD</label><label className="check"><input type="checkbox" checked={look.oi} onChange={e => setLook({ oi: e.target.checked })} />Open interest</label>
      <button className="btn mini" aria-pressed={near} onClick={() => setNear(!near)}>{near ? 'Zoom out' : 'Zoom in'}</button></span></div>
    <LineChart label="Profit or loss by underlying price" height={height} zero xs={xs} shade={sd ? [c.spot - r.sd, c.spot + r.sd] : undefined}
      columns={held.length ? { gap: strikeGap(chain), colors: [CALL, PUT], at: held.map(x => ({ x: x.strike, values: [x.call?.oi ?? 0, x.put?.oi ?? 0] })) } : undefined} tipExtra={i => oiAt(xs[i])}
      marks={sd ? [-2, -1, 1, 2].map(n => ({ value: c.spot + n * r.sd, label: `${n > 0 ? '+' : '−'}${Math.abs(n)} SD` })) : undefined}
      series={[{ name: 'at expiry', color: '', split: true, values: curve.map(p => p.at_expiry) }, { name: `on ${shortDay(r.when)}`, color: LATER, values: curve.map(p => p.scenario) }]}
      refs={[spotRef(c), ...(moved ? [{ value: r.target, label: `Target ${num(r.target, 0)}` }] : []), ...r.breakevens.map(b => ({ value: b, label: `Break-even ${num(b, 0)}` }))]}
      xFormat={strike} yFormat={compact} tipFormat={signedRupees} tipTitle={v => `${c.symbol} at ${num(v, Math.abs(v - c.spot) < 0.005 ? 2 : 0)} (${signedPct(v / c.spot - 1)})`} />
  </>
}

function Projected({ c, w, r, need }: { c: Chain; w: Work; r: Payoff; need: number | null }) {
  const v = r.target_pnl
  return <p className={`projected ${tone(v) ?? ''}`} role="status">{tone(v) ? <>{v > 0 ? 'Profit' : 'Loss'} of <b>{rupees(Math.abs(v))}</b></> : 'No profit or loss'}{need && ` (${signedPct(v / need, 2)})`} with {c.symbol} at {num(r.target, c.spot < 5000 ? 2 : 0)} on {moment(r.when)}{w.tune.charged && ', after charges'}</p>
}

function PayoffTable({ c, w, r, need }: { c: Chain; w: Work; r: Payoff; need: number | null }) {
  const [share, setShare] = useState(false), box = useRef<HTMLDivElement>(null)
  // Keep the row of the target in sight when the table opens or the target moves.
  useLayoutEffect(() => {
    const el = box.current, row = el?.querySelector<HTMLElement>('.here')
    if (el && row && (row.offsetTop < el.scrollTop + 40 || row.offsetTop + 34 > el.scrollTop + el.clientHeight)) el.scrollTop = row.offsetTop - el.clientHeight / 2
  }, [r.table, r.target])
  const show = (v: number) => <span className={tone(v)}>{share && need ? signedPct(v / need) : signedRupees(Math.round(v))}</span>
  return <><div className="r wrap switches"><label className="check">Gap between prices<select className="input" value={w.tune.interval ?? w.gap} onChange={e => w.set({ interval: +e.target.value })}>{[1, 2, 4, 10].map(n => <option key={n} value={n * w.gap}>{strike(n * w.gap)}</option>)}</select></label>
    <label className="check" title={need ? 'As a share of the funds needed' : 'Needs the margin, which comes from Kite'}><input type="checkbox" disabled={!need} checked={share && !!need} onChange={e => setShare(e.target.checked)} />Show %</label></div>
    <div className="scroll short" ref={box}><table className="plain payoff-table"><thead><tr><th scope="col">{c.symbol} at</th><th scope="col">On {weekday(r.when)}</th><th scope="col">At expiry, {weekday(r.horizon)}</th></tr></thead>
      <tbody>{r.table.map(p => <tr key={p.underlying} className={p.underlying === r.target ? 'here' : undefined}><th scope="row"><button className="name" title="Use as the target" onClick={() => w.set({ target: p.underlying })}>{num(p.underlying, p.underlying % 1 ? 2 : 0)}</button> <small>{signedPct(p.underlying / c.spot - 1)}</small></th>
        <td>{show(p.scenario)}</td><td>{show(p.at_expiry)}</td></tr>)}</tbody></table></div></>
}

function Switches({ by, set }: { by: [boolean, boolean]; set: (v: [boolean, boolean]) => void }) {
  return <div className="r wrap switches"><label className="check"><input type="checkbox" checked={by[0]} onChange={e => set([e.target.checked, by[1]])} />Multiply by lot size</label>
    <label className="check"><input type="checkbox" checked={by[1]} onChange={e => set([by[0], e.target.checked])} />Multiply by number of lots</label></div>
}
const sideTag = (l: Leg) => <span className={`tag ${l.side === 'BUY' ? 'buy' : 'sell'}`} title={l.side === 'BUY' ? 'Bought' : 'Sold'}>{l.side === 'BUY' ? 'B' : 'S'}</span>
const legName = (l: Leg) => <span className="r">{sideTag(l)}<span>{l.lots} × {contractName(l)}</span></span>

export function LegTables({ w, r, kind, total, whole = false }: { w: Work; r: Payoff; kind: 'pnl' | 'greeks'; total?: boolean /* only the sums, for a narrow place */; whole?: boolean /* starts with whole lots */ }) {
  const [by, setBy] = useState<[boolean, boolean]>([whole, whole])
  const times = (l: Leg) => (by[0] ? l.lot_size : 1) * (by[1] ? l.lots : 1), sign = (l: Leg) => (l.side === 'BUY' ? 1 : -1)
  // While a changed set of trades is being worked out, the figures still belong to the old one.
  if (r.legs.length !== w.legs.length) return <p className="empty">Working it out…</p>
  const rows = w.legs.map((l, i) => ({ l, v: r.legs[i], now: priceNow(w, l) }))
  const add = (pick: (x: (typeof rows)[number]) => number | null) => rows.some(x => pick(x) == null) ? null : rows.reduce((a, x) => a + pick(x)!, 0)
  if (kind === 'greeks') {
    const cols = [['Delta', 'delta', 2, 'Rupees for a 1-point rise'], ['Theta', 'theta', 1, 'Rupees per day at this moment'], ['Decay', 'decay', 1, 'Rupees over the next whole day if the price and volatility don’t change'], ['Gamma', 'gamma', 4, 'Change in delta for a 1-point rise'], ['Vega', 'vega', 1, 'Rupees if volatility rises 1 point']] as const
    if (total) return <><Switches by={by} set={setBy} /><ul className="levels">{cols.map(([k, f, d, hint]) => <li key={k} title={hint}><span className="grow mut">{k}</span><b>{num(add(x => x.v[f] * times(x.l)), d)}</b></li>)}</ul></>
    return <><Switches by={by} set={setBy} /><div className="scroll"><table className="plain legs-table"><thead><tr><th scope="col">Trade</th>{cols.map(([k, , , hint]) => <th key={k} scope="col" title={hint}>{k}</th>)}</tr></thead>
      <tbody>{rows.map(({ l, v }) => <tr key={l.id}><th scope="row">{legName(l)}</th>{cols.map(([k, f, d]) => <td key={k}>{num(v[f] * times(l), d)}</td>)}</tr>)}</tbody>
      <tfoot><tr><th scope="row">Total</th>{cols.map(([k, f, d]) => <td key={k}><b>{num(add(x => x.v[f] * times(x.l)), d)}</b></td>)}</tr></tfoot></table></div>
      <p className="note">At the target price and day below. A sold option counts with the opposite sign.</p></>
  }
  const gross = add(x => sign(x.l) * (x.v.price - x.l.entry) * x.l.lots * x.l.lot_size)!
  return <><Switches by={by} set={setBy} /><div className="scroll"><table className="plain legs-table"><thead><tr><th scope="col">Trade</th><th scope="col">Target P&L</th><th scope="col" title="What the option should be worth at the target price and day">Target price</th><th scope="col">Entry price</th><th scope="col">Price now</th></tr></thead>
    <tbody>{rows.map(({ l, v, now }) => { const p = sign(l) * (v.price - l.entry) * l.lots * l.lot_size; return <tr key={l.id}><th scope="row">{legName(l)}</th><td className={tone(p)}>{signedRupees(Math.round(p))}</td><td>{num(v.price * times(l))}</td><td>{num(l.entry * times(l))}</td><td>{num(now == null ? null : now * times(l))}</td></tr> })}</tbody>
    <tfoot><tr><th scope="row">Total</th><td className={tone(gross)}><b>{signedRupees(Math.round(gross))}</b></td>{([x => x.v.price, x => x.l.entry, x => x.now] as ((x: (typeof rows)[number]) => number | null)[]).map((pick, i) => <td key={i}><b>{num(add(x => { const p = pick(x); return p == null ? null : sign(x.l) * p * times(x.l) }))}</b></td>)}</tr></tfoot></table></div>
    <p className="note">Before charges{w.tune.booked ? ' and manual P&L' : ''}. In the total, bought trades add to the price and sold trades take away.</p></>
}

function PastChart({ c, w }: { c: Chain; w: Work }) {
  const [got, setGot] = useState<{ key: string; p: PastPrices | string } | null>(null)
  const [turned, setTurned] = useState(false)
  const key = c.symbol + contracts(w.legs, false), legs = useRef(w.legs)
  legs.current = w.legs
  useEffect(() => {
    const abort = new AbortController()
    api.strategyPrices(c.symbol, legs.current, abort.signal).then(p => setGot({ key, p })).catch(e => { if (!abort.signal.aborted) setGot({ key, p: (e as Error).message }) })
    return () => abort.abort()
  }, [c.symbol, key])
  const p = got?.key === key ? got.p : null
  if (!p || typeof p === 'string') return <p className="empty">{p ?? 'Loading past prices…'}</p>
  if (p.points.length < 2) return <p className="empty">These options have not all traded on the same day at least twice yet, so there is nothing to draw.</p>
  const received = p.points[p.points.length - 1].price < 0, flip = received !== turned ? -1 : 1, at = p.points.map(x => x.at), daily = p.every === 'day'
  const starts = at.flatMap((t, i) => !i || t.slice(0, 10) !== at[i - 1].slice(0, 10) ? [{ value: i, label: shortDay(t.slice(0, 10)) }] : [])
  return <><div className="r wrap switches"><label className="check"><input type="checkbox" checked={turned} onChange={e => setTurned(e.target.checked)} />Invert price</label></div>
    <TwoPanels label="Past price of these trades and of the future" titles={at.map(t => (t.length === 10 ? weekday(t) : moment(t)))} ticks={starts}
      top={{ name: `${w.legs.length === 1 ? contractName(w.legs[0]) : 'These trades together'}, ${flip < 0 ? 'as received' : 'as paid'}`, color: 'var(--s1)', values: p.points.map(x => x.price * flip) }}
      bottom={{ name: `${c.symbol} future${p.future ? `, ${shortDay(p.future)}` : ''}`, color: 'var(--neutral)', values: p.points.map(x => x.future) }} />
    <p className="note">{pastFrom(p)} {daily && 'Days when any of these did not trade are left out. '}Per share, with each trade counted once per lot.</p></>
}

/** Volatility strike by strike: one can be changed alone, or all together with the offset. */
export function StrikeIvs({ w }: { w: Work }) {
  const { tune, set } = w, legs = [...new Map(w.legs.filter(l => l.right !== 'FUT').map(l => [strikeKey(l), l])).values()].sort((a, b) => a.expiry.localeCompare(b.expiry) || a.strike - b.strike)
  const step = (label: string, value: number, put: (v: number) => void) => <span className="step"><button aria-label={`Lower ${label}`} onClick={() => put(value - 0.5)}>−</button>
    <input type="number" step={0.1} aria-label={label} value={Math.round(value * 10) / 10} onChange={e => { if (!Number.isNaN(e.target.valueAsNumber)) put(e.target.valueAsNumber) }} /><button aria-label={`Raise ${label}`} onClick={() => put(value + 0.5)}>+</button></span>
  if (!legs.length) return <p className="note">Only options have a volatility.</p>
  const still = !tune.shift && !Object.values(tune.ivs).some(Boolean)
  return <><div className="r wrap switches"><span className="check">Offset for all, in points {step('offset for all strikes', tune.shift, v => set({ shift: Math.min(50, Math.max(-50, Math.round(v * 10) / 10)) }))}</span><button className="link" disabled={still} onClick={() => set({ shift: 0, ivs: {} })}>Reset IVs</button></div>
    <div className="scroll"><table className="plain"><thead><tr><th scope="col">Strike</th><th scope="col">Expiry</th><th scope="col">IV, %</th><th scope="col" title="Against the close before">Chg</th></tr></thead>
      <tbody>{legs.map(l => { const key = strikeKey(l), base = (ivNow(w.chains, l) ?? 0) * 100, own = tune.ivs[key] ?? 0, was = w.chains[l.expiry]?.rows.find(x => x.strike === l.strike)?.iv_change
        return <tr key={key}><th scope="row">{strike(l.strike)}</th><td>{shortDay(l.expiry)}</td><td>{base ? step(`IV of ${strike(l.strike)}, ${shortDay(l.expiry)}`, base + own + tune.shift, v => set({ ivs: { ...tune.ivs, [key]: Math.round((Math.max(v, 0.5) - base - tune.shift) * 1000) / 1000 } })) : DASH}</td>
          <td>{was == null ? DASH : <span className={was >= 0 ? 'up' : 'dn'}>{signed(was * 100, 1)}</span>}</td></tr> })}</tbody></table></div>
    <p className="note">These move every figure on this page except profit or loss at the last expiry.</p></>
}

/** Where the futures should stand on the target day, and how far the price usually gets by expiry. */
export function Ranges({ c, r }: { c: Chain; r: Payoff }) {
  const d = c.spot < 5000 ? 2 : 1
  return <><h3 className="mut">Futures price on {weekday(r.when)}, by expiry</h3>
    <ul className="levels">{r.target_forwards.map(([e, v]) => <li key={e}><span className="grow" title="A weekly expiry has no future of its own. This is the level its options imply.">{shortDay(e)}</span><b>{num(v)}</b></li>)}</ul>
    <h3 className="mut">Standard deviation by {weekday(r.horizon)}</h3>
    {r.sd ? <div className="scroll"><table className="plain"><thead><tr><th scope="col">SD</th><th scope="col">Points</th><th scope="col">Low</th><th scope="col">High</th></tr></thead>
      <tbody>{[1, 2].map(n => <tr key={n}><th scope="row">{n} SD</th><td>{num(n * r.sd, d)} <small>({pct((n * r.sd) / c.spot)})</small></td><td>{num(c.spot - n * r.sd, d)}</td><td>{num(c.spot + n * r.sd, d)}</td></tr>)}</tbody></table></div> : <p className="note">The last expiry is today.</p>}
    <p className="note">If prices spread as the at-the-money volatility says, about 68 in 100 end within 1 SD and 95 in 100 within 2.</p></>
}

export type Tab = 'chart' | 'table' | 'pnl' | 'greeks' | 'past'
const TABS: Record<Tab, string> = { chart: 'Payoff chart', table: 'Payoff table', pnl: 'P&L table', greeks: 'Greeks', past: 'Strategy chart' }

export function Tabs({ c, w, r, margin, height, about }: { c: Chain; w: Work; r: Payoff; margin: Margin | string | null; height: number; about?: (tab: Tab) => ReactNode /* said above the view, for a lesson */ }) {
  const [tab, setTab] = useState<Tab>('chart'), need = funds(margin)
  return <><Seg blue label="Analysis" value={tab} onChange={setTab} options={(Object.keys(TABS) as Tab[]).map(id => ({ id, label: TABS[id] }))} />
    {about && <p className="about">{about(tab)}</p>}
    <div className="tab-body">{tab === 'chart' ? <PayoffChart c={c} w={w} r={r} height={height} /> : tab === 'table' ? <PayoffTable c={c} w={w} r={r} need={need} /> : tab === 'past' ? <PastChart c={c} w={w} /> : <LegTables key={about ? tab : 'legs'} w={w} r={r} kind={tab} whole={!!about && tab === 'greeks'} />}</div>
    {tab !== 'past' && <><Projected c={c} w={w} r={r} need={need} /><Tuner c={c} w={w} r={r} /></>}</>
}

/** Whether charges come off, and profit already taken on the same idea. */
export function Extras({ w }: { w: Work }) {
  const [{ manual }] = useSetup()
  useEffect(() => { if (!manual && w.tune.booked) w.set({ booked: 0 }) }) // nothing hidden may count
  const [adding, setAdding] = useState(w.tune.booked !== 0)
  return <div className="r wrap switches"><label className="check"><input type="checkbox" checked={w.tune.charged} onChange={e => w.set({ charged: e.target.checked })} />Take off charges</label>
    {manual && <label className="check" title="Profit or loss you have already taken on this idea, added to every figure"><input type="checkbox" checked={adding} onChange={e => { setAdding(e.target.checked); if (!e.target.checked) w.set({ booked: 0 }) }} />Add manual P&L</label>}
    {manual && adding && <label className="check">₹<input className="input booked" type="number" aria-label="Manual P&L in rupees, minus for a loss" step={100} value={w.tune.booked || ''} placeholder="0, minus for a loss" onChange={e => w.set({ booked: e.target.valueAsNumber || 0 })} /></label>}</div>
}
