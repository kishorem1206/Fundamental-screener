import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import type { Chain, Leg, OptionView, Right, Row, Side } from './api'
import { compact, DASH, num, pct, shortDay, signedCompact, strike } from './format'
import { icons } from './icons'
import type { Past } from './side'
import { Card, Move, Pct, Reading, Seg, useDismiss } from './ui'

type View = 'ltp' | 'greeks' | 'activity' | 'all'
const VIEWS: Record<View, string> = { ltp: 'LTP view', greeks: 'Greeks view', activity: 'Activity view', all: 'All columns' }
interface Settings { view: View; each: '10' | '20' | '40' | 'all'; down: boolean; shade: boolean; perLot: boolean; hidden: Partial<Record<View, string[]>> }
const USUAL: Settings = { view: 'ltp', each: '20', down: false, shade: true, perLot: false, hidden: {} }
const saved = (): Settings => { try { return { ...USUAL, ...JSON.parse(localStorage.getItem('fno:chain') ?? '{}') } } catch { return USUAL } }

export function nearRows(chain: Chain, each: number): Row[] {
  const i = chain.rows.findIndex(r => r.strike === chain.atm_strike)
  return chain.rows.slice(Math.max(0, i - each), i + each + 1)
}

/** What an option's price is made of, against the future (forward) or the index or share itself. */
const inside = (right: Right, strike: number, level: number) => Math.max(right === 'CE' ? level - strike : strike - level, 0)
const evenAt = (right: Right, strike: number, price: number) => right === 'CE' ? strike + price : strike - price
const before = (v: OptionView) => v.oi_change == null ? null : v.oi - v.oi_change

interface Cell { v: OptionView; r: Row; right: Right; c: Chain; times: number }
interface Col { title: string; hint: string; show: (x: Cell) => ReactNode; ceOnly?: boolean }
const money = (x: number | null, times: number, d = 2) => num(x == null ? null : x * times, d)
const shares = (n: number, x: Cell, sign = false) => { const v = x.times === 1 ? n : n / x.v.lot_size; return sign ? signedCompact(v) : compact(v) }
const COLS = {
  gamma: { title: 'Gamma', hint: 'How much delta changes when the price moves 1 point', show: x => num(x.v.gamma == null ? null : x.v.gamma * x.times, x.times === 1 ? 4 : 3) },
  vega: { title: 'Vega', hint: 'Rupees gained if volatility rises by 1 point', show: x => money(x.v.vega, x.times) },
  theta: { title: 'Theta', hint: 'Rupees lost each day if nothing else changes', show: x => money(x.v.theta, x.times) },
  delta: { title: 'Delta', hint: 'Rupees gained when the price rises 1 point', show: x => money(x.v.delta, x.times) },
  pcr: { title: 'PCR', hint: 'PE open interest divided by CE open interest at this strike', ceOnly: true, show: x => !x.r.put || !x.v.oi ? DASH : x.r.put.oi / x.v.oi > 99 ? '>99' : num(x.r.put.oi / x.v.oi, 1) },
  chance: { title: 'POP', hint: 'Probability of profit: the chance that a buyer at this price is in profit at expiry, before charges', show: x => pct(x.v.chance, 0) },
  volume: { title: 'Volume', hint: 'Traded today', show: x => shares(x.v.volume, x) },
  oichg: { title: 'OI chg', hint: 'Open interest added or closed', show: x => x.v.oi_change == null ? DASH : shares(x.v.oi_change, x, true) },
  oipct: { title: 'OI chg %', hint: 'Open interest added or closed, against what was open before', show: x => { const b = before(x.v); return b ? <Pct v={x.v.oi_change! / b} d={Math.abs(x.v.oi_change! / b) < 0.1 ? 1 : 0} /> : DASH } },
  oi: { title: 'OI', hint: 'Open interest', show: x => shares(x.v.oi, x) },
  bid: { title: 'Bid', hint: 'Best price a buyer offers now', show: x => money(x.v.bid, x.times) },
  ask: { title: 'Offer', hint: 'Best price a seller asks now', show: x => money(x.v.ask, x.times) },
  intf: { title: 'Int. value F', hint: 'Intrinsic value: how far the strike is in the money against the futures price', show: x => money(inside(x.right, x.r.strike, x.c.forward), x.times) },
  ints: { title: 'Int. value S', hint: 'Intrinsic value against the price of the index or share itself', show: x => money(inside(x.right, x.r.strike, x.c.spot), x.times) },
  time: { title: 'Time value', hint: 'The rest of the price, beyond intrinsic value against the futures price', show: x => x.v.price == null ? DASH : money(x.v.price - inside(x.right, x.r.strike, x.c.forward), x.times) },
  even: { title: 'Break-even', hint: 'Where a buyer at this price breaks even at expiry, and how far that is from now', show: x => { if (x.v.price == null) return DASH; const at = evenAt(x.right, x.r.strike, x.v.price); return <>{num(at, x.c.spot < 5000 ? 1 : 0)} <Pct v={at / x.c.spot - 1} /></> } },
  ltpchg: { title: 'LTP chg', hint: 'Change since the previous close', show: x => <Move v={x.v.ltp_change == null ? null : x.v.ltp_change * x.times} /> },
  read: { title: 'Reading', hint: 'What price and open interest did together since the previous close', show: x => <Reading v={x.v.buildup} /> },
} satisfies Record<string, Col>
type Key = keyof typeof COLS
const SHOWN: Record<View, Key[]> = {
  ltp: ['oipct', 'oi'], greeks: ['gamma', 'vega', 'theta', 'delta', 'oi'], activity: ['read', 'volume', 'oichg', 'oipct', 'oi'],
  all: ['gamma', 'vega', 'theta', 'delta', 'pcr', 'chance', 'volume', 'oichg', 'oipct', 'oi', 'bid', 'ask', 'intf', 'ints', 'time', 'even', 'ltpchg'],
}

