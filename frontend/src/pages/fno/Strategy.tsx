/** The strategy builder: trades and ready-made strategies on the left, what they could make or lose on the right. */
import { useExplain } from '../../insights/useExplain'
import { useEffect, useState, type ReactNode } from 'react'
import AddOrders from './AddOrders'
import { api, type Chain, type Leg, type OpenLeg, type OpenLegs, type Payoff, type Portfolio, type Underlier, type Underlying } from './api'
import { Extras, LegTables, PanelFacts, Ranges, StrikeIvs, Tabs, useMargin, useSetup, type Work, strikeKey } from './Analysis'
import { clock, day, exposure, num, shortDay, signedCompact, signedPct, signedRupees, tone } from './format'
import { icons } from './icons'
import { contractName, editPortfolio, isOpen, makePortfolio, makeStrategy, ordersFromLegs, type Drafts, type Held } from './portfolios'
import { LESSONS } from './lessons'
import { Levels } from './side'
import { fromPlan, lower, PLANS, Shape, type Draft, type Outlook } from './strategies'
import { LegsEditor } from './TradePanel'
import { AskName, Card, Dialog, Seg, useDismiss } from './ui'

function Heat({ c, r }: { c: Chain; r: Payoff }) {
  const top = Math.max(1, ...r.grid.pnl.flat().map(Math.abs))
  const last = r.grid.times.length - 1
  return <Card title="Profit or loss by price and day" sub="At today’s volatility plus your change, in rupees">
    <div className="scroll"><table className="heat">
      <thead><tr><th scope="col">{c.symbol}</th>{r.grid.times.map((t, i) => <th key={t} scope="col">{i === 0 ? 'Now' : i === last ? `Expiry, ${shortDay(t)}` : shortDay(t)}</th>)}</tr></thead>
      <tbody>{r.grid.moves.map((m, i) => <tr key={m} className={m === 0 ? 'zero' : undefined}><th scope="row">{num(c.spot * (1 + m), 0)} <span className="mut">{m === 0 ? '' : signedPct(m)}</span></th>
        {r.grid.pnl[i].map((v, j) => <td key={j} title={signedRupees(v)} style={{ background: `color-mix(in srgb, var(${v >= 0 ? '--up' : '--dn'}) ${Math.round(8 + 42 * Math.sqrt(Math.abs(v) / top))}%, var(--card))` }}>{signedCompact(Math.round(v))}</td>)}</tr>)}</tbody>
    </table></div></Card>
}

function PlainGreeks({ c, r }: { c: Chain; r: Payoff }) {
  const step = c.spot < 5000 ? 10 : 100
  const rows = [[`${c.symbol} rises ${step} points`, r.delta * step], ['One day passes', r.theta], ['Volatility rises 1 point', r.vega]] as const
  return <Card title="What moves it now" sub="Change in the position’s value if only this happens">
    <ul className="levels">{rows.map(([name, v]) => <li key={name}><span className="grow mut">{name}</span><b className={v >= 0 ? 'up' : 'dn'}>{exposure(v)}</b></li>)}
      <li title="How much the first figure changes with each step"><span className="grow mut">Gain per {step} points grows by</span><b>{exposure(r.gamma * step * step)}</b></li></ul>
  </Card>
}

const KINDS: Record<Outlook, string> = { bullish: 'Bullish', bearish: 'Bearish', neutral: 'Neutral', others: 'Others' }
const SAVED = 'Saved strategies' // kept as a portfolio on the Drafts page, so both show the same thing
type From = 'ready' | 'positions' | 'saved' | 'drafts'

const tradesOf = (id: string) => PLANS[id].legs.map(([right, side, m, lots = 1, later]) => `${side === 'BUY' ? 'Buy' : 'Sell'} ${lots > 1 ? `${lots} ` : ''}${right === 'FUT' ? 'the future' : `${right} ${m === 0 ? 'at the money' : `${Math.abs(m) <= 0.25 ? 'just ' : Math.abs(m) <= 0.75 ? '' : Math.abs(m) <= 1.25 ? 'further ' : 'far '}${m > 0 ? 'above' : 'below'}`}`}${later ? ', next expiry' : ''}`).join('; ')
function Learn({ onClose, onLesson }: { onClose: () => void; onLesson: (id: string) => void }) {
  const [kind, setKind] = useState<Outlook>('bullish')
  return <Dialog wide title="Options strategies" onClose={onClose}>
    <Seg blue label="Outlook" value={kind} onChange={setKind} options={(Object.keys(KINDS) as Outlook[]).map(id => ({ id, label: KINDS[id] }))} />
    <ul className="learn">{Object.entries(PLANS).filter(([, p]) => p.kind === kind).map(([id, p]) => <li key={id}><Shape id={id} wide /><div><b>{p.name}</b> <span className="tag">{p.view}</span><p className="mut">{tradesOf(id)}.</p></div>{id in LESSONS && <button className="btn mini" onClick={() => onLesson(id)} aria-label={`Read the lesson on ${lower(p.name)}`}>Read the lesson</button>}</li>)}</ul>
    <p className="note">Green is profit and red is loss at expiry, from low prices on the left to high prices on the right. When the red line runs off the edge, the loss keeps growing.</p></Dialog>
}

/** Strategies kept on the Drafts page, ready to open here. */
function Kept({ portfolios, symbol, onLoad, empty }: { portfolios: Portfolio[]; symbol: string; onLoad: Props['onLoad']; empty: string }) {
  const [busy, setBusy] = useState(''), [problem, setProblem] = useState('')
  const load = async (p: Portfolio, id: string, name: string) => {
    setBusy(id); setProblem('')
    try {
      const v = await api.draftValues(p.id, new AbortController().signal), rows = (v.positions[id] ?? []).filter(isOpen)
      const wanted = rows.some(r => r.symbol === symbol) ? symbol : rows[0]?.symbol
      if (!wanted) throw new Error(`Everything in ${name} is closed or expired.`)
      onLoad(wanted, rows.filter(r => r.symbol === wanted), v.underlyings[wanted])
    } catch (e) { setProblem((e as Error).message) }
    setBusy('')
  }
  const all = portfolios.flatMap(p => p.strategies.filter(s => s.orders.length).map(s => ({ p, s })))
  if (!all.length) return <p className="empty">{empty}</p>
  return <>{problem && <p className="error" role="alert">{problem}</p>}<ul className="levels kept">{all.map(({ p, s }) => <li key={s.id}><span className="grow"><b>{s.name}</b><small className="mut">{[...new Set(s.orders.map(o => o.symbol))].join(', ')}, {s.orders.length} {s.orders.length === 1 ? 'trade' : 'trades'}{p.name !== SAVED && `, in ${p.name}`}</small></span>
    <button className="btn" disabled={!!busy} onClick={() => load(p, s.id, s.name)} aria-label={`Load ${s.name}`}>{busy === s.id ? 'Loading…' : 'Load'}</button></li>)}</ul></>
}