function download(c: Chain) {
  const fields = ['symbol', 'ltp', 'price', 'bid', 'ask', 'change', 'iv', 'delta', 'gamma', 'theta', 'vega', 'chance', 'volume', 'oi', 'oi_change', 'buildup'] as const
  const lines = [['strike', 'iv', ...['ce', 'pe'].flatMap(s => fields.map(f => `${s}_${f}`))].join(','),
    ...c.rows.map(r => [r.strike, r.iv ?? '', ...[r.call, r.put].flatMap(v => fields.map(f => v?.[f] ?? ''))].join(','))]
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([lines.join('\n')], { type: 'text/csv' }))
  a.download = `${c.symbol}_${c.expiry}_at_${c.captured_at.slice(0, 16).replace(/[:T]/g, '-')}.csv`
  a.click()
  URL.revokeObjectURL(a.href)
}

const chartLink = (c: Chain) => `https://in.tradingview.com/chart/?symbol=${encodeURIComponent(`${c.symbol === 'SENSEX' ? 'BSE' : 'NSE'}:${c.symbol.replace(/[&-]/g, '_')}`)}`

export default function ChainTable({ chain: c, h, legs, onPick, onInfo, onPage }: {
  chain: Chain; h: Past; legs: Leg[]; onPick: (row: Row, right: Right, side: Side) => void; onInfo: () => void; onPage: (p: 'oi' | 'ivchart') => void
}) {
  const [s, setS] = useState(saved)
  const [setup, setSetup] = useState(false)
  const box = useDismiss(setup, () => setSetup(false)), scroller = useRef<HTMLDivElement>(null)
  const set = (change: Partial<Settings>) => setS(x => ({ ...x, ...change }))
  useEffect(() => { localStorage.setItem('fno:chain', JSON.stringify(s)) }, [s])
  // Start at the money, with the strikes in the middle of the window.
  useLayoutEffect(() => {
    const el = scroller.current!, at = el.querySelector<HTMLElement>('.atm > th')
    el.scrollLeft = at ? at.offsetLeft + at.offsetWidth / 2 - el.clientWidth / 2 : 0
    el.scrollTop = at ? at.parentElement!.offsetTop - el.clientHeight / 2 : 0
  }, [s.view, s.each, s.down, s.hidden, c.symbol, c.expiry])
  // Keep both sides in view when the panel of picked trades takes some of the width.
  useEffect(() => {
    const el = scroller.current!
    let width = el.clientWidth
    const watch = new ResizeObserver(() => {
      const at = el.querySelector<HTMLElement>('.atm > th')
      if (at && el.clientWidth !== width) el.scrollLeft = at.offsetLeft + at.offsetWidth / 2 - el.clientWidth / 2
      width = el.clientWidth
    })
    watch.observe(el)
    return () => watch.disconnect()
  }, [])

  const near = s.each === 'all' ? c.rows : nearRows(c, +s.each), rows = s.down ? [...near].reverse() : near
  const quoted = c.rows.some(r => r.call?.bid || r.put?.bid)
  const possible = SHOWN[s.view].filter(k => (quoted || (k !== 'bid' && k !== 'ask')) && (c.oi_change_basis || !['oichg', 'oipct', 'read'].includes(k)))
  const shown = possible.filter(k => !s.hidden[s.view]?.includes(k)), mirrored = shown.filter(k => !(COLS[k] as Col).ceOnly).reverse()
  const top = Math.max(1, ...rows.flatMap(r => [r.call?.oi ?? 0, r.put?.oi ?? 0])), all = s.view === 'all'

  const cell = (k: Key, r: Row, right: Right) => {
    const v = right === 'CE' ? r.call : r.put, side = right === 'CE' ? 'c' : 'p'
    return <td key={k} className={k === 'oi' ? `oi ${side}` : side}>{k === 'oi' && v && <i style={{ width: `${(v.oi / top) * 62}%` }} />}
      <span>{v ? COLS[k].show({ v, r, right, c, times: s.perLot ? v.lot_size : 1 }) : DASH}</span></td>
  }
  const last = (v: OptionView | null, side: 'c' | 'p') => <td className={`${side} ltp`}>
    {v?.stale && <span className="old" role="img" aria-label="Old price" title={`The last trade was more than five minutes ago.${v.price != null ? ` The middle of bid and offer is ${num(v.price)}.` : ' There is no usable quote now.'}`}>{icons.old}</span>}
    <b>{money(v?.ltp ?? null, s.perLot && v ? v.lot_size : 1)}</b>{all && v?.ltp && v.ltp_change != null && <small><Pct v={v.ltp_change / (v.ltp - v.ltp_change)} d={0} /></small>}</td>
  const trade = (r: Row, right: Right) => {
    const v = right === 'CE' ? r.call : r.put, name = `${strike(r.strike)} ${right}`
    const held = legs.find(l => l.right === right && l.strike === r.strike && l.expiry === c.expiry)
    return <td className={`add ${right === 'CE' ? 'c' : 'p'}`}>{(['BUY', 'SELL'] as const).map(side => <button key={side} className={`bs ${side === 'BUY' ? 'buy' : 'sell'}`} disabled={v?.price == null && held?.side !== side} aria-pressed={held?.side === side}
      onClick={() => onPick(r, right, side)} aria-label={`${side === 'BUY' ? 'Buy' : 'Sell'} ${name}`} title={held?.side === side ? `Take ${name} out` : `${side === 'BUY' ? 'Buy' : 'Sell'} ${name} in your analysis. Nothing is sent to your broker.`}>{side === 'BUY' ? 'B' : 'S'}</button>)}</td>
  }
  const head = (k: Key, side?: 'p') => <th key={k} scope="col" title={COLS[k].hint} className={side}>{COLS[k].title}{k === 'oi' && <i className={`key ${side ?? 'c'}`} />}</th>
  const wide = shown.length + 2, standing = h?.standing

  return <Card className="chain-card" title="Option chain" sub="Press B or S to add a trade and see its payoff. Press again to take it out. Nothing is sent to your broker."
    right={<button className="btn" onClick={() => download(c)}>Download CSV</button>}>
    <div className="chain-bar">
      {c.future && <span title="The future that expires with this chain, or the nearest after it"><small>Future {shortDay(c.future.expiry)}</small><b>{num(c.future.ltp)}</b></span>}
      {c.vix != null && <span><small>India VIX</small><b>{num(c.vix)} {c.vix_prev != null && <Move v={c.vix - c.vix_prev} />}</b></span>}
      {standing && <span title="Share of the past year’s days with a lower 30-day IV"><small>IV percentile</small><b>{num(standing.percentile * 100, 0)}</b></span>}
      <span title="Volatility priced into the strike nearest the market, and its change since the previous close"><small>ATM IV</small><b>{pct(c.atm_iv)} {c.atm_iv_change != null && <Move v={c.atm_iv_change * 100} d={1} />}</b></span>
      <label className="check"><input type="checkbox" checked={s.perLot} onChange={e => set({ perLot: e.target.checked })} />Per lot</label>
      <button className="btn" onClick={onInfo}>{c.symbol} info</button>
    </div>
    <div className="scroll chain-box" ref={scroller}><table className={`chain v-${s.view}${s.shade ? '' : ' flat'}`}>
      <thead>
        <tr><th colSpan={wide} scope="colgroup">CE</th><th colSpan={2} /><th colSpan={mirrored.length + 2} scope="colgroup">PE</th></tr>
        <tr>{shown.map(k => head(k))}<th scope="col" title="Last traded price">{all ? 'LTP (chg %)' : 'LTP'}</th><th><span className="sr">Buy or sell CE</span></th>
          <th scope="col" className="k"><button className="sort" onClick={() => set({ down: !s.down })} title="Turn the order of strikes around">Strike {s.down ? '↑' : '↓'}</button></th><th scope="col" className="mid" title="Implied volatility of the strike, from its out-of-the-money side">{all ? 'IV (chg)' : 'IV'}</th>
          <th><span className="sr">Buy or sell PE</span></th><th scope="col" className="p" title="Last traded price">{all ? 'LTP (chg %)' : 'LTP'}</th>{mirrored.map(k => head(k, 'p'))}</tr>
      </thead>
      <tbody>{rows.map(r => <tr key={r.strike} className={[r.strike === c.atm_strike && 'atm', r.strike < c.forward ? 'itm-call' : 'itm-put'].filter(Boolean).join(' ')}>
        {shown.map(k => cell(k, r, 'CE'))}{last(r.call, 'c')}{trade(r, 'CE')}
        <th scope="row">{strike(r.strike)}</th><td className="mid">{num(r.iv == null ? null : r.iv * 100, 1)}{all && r.iv_change != null && <small> <Move v={r.iv_change * 100} d={1} /></small>}</td>
        {trade(r, 'PE')}{last(r.put, 'p')}{mirrored.map(k => cell(k, r, 'PE'))}
      </tr>)}</tbody>
    </table></div>
    <div className="chain-foot">
      <Seg blue label="View" value={s.view} onChange={view => set({ view })} options={(Object.keys(VIEWS) as View[]).map(id => ({ id, label: VIEWS[id] }))} />
      <div className="r wrap"><span className="mut">Open with</span>
        <button className="btn" onClick={() => onPage('oi')}>{icons.oi}OI</button><button className="btn" onClick={() => onPage('ivchart')}>{icons.volatility}IV</button>
        <a className="btn" href={chartLink(c)} target="_blank" rel="noreferrer" title={`${c.symbol} on TradingView, in a new tab`}>{icons.chart}Live chart ↗</a>
        <div className="menu" ref={box}><button className="btn" aria-haspopup="dialog" aria-expanded={setup} onClick={() => setSetup(!setup)}>{icons.gear}Settings</button>
          {setup && <div className="pop chain-setup" role="dialog" aria-label="Option chain settings">
            <h3>Strikes on each side</h3><Seg label="Strikes on each side" value={s.each} onChange={each => set({ each })} options={(['10', '20', '40', 'all'] as const).map(id => ({ id, label: id === 'all' ? 'All' : id }))} />
            <label className="check"><input type="checkbox" checked={s.shade} onChange={e => set({ shade: e.target.checked })} />Shade strikes in the money</label>
            <label className="check"><input type="checkbox" checked={s.down} onChange={e => set({ down: e.target.checked })} />Highest strike first</label>
            <h3>Columns in {VIEWS[s.view]}</h3>
            <div className="col-list">{possible.map(k => <label key={k} className="check"><input type="checkbox" checked={shown.includes(k)} onChange={e => set({ hidden: { ...s.hidden, [s.view]: e.target.checked ? s.hidden[s.view]?.filter(x => x !== k) : [...(s.hidden[s.view] ?? []), k] } })} />{COLS[k].title}</label>)}</div>
            <button className="btn" onClick={() => setS({ ...USUAL, view: s.view })}>Back to usual</button></div>}</div></div>
    </div>
    <p className="note" style={{ marginTop: 10 }}>{s.perLot ? 'Prices and Greeks are for one lot, and open interest and volume are in lots.' : 'Prices and Greeks are per share, and open interest and volume are in shares.'} The dark strike is at the money. A dash means there is no usable price, so nothing is estimated.
      {c.oi_change_basis && ` OI change is since ${c.oi_change_basis}.`}{!quoted && ' Closing prices have no bid or offer, so those columns are left out.'}</p>
  </Card>
}