/** Open F&O positions of the Kite account, to load at their average price. Only read, never changed, and not stored. */
function KitePositions({ symbol, kite, onLoad }: { symbol: string; kite: boolean; onLoad: Props['onLoad'] }) {
  const [got, setGot] = useState<OpenLegs | string | null>(null), [off, setOff] = useState<string[]>([]), [again, setAgain] = useState(0)
  useEffect(() => {
    if (!kite) return
    const abort = new AbortController()
    api.openLegs(abort.signal).then(setGot).catch(e => { if (!abort.signal.aborted) setGot((e as Error).message) })
    return () => abort.abort()
  }, [kite, again])
  if (!kite) return <p className="empty">Log in to Kite to see your open positions here.</p>
  if (!got) return <p className="empty">Loading your positions…</p>
  if (typeof got === 'string') return <p className="error" role="alert">{got}</p>
  const key = (p: OpenLeg) => [p.symbol, p.right, p.strike, p.expiry, p.product].join(' '), names = [...new Set(got.rows.map(p => p.symbol))].sort((a, b) => +(b === symbol) - +(a === symbol) || a.localeCompare(b))
  return <>
    <div className="r wrap between ready-bar"><span className="mut">Tick what to load. Entry prices are your average prices.</span><button className="link" onClick={() => { setGot(null); setAgain(again + 1) }}>Refresh</button></div>
    {!names.length && <p className="empty">You have no open F&O positions in the symbols this app covers.</p>}
    {names.map(name => {
      const rows = got.rows.filter(p => p.symbol === name), on = rows.filter(p => !off.includes(key(p)))
      return <section key={name} className="held"><div className="r between"><b>{name}</b><button className="btn" disabled={!on.length} onClick={() => onLoad(name, on.map(p => ({ ...p, qty: p.quantity, avg: p.average, iv: null })), undefined)}>Load {on.length} {on.length === 1 ? 'position' : 'positions'}</button></div>
        <div className="scroll"><table className="plain"><thead><tr><th scope="col">Position</th><th scope="col">Qty</th><th scope="col">Average</th><th scope="col">Last</th><th scope="col">P&L</th></tr></thead>
          <tbody>{rows.map(p => <tr key={key(p)}><th scope="row"><label className="check"><input type="checkbox" checked={!off.includes(key(p))} onChange={() => setOff(off.includes(key(p)) ? off.filter(x => x !== key(p)) : [...off, key(p)])} />
            <span className={`tag ${p.quantity > 0 ? 'buy' : 'sell'}`} title={p.quantity > 0 ? 'Bought' : 'Sold'}>{p.quantity > 0 ? 'B' : 'S'}</span>{contractName(p)}</label></th><td>{num(Math.abs(p.quantity), 0)}</td><td>{num(p.average)}</td><td>{num(p.last)}</td><td className={tone(p.pnl)}>{signedRupees(p.pnl)}</td></tr>)}</tbody></table></div></section>
    })}
    <p className="note">{got.others > 0 && `${got.others} open ${got.others === 1 ? 'position is' : 'positions are'} in contracts this app does not cover. `}Read from Kite when you open this tab. The app cannot change or close a position. Loading replaces the trades above.</p></>
}

function Settings() {
  const [open, setOpen] = useState(false), box = useDismiss(open, () => setOpen(false)), [setup, set] = useSetup()
  return <div className="menu" ref={box}><button className="btn" aria-haspopup="dialog" aria-expanded={open} onClick={() => setOpen(!open)}>{icons.gear}Settings</button>
    {open && <div className="pop builder-pop" role="dialog" aria-label="Strategy settings"><div className="r" role="radiogroup" aria-label="Show size in">{([[false, 'Lots'], [true, 'Qty']] as const).map(([v, name]) => <label key={name} className="check"><input type="radio" name="size-in" checked={setup.qty === v} onChange={() => set({ qty: v })} />{name}</label>)}</div>
      <label className="check"><input type="checkbox" role="switch" checked={setup.manual} onChange={e => set({ manual: e.target.checked })} />Show manual P&L</label></div>}</div>
}

interface Props {
  c: Chain; w: Work; kite: boolean; names: Underlying[]; drafts: Drafts; save: ReactNode; info: ReactNode; onExpiry: (e: string) => void
  onAdd: (l: Draft[], replace: boolean) => void; onChange: (l: Leg[]) => void; onTest: (id: string) => void; onLoad: (symbol: string, rows: Held[], u: Underlier | undefined) => void; onLesson: (id: string) => void
}

let tabs: { kind: Outlook; from: From } = { kind: 'bullish', from: 'ready' } // kept while another expiry or symbol loads

export default function Strategy({ c, w, kite, names, drafts, save, info, onExpiry, onAdd, onChange, onTest, onLoad, onLesson }: Props) {
  const [plan, setPlan] = useState(''), [problem, setProblem] = useState('')
  const [{ kind, from }, setTabs] = useState(tabs), setKind = (k: Outlook) => setTabs(tabs = { ...tabs, kind: k }), setFrom = (f: From) => setTabs(tabs = { ...tabs, from: f })
  const [adding, setAdding] = useState(false), [naming, setNaming] = useState(false), [learn, setLearn] = useState(false), [note, setNote] = useState('')
  useExplain('fno.strategy', w.error || !w.result ? null : { symbol: c.symbol, expiry: c.expiry, days_ahead: w.tune.ahead, iv_shift: w.tune.shift / 100, charged: w.tune.charged, booked: w.tune.booked,
    legs: w.legs.map(l => ({ right: l.right, side: l.side, strike: l.strike, expiry: l.expiry, lots: l.lots, lot_size: l.lot_size, entry: l.entry, iv_shift: (w.tune.ivs[strikeKey(l)] ?? 0) / 100 })) })
  const r = w.error ? null : w.result, all = drafts.doc?.portfolios ?? [], saved = all.filter(p => p.name === SAVED)
  const start = async (id: string) => {
    const { legs, name } = PLANS[id]
    let next: Chain | null = null
    try { if (legs.some(l => l[4])) { const e = c.expiries.find(x => x > c.expiry); next = e ? await w.chainFor(e) : null } } catch { /* reported below, as a strategy that could not be built */ }
    const built = fromPlan(c, legs, next)
    setPlan(built ? id : '')
    setProblem(built ? '' : legs[0][0] === 'FUT' ? `There is no futures price for ${c.symbol} right now.` : `There are not enough priced strikes to build a ${lower(name)} for this expiry.`)
    if (built) onAdd(built, true)
  }
  const keep = (name: string) => {
    const s = makeStrategy(name, ordersFromLegs(c.symbol, w.legs))
    drafts.change(p => (saved[0] ? editPortfolio(saved[0].id, x => ({ ...x, strategies: [...x.strategies, s] }))(p) : [...p, makePortfolio(SAVED, [s])]))
    setNaming(false); setNote(`Saved as ${name}`); setTimeout(() => setNote(''), 3000)
  }
  const margin = useMargin(c.symbol, w, kite), still = !w.tune.ahead && !w.tune.shift && w.tune.target == null && !Object.values(w.tune.ivs).some(Boolean), any = w.all.length > 0
  const same = plan && w.all.length === PLANS[plan].legs.length && w.legs.length === w.all.length ? PLANS[plan].name : undefined
  const shut = (title: string, text: string) => <Card title={title}><p className="mut">{text}</p></Card>
  return <div className="builder">
    <div className="stack">
      <Card title="Your trades" right={<><Settings />{w.legs.length > 0 && drafts.doc && !w.error && <button className="btn" onClick={() => setNaming(true)}><span role="status">{note || 'Save strategy'}</span></button>}{any && save}{any && <button className="btn" onClick={() => setAdding(true)}>Add trades</button>}{info}</>}>
        {any ? <LegsEditor copy c={c} w={w} name={same} onChange={l => { onChange(l); if (!l.length) setPlan('') }} />
          : <div className="start"><p className="mut">No trades added</p><button className="btn dark" onClick={() => setAdding(true)}>Build a new custom strategy</button></div>}
        {w.error && <p className="error" role="alert">{w.error}</p>}
        {r && r.warnings.length > 0 && <ul className="warnings">{r.warnings.map(x => <li key={x} className={x.startsWith('Loss') ? undefined : 'info'}>{x}</li>)}</ul>}
        <div className="booked-row">{any ? <Extras w={w} /> : <span className="mut">Manual P&L can be added once there is a trade.</span>}</div>
      </Card>
      <Card label="Start from">
        <Seg blue label="Start from" value={from} onChange={setFrom} options={[{ id: 'ready', label: 'Ready-made' }, { id: 'positions', label: 'Positions' }, { id: 'saved', label: 'Saved strategies' }, { id: 'drafts', label: 'Draft portfolios' }]} />
        {from === 'ready' ? <>
          <div className="r wrap between ready-bar"><span className="mut">Press a strategy to load it</span><button className="link" onClick={() => setLearn(true)}>Learn options strategies</button></div>
          <div className="r wrap between ready-bar"><Seg label="Outlook" value={kind} onChange={setKind} options={(Object.keys(KINDS) as Outlook[]).map(id => ({ id, label: KINDS[id] }))} />
            <label className="check">Expiry<select className="input" value={c.expiry} onChange={e => onExpiry(e.target.value)}>{c.expiries.map(e => <option key={e} value={e}>{shortDay(e)}</option>)}</select></label></div>
          <div className="plans">{Object.entries(PLANS).filter(([, p]) => p.kind === kind).map(([id, p]) => <button key={id} aria-pressed={plan === id && any} onClick={() => start(id)}><Shape id={id} wide />{p.name}<small className="mut">{p.view}</small></button>)}</div>
          {problem && <p className="error" role="alert" style={{ marginTop: 10 }}>{problem}</p>}
          <p className="note">Strikes are placed around the expected move for {day(c.expiry)}. This replaces the trades above.</p></>
          : from === 'positions' ? <KitePositions symbol={c.symbol} kite={kite} onLoad={onLoad} />
          : from === 'saved' ? <Kept portfolios={saved} symbol={c.symbol} onLoad={onLoad} empty="Nothing saved yet. Build a strategy and press Save strategy." />
            : <Kept portfolios={all.filter(p => p.name !== SAVED)} symbol={c.symbol} onLoad={onLoad} empty="There are no draft portfolios with trades yet. Make one on the Drafts page." />}
      </Card>
      <p className="note foot">{c.live ? `Prices from ${clock(c.captured_at)}, read every ${c.streaming ? 'second' : '5 seconds'}.` : `Closing prices of ${day(c.captured_at)}.`} Entry prices stay as they were when you added the trade until you press Reset prices. All figures are estimates from today’s volatility, before slippage.</p>
    </div>
    <div className="stack">
      {!r ? <>{shut('Summary', w.legs.length ? 'Working it out…' : any ? 'Tick a trade to work it out.' : 'What you can make or lose, the margin and the chance of profit.')}{shut('Charts and graphs', 'Payoff at expiry and before it, a table by price and the strategy’s past prices.')}{shut('Greeks and IVs', 'How time, volatility and the price move each trade.')}</> : <>
        <Card title="Summary" right={plan && !PLANS[plan].untested && <button className="btn" onClick={() => onTest(plan)}>Test {lower(PLANS[plan].name)} on past prices</button>}><PanelFacts c={c} w={w} r={r} margin={margin} kite={kite} /></Card>
        <Card title="Charts and graphs" right={!still && <button className="btn" onClick={() => w.set({ ahead: 0, shift: 0, target: null, ivs: {} })}>Reset what-if</button>}><Tabs c={c} w={w} r={r} margin={margin} height={330} /></Card>
        <Card title="IV of each strike" sub="Try another volatility for one strike or for all"><StrikeIvs w={w} /></Card>
        <Card title="Greeks"><LegTables w={w} r={r} kind="greeks" /></Card>
        <Card title="Futures price and usual range"><Ranges c={c} r={r} /></Card>
        <PlainGreeks c={c} r={r} />
        <Levels c={c} />
        <Heat c={c} r={r} /></>}
    </div>
    {adding && <AddOrders start={c.symbol} names={names.filter(n => n.symbol === c.symbol)} title={`Add trades in ${c.symbol}`} onClose={() => setAdding(false)}
      onAdd={o => { setAdding(false); onAdd(o.map(x => ({ right: x.right, side: x.side, strike: x.strike, expiry: x.expiry, lots: x.lots, lot_size: x.lot_size, entry: x.price, iv: null })), false) }} />}
    {naming && <AskName title="Save strategy" initial={plan ? `${c.symbol} ${lower(PLANS[plan].name)}` : `${c.symbol} ${shortDay(w.legs[0].expiry)}`} action="Save" onSave={keep} onClose={() => setNaming(false)} />}
    {learn && <Learn onClose={() => setLearn(false)} onLesson={onLesson} />}
  </div>
}
