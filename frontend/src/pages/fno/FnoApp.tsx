import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { again, api, type Chain, type ChartLeg, type History, type Leg, type Right, type Row, type Side, type Status, type Underlier, type Underlying } from './api'
import Backtest from './Backtest'
import Calendar, { CALENDAR_TABS, type CalendarTab } from './Calendar'
import { usePayoff } from './Analysis'
import ChainInfo from './ChainInfo'
import ChainTable from './ChainTable'
import { editPortfolio, legsFromPositions, makePortfolio, makeStrategy, ordersFromLegs, useDrafts, type Held } from './portfolios'
import DayBook from './DayBook'
import DraftsPage from './Drafts'
import ExpiryTrades from './ExpiryTrades'
import Flows, { FLOW_TABS, type FlowTab } from './Flows'
import { clock, day, num, shortDay, signed, signedPct } from './format'
import { LoginButton, Notice, savedSince, whyDaily } from './broker'
import { withinDay } from './charttools'
import BrokersPage from './Brokers'
import { AccountMenu } from '../../app/TopBar'
import { useTheme } from '../../app/theme'
import { readParam, writeParams } from '../../app/urlState'
import { WorkspaceSwitch } from '../../daylight/WorkspaceSwitch'
import { ToolIcon } from '../../daylight/icons'
import { Column, ExplainButton } from '../../insights/Explain'
import { useExplain } from '../../insights/useExplain'
import { NotificationsPanel } from '../technical/chart/panels/MarketPanels'
import './styles.css'
import { icons } from './icons'
import IvChart from './IvChart'
import Learn, { LESSON_IDS } from './Learn'
import LiveCharts from './LiveCharts'
import { useDesk, type Place } from './desk'
import MarketAnalysis from './MarketAnalysis'
import OpenInterest, { OI_TABS, type OiTab } from './OpenInterest'
import Overview from './Overview'
import Positions from './Positions'
import Screener from './Screener'
import { Search } from './Search'
import { Levels, Returns, VolBars, VolHero } from './side'
import { draft, type Draft } from './strategies'
import StockData from './StockData'
import Straddles from './Straddles'
import Strategy from './Strategy'
import StudyView from './StudyView'
import Technical from './Technical'
import TradePanel, { type Size } from './TradePanel'
import { Above, AboveSlot, Card, Menu, Seg, useDismiss } from './ui'
import Watchlist from './Watchlist'
import Volatility from './Volatility'
import Wizard from './Wizard'

const PAGES = {
  overview: 'Overview', screener: 'Screener', stockdata: 'Stock data', technical: 'Technical signals', chain: 'Chain', oi: 'Open interest', volatility: 'Volatility', ivchart: 'IV chart', livecharts: 'Live charts', straddles: 'Straddles', strategy: 'Strategy', wizard: 'Strategy wizard', positions: 'Positions', orders: 'Orders', expirytrades: 'Expiry trades', drafts: 'Drafts', flows: 'FII / DII', calendar: 'Calendar', backtest: 'Backtest', study: 'Big moves', watchlist: 'Watchlist', market: 'Market analysis', brokers: 'Broker settings', learn: 'Option strategies',
} as const
type Page = keyof typeof PAGES
const GROUPS: { name: string; pages: Page[] }[] = [
  { name: 'Trade', pages: ['chain', 'wizard', 'strategy', 'expirytrades', 'backtest'] },
  { name: 'Analyse', pages: ['overview', 'market', 'screener', 'stockdata', 'technical', 'oi', 'volatility', 'ivchart', 'livecharts', 'straddles', 'flows', 'calendar', 'study'] },
  { name: 'My desk', pages: ['watchlist', 'positions', 'orders', 'drafts', 'brokers'] },
  { name: 'Learn', pages: ['learn'] },
]
const groupOf = (p: Page) => GROUPS.find(g => g.pages.includes(p))!.name
const NOT_ONE_SYMBOL: Page[] = ['market', 'watchlist', 'screener', 'technical', 'positions', 'orders', 'drafts', 'expirytrades', 'flows', 'calendar', 'brokers'] // these cover the whole market
const OWN_BUTTON: Page[] = ['strategy', 'oi', 'livecharts', 'straddles', 'flows', 'calendar', 'brokers', 'learn'] // drawn by the page itself, or nothing to explain
const REFRESH_MS = 5000, CLOSED_MS = 60_000, STATUS_MS = 60_000
const EXPIRIES_SHOWN = 4
const MAX_LEGS = 20

/** Where the user is, in the address bar as fno (the page), fno_symbol and so on, and kept for the next visit. */
const NAMES = ['fno', 'fno_symbol', 'fno_expiry', 'fno_tab', 'fno_strategy', 'fno_portfolio', 'fno_learn'], PLACE = 'fno:place'
function whereItWas(): (name: string) => string | null {
  if (readParam('fno')) return name => readParam(name)
  try { const kept = new URLSearchParams(localStorage.getItem(PLACE) ?? ''); return name => readParam(name) ?? kept.get(name) } catch { return readParam }
}
/** Trades being built live as long as the app is open, so a look at another side of it does not lose them. */
const kept: { positions: Record<string, Leg[]>; forwards: Record<string, Record<string, number>>; id: number } = { positions: {}, forwards: {}, id: 1 }

export default function FnoApp({ onStock, onAdmin }: { onStock: (symbol: string, to: 'analysis' | 'chart') => void; onAdmin: () => void }) {
  const [start] = useState(() => { const at = whereItWas(); return { page: ((at('fno') ?? '') in PAGES ? at('fno') : 'overview') as Page, symbol: at('fno_symbol') ?? 'NIFTY', expiry: at('fno_expiry'), tab: at('fno_tab') ?? '', strategy: at('fno_strategy'), portfolio: at('fno_portfolio'), lesson: at('fno_learn') ?? '' } })
  const [status, setStatus] = useState<Status | null>(null)
  const [names, setNames] = useState<Underlying[]>([])
  const [page, setPage] = useState<Page>(start.page), [opened, setOpened] = useState(groupOf(start.page)) // one group of the menu at a time
  const [symbol, setSymbol] = useState(start.symbol)
  const [expiries, setExpiries] = useState<string[]>([])
  const [expiry, setExpiry] = useState('')
  const [chain, setChain] = useState<Chain | null>(null)
  const [past, setPast] = useState<{ key: string; h: History | null } | null>(null)
  const [error, setError] = useState('')
  const [positions, setPositions] = useState(kept.positions)
  const [forwards, setForwards] = useState(kept.forwards)
  const [tested, setTested] = useState(start.strategy ?? 'iron_condor')
  const [lesson, setLesson] = useState(LESSON_IDS.includes(start.lesson) ? start.lesson : LESSON_IDS[0])
  const [theme, flip] = useTheme(), [bell, setBell] = useState(false), bellBox = useDismiss(bell, () => setBell(false))
  const [folder, setFolder] = useState(start.portfolio ?? '')
  const [flowTab, setFlowTab] = useState<FlowTab>(start.tab in FLOW_TABS ? (start.tab as FlowTab) : 'summary')
  const [oiTab, setOiTab] = useState<OiTab>(start.tab in OI_TABS ? (start.tab as OiTab) : 'change')
  const [calendarTab, setCalendarTab] = useState<CalendarTab>(start.tab in CALENDAR_TABS ? (start.tab as CalendarTab) : 'economic')
  // Zerodha sends the browser back here with how the login went
  const [login, setLogin] = useState(() => { const how = readParam('broker'); return how ? { ok: how === 'kite_ok', text: how === 'kite_ok' ? 'Logged in to Kite.' : `Kite login: ${readParam('message') ?? 'it did not finish'}.` } : null })
  useEffect(() => writeParams({ broker: null, message: null }), [])
  const drafts = useDrafts(page === 'drafts', folder)
  const desk = useDesk()
  const [panel, setPanel] = useState<Size>('open')
  const [info, setInfo] = useState(false)
  const [above, setAbove] = useState<HTMLElement | null>(null)
  const nextId = useRef(kept.id)
  const wantedExpiry = useRef(start.expiry) // from the link, used once
  useEffect(() => { kept.positions = positions; kept.forwards = forwards; kept.id = nextId.current }, [positions, forwards])

  const fail = (e: Error) => setError(e.message)
  const readStatus = useCallback(() => { if (!document.hidden) api.status().then(setStatus).catch(fail) }, [])
  useEffect(() => { const t = setInterval(readStatus, STATUS_MS); return () => clearInterval(t) }, [readStatus]) // a source can start or stop at any time
  useEffect(() => { const go = (e: Event) => { setInfo(false); setPage((e as CustomEvent<Page>).detail) }; addEventListener('fno-page', go); return () => removeEventListener('fno-page', go) }, [])
  useEffect(() => { readStatus(); api.underlyings().then(setNames).catch(fail) }, [])

  useEffect(() => {
    const abort = new AbortController()
    api.expiries(symbol, abort.signal).then(e => {
      setExpiries(e)
      setExpiry(e.find(x => x === wantedExpiry.current) ?? e[0] ?? '')
      wantedExpiry.current = null
    }).catch(e => { if (!abort.signal.aborted) fail(e) })
    return () => abort.abort()
  }, [symbol])

  useEffect(() => {
    if (!expiry) return
    const abort = new AbortController()
    let timer = 0
    const load = async () => {
      let wait = REFRESH_MS
      if (!document.hidden) {
        try {
          const c = await api.chain(symbol, expiry, abort.signal)
          setChain(c); setError('')
          setForwards(f => ({ ...f, [symbol]: { ...f[symbol], [c.expiry]: c.forward } }))
          wait = c.live ? again(c, REFRESH_MS) : CLOSED_MS // so a page left open goes live by itself in the morning
        } catch (e) {
          if (abort.signal.aborted) return
          fail(e as Error)
        }
      }
      if (!abort.signal.aborted) timer = window.setTimeout(load, wait)
    }
    load()
    // Without a year of closes the pages leave out what depends on it, so this is not an error.
    api.history(symbol, expiry, abort.signal).then(h => setPast({ key: symbol + expiry, h })).catch(() => { if (!abort.signal.aborted) setPast({ key: symbol + expiry, h: null }) })
    return () => { abort.abort(); clearTimeout(timer) }
  }, [symbol, expiry])

  useEffect(() => {
    const at: Record<string, string | null> = { fno: page, fno_symbol: symbol, fno_expiry: expiry || null, fno_strategy: page === 'backtest' ? tested : null, fno_portfolio: page === 'drafts' ? folder : null, fno_learn: page === 'learn' ? lesson : null,
      fno_tab: page === 'flows' ? flowTab : page === 'calendar' ? calendarTab : page === 'oi' ? oiTab : null }
    writeParams(at)
    try { localStorage.setItem(PLACE, new URLSearchParams(NAMES.flatMap(n => at[n] ? [[n, at[n]!]] : [])).toString()) } catch { /* private window */ }
  }, [page, symbol, expiry, tested, folder, lesson, flowTab, calendarTab, oiTab])

  useEffect(() => setOpened(groupOf(page)), [page])
  useEffect(() => { document.querySelector('.nav [aria-current]')?.scrollIntoView({ block: 'nearest', inline: 'nearest' }) }, [page])

  // Clear the old expiry in the same step, so it is never requested for the new symbol.
  const pick = (next: string) => {
    if (next === symbol) return
    setSymbol(next); setExpiries([]); setExpiry(''); setChain(null); setError('')
  }
  const c = chain && chain.symbol === symbol && chain.expiry === expiry ? chain : null
  const h = past?.key === symbol + expiry ? past.h : undefined // undefined while loading
  const legs = useMemo(() => positions[symbol] ?? [], [positions, symbol])
  const setLegs = useCallback((l: Leg[]) => setPositions(p => ({ ...p, [symbol]: l })), [symbol])
  const add = (drafts: Draft[], replace = false) =>
    setLegs([...(replace ? [] : legs), ...drafts.map(d => ({ ...d, id: nextId.current++ }))].slice(0, MAX_LEGS))
  /** Press once to add, again to take out. The other side replaces it. */
  const pickRow = (row: Row, right: Right, side: Side) => {
    const held = legs.find(l => l.right === right && l.strike === row.strike && l.expiry === expiry)
    if (held?.side === side) { setLegs(legs.filter(l => l !== held)); return }
    const d = c && draft(c, row, right, side)
    if (!d) return
    if (held) setLegs(legs.map(l => (l === held ? { ...d, id: l.id, lots: l.lots } : l)))
    else {
      if (!legs.length) setPanel(innerWidth < 1200 ? 'small' : 'open') // where the panel would cover the chain, let more trades be picked first
      add([d])
    }
  }
  const ahead = useMemo(() => forwards[symbol] ?? {}, [forwards, symbol])
  const work = usePayoff(c, symbol, legs, ahead)

  const saveDraft = (portfolio?: string, name = symbol, from = work.legs) => {
    const s = makeStrategy(`${name} ${shortDay(from[0].expiry)}`, ordersFromLegs(name, from))
    const made = portfolio ? null : makePortfolio('My drafts', [s])
    drafts.change(all => (made ? [made, ...all] : editPortfolio(portfolio!, p => ({ ...p, strategies: [...p.strategies, s] }))(all)))
    setFolder(portfolio ?? made!.id)
    setPage('drafts')
  }
  const openInBuilder = (name: string, rows: Held[], u: Underlier | undefined) => {
    const first = rows.map(r => r.expiry).sort()[0]
    if (name === symbol) { if (expiries.includes(first)) setExpiry(first) } else { wantedExpiry.current = first; pick(name) }
    setPositions(p => ({ ...p, [name]: legsFromPositions(rows).slice(0, MAX_LEGS).map(l => ({ ...l, id: nextId.current++ })) }))
    if (u) setForwards(f => ({ ...f, [name]: { ...f[name], ...u.forwards } }))
    setPage('strategy')
  }

  /** Added to what the builder already holds for that name. */
  const addToBuilder = (name: string, rows: Held[]) => {
    if (name !== symbol) { wantedExpiry.current = rows[0].expiry; pick(name) }
    setPositions(p => ({ ...p, [name]: [...(p[name] ?? []), ...legsFromPositions(rows).map(l => ({ ...l, id: nextId.current++ }))].slice(0, MAX_LEGS) }))
    setPage('strategy')
  }

  /** Options chosen on a chart, opened in Strategy at today's prices. */
  const openCharted = async (wanted: ChartLeg[], name = symbol) => {
    try {
      const dates = [...new Set(wanted.map(l => l.expiry))].sort(), signal = new AbortController().signal
      const chains = await Promise.all(dates.map(e => api.chain(name, e, signal)))
      const made = wanted.map(l => { const x = chains[dates.indexOf(l.expiry)], row = x.rows.find(r => r.strike === l.strike), d = row && draft(x, row, l.right, l.lots > 0 ? 'BUY' : 'SELL'); return d && { ...d, lots: Math.abs(l.lots) } })
      if (made.some(d => !d)) throw new Error('One of these options has no price now, so the strategy can’t be opened.')
      setForwards(f => ({ ...f, [name]: { ...f[name], ...Object.fromEntries(chains.map(x => [x.expiry, x.forward])) } }))
      setPositions(p => ({ ...p, [name]: (made as Draft[]).slice(0, MAX_LEGS).map(d => ({ ...d, id: nextId.current++ })) }))
      if (name === symbol) setExpiry(dates[0])
      else { wantedExpiry.current = dates[0]; pick(name) }
      setPage('strategy')
    } catch (e) { fail(e as Error) }
  }

  const indices = names.filter(n => n.kind === 'index')
  const isIndex = names.find(n => n.symbol === symbol)?.kind === 'index' || symbol === 'NIFTY'
  const change = c?.prev_close ? c.spot - c.prev_close : null
  const kite = !!status?.kite.connected, within = withinDay(status, symbol), account = !!status?.kite.account, go = (p: Page) => { setInfo(false); setPage(p) }
  const goTo = (s: string, p: Place) => { pick(s); go(p) }
  const draftMenu = (name?: string, from?: Leg[]) => !drafts.doc ? [] : [...drafts.doc.portfolios.slice(0, 12).map(p => ({ label: `In ${p.name}`, go: () => saveDraft(p.id, name, from) })), { label: 'In a new portfolio', go: () => saveDraft(undefined, name, from) }]
  const save = drafts.doc && !work.error && work.legs.length > 0 && <Menu label="Add to drafts" button="Add to drafts" items={draftMenu()} />
  const infoButton = <><ExplainButton className="btn" /><button className="btn" disabled={!c} onClick={() => setInfo(true)}>Info</button></>
  const chainPage = page === 'overview' ? 'fno.overview' : page === 'chain' ? 'fno.chain' : page === 'stockdata' ? 'fno.stock' : null
  useExplain(chainPage, c && { symbol, expiry: c.expiry })
  const views: Partial<Record<Page, (c: Chain) => { main: ReactNode; side: ReactNode }>> = {
    overview: c => ({ main: <Overview c={c} h={h} />, side: <><VolHero h={h} /><Levels c={c} /><VolBars h={h} /><Returns c={c} h={h} /></> }),
    chain: c => ({ main: <ChainTable chain={c} h={h} legs={legs} onPick={pickRow} onInfo={() => setInfo(true)} onPage={go} />,
      side: legs.length ? <TradePanel key={symbol} c={c} w={work} kite={account} size={panel} onSize={setPanel} onClose={() => setLegs([])} onChange={setLegs} onBuilder={() => setPage('strategy')} save={save} /> : null }),
    stockdata: c => ({ main: <StockData c={c} h={h} desk={desk} onGo={goTo} onScreener={() => go('screener')} onSignals={() => go('technical')} onWizard={() => go('wizard')} />, side: null }),
    volatility: c => ({ main: <Volatility c={c} h={h} />, side: <><VolHero h={h} /><VolBars h={h} /><Returns c={c} h={h} /></> }),
    strategy: c => ({ main: <Strategy key={symbol} c={c} w={work} kite={account} names={names} drafts={drafts} save={save} info={infoButton} onExpiry={setExpiry} onAdd={add} onChange={setLegs} onTest={id => { setTested(id); setPage('backtest') }} onLoad={openInBuilder} onLesson={id => { setLesson(id); setPage('learn') }} />, side: null }),
  }
  const view = views[page], shown = view && c && view(c)
  const usesChain = !!view

  const lone = page === 'chain' && !legs.length // nothing beside the chain until a trade is picked
  return <div className="fno"><div className={['app', page === 'screener' && 'wide', page === 'positions' && 'held-page', page === 'chain' && !lone && `trading ${panel}`].filter(Boolean).join(' ')}>
    <nav className="nav" aria-label="Pages"><span className="logo" aria-hidden>K</span>
      {GROUPS.map(g => <div key={g.name} className="nav-group" role="group" aria-label={g.name}><button className="nav-head" aria-expanded={opened === g.name} onClick={() => setOpened(g.name)}>{g.name}<i aria-hidden>{opened === g.name ? '▾' : '▸'}</i></button>
        {opened === g.name && g.pages.map(p => <button key={p} aria-current={p === page ? 'page' : undefined} onClick={() => setPage(p)}>{icons[p]}{PAGES[p]}</button>)}</div>)}
      <button className="theme" onClick={flip} aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}>{theme === 'dark' ? icons.sun : icons.moon}{theme === 'dark' ? 'Light' : 'Dark'}</button>
    </nav>
    <div className="top"><div className="top-l">
      <div className="pill name"><span className="av" aria-hidden>{symbol[0]}</span><div><h1>{symbol}</h1><small>{isIndex ? 'Index' : 'Stock'} options</small></div></div>
      {c && <><span className="price">{num(c.spot)}</span>
        {change != null && <span className={`chg ${change >= 0 ? 'up' : 'dn'}`}>{signed(change)} ({signedPct(change / c.prev_close!, 2)})</span>}
        <span className={`pill status ${c.live && !error ? 'live' : ''}`}><i aria-hidden />{c.live ? `${error ? 'Paused' : c.captured_at.slice(11, 16) >= '15:30' ? 'Today’s last prices' : 'Live'}, ${c.source}, ${clock(c.captured_at)}` : `Close of ${shortDay(c.captured_at)}`}</span></>}
      </div><WorkspaceSwitch /><div className="top-r">
      <Search hotkey names={names} onPick={s => { pick(s); if (NOT_ONE_SYMBOL.includes(page)) setPage('overview') }} />
      <div className="menu" ref={bellBox}><button className="pill round" aria-label="Notifications" title="Notifications" aria-pressed={bell} onClick={() => setBell(!bell)}><ToolIcon.bell /></button>
        {bell && <div className="pop bell"><NotificationsPanel onClose={() => setBell(false)} /></div>}</div>
      <AccountMenu onAdmin={onAdmin} buttonClassName="dl-pill dl-round dl-account" buttonStyle={{}} /></div>
    </div>
    <div className="bars"><div className="tabs">{login && <button className={`pill ${login.ok ? 'up' : 'dn'}`} role="status" title="Hide" onClick={() => setLogin(null)}>{login.text} ×</button>}{!NOT_ONE_SYMBOL.includes(page) && <>
      <Seg label="Index" value={symbol} onChange={pick} options={[...indices.map(n => ({ id: n.symbol, label: n.symbol })), ...(isIndex ? [] : [{ id: symbol, label: symbol }])]} />
      {usesChain && expiries.length > 0 && <Seg label="Expiry" value={expiry} onChange={setExpiry} options={expiries.slice(0, EXPIRIES_SHOWN).map(id => ({ id, label: shortDay(id) }))}
        more={expiries.slice(EXPIRIES_SHOWN).map(id => ({ id, label: day(id) }))} />}
      <span className="r across">{!isIndex && <><button className="btn" title={`Full analysis of ${symbol}, under Investing`} onClick={() => onStock(symbol, 'analysis')}>Full analysis</button><button className="btn" title={`Chart of ${symbol}, under Trading`} onClick={() => onStock(symbol, 'chart')}>Chart</button></>}{!OWN_BUTTON.includes(page) && <ExplainButton className="btn" />}</span></>}
      {NOT_ONE_SYMBOL.includes(page) && !OWN_BUTTON.includes(page) && <ExplainButton className="btn across" />}</div><div className="above" ref={setAbove} /></div>
    <AboveSlot.Provider value={above}>
    {page === 'backtest' ? <Backtest key={symbol} symbol={symbol} index={isIndex} strategy={tested} onStrategy={setTested} />
      : page === 'wizard' ? <Wizard key={symbol} symbol={symbol} index={isIndex} c={c} expiries={expiries} kite={account} desk={desk} notice={<Notice status={status} chain={c} />} onBuilder={rows => openInBuilder(symbol, rows, undefined)} onCalendar={() => go('calendar')}
          draftMenu={rows => draftMenu(symbol, legsFromPositions(rows).map((l, id) => ({ ...l, id })))} />
      : page === 'learn' ? <Learn key={symbol} symbol={symbol} c={c} expiries={expiries} kite={account} id={lesson} building={legs.length > 0} notice={<Notice status={status} chain={c} />} onLesson={setLesson}
          onBuilder={rows => openInBuilder(symbol, rows, undefined)} onTest={id => { setTested(id); setPage('backtest') }} />
      : page === 'ivchart' ? <IvChart key={symbol} symbol={symbol} index={isIndex} h={h} onOverview={() => setPage('overview')} />
      : page === 'oi' || page === 'livecharts' || page === 'straddles' ? <main className="full charts-page">
        {error && <div className="notice bad" role="alert"><span>{error}</span></div>}
        {status && !within.on && <div className="notice"><span><b>One point a day, from stored closes.</b> {whyDaily(status, symbol)}</span>{status.kite.configured && !account && <LoginButton />}</div>}
        {status && within.on && !kite && <Above><p className="note source">{savedSince(status)}</p></Above>}
        {!status ? <Card><p className="empty">Loading…</p></Card> : page === 'oi' ? <><Above><Seg label="Open interest" value={oiTab} onChange={setOiTab} options={(Object.keys(OI_TABS) as OiTab[]).map(id => ({ id, label: OI_TABS[id] }))} /></Above><OpenInterest key={symbol} tab={oiTab} symbol={symbol} within={within} c={c} h={h} expiries={expiries} info={infoButton} /></>
          : page === 'livecharts' ? <LiveCharts key={symbol} symbol={symbol} within={within} onBuilder={openCharted} onStraddles={() => setPage('straddles')} info={infoButton} />
          : <Straddles key={symbol} symbol={symbol} within={within} onBuilder={openCharted} info={infoButton} />}
        <p className="note foot">Analysis only. This app can’t place orders. Not investment advice.</p>
        {info && c && <ChainInfo c={c} h={h} onClose={() => setInfo(false)} onPage={go} />}</main>
      : page === 'drafts' ? <DraftsPage key={folder} d={drafts} folder={folder} onFolder={setFolder} names={names} symbol={symbol} notice={<Notice status={status} chain={c} />} onBuilder={openInBuilder} onSymbol={s => { pick(s); setPage('overview') }} />
      : page === 'watchlist' ? <Watchlist desk={desk} names={names} symbol={symbol} portfolios={drafts.doc?.portfolios ?? []} onGo={goTo} onBuilder={addToBuilder}
          builder={legs.map(l => ({ symbol, right: l.right, strike: l.strike, expiry: l.expiry, lots: l.side === 'BUY' ? l.lots : -l.lots, lot_size: l.lot_size }))} />
      : page === 'expirytrades' ? <ExpiryTrades kite={kite} account={account} notice={<Notice status={status} chain={c} />} onBuilder={(s, legs) => openCharted(legs, s)} />
      : page === 'flows' ? <Flows tab={flowTab} onTab={setFlowTab} live={!!status?.kite.connected} />
      : page === 'calendar' ? <Calendar tab={calendarTab} onTab={setCalendarTab} live={!!status?.kite.connected} onSymbol={s => { pick(s); setPage('overview') }} />
      : page === 'technical' ? <Technical kite={kite} notice={null} desk={desk} onGo={goTo} onIdeas={s => goTo(s, 'wizard')} />
      : page === 'positions' ? <Positions desk={desk} kite={account} configured={!!status?.kite.configured} onBuilder={openInBuilder} onSymbol={s => goTo(s, 'overview')} draftMenu={(name, rows) => draftMenu(name, legsFromPositions(rows).map((l, id) => ({ ...l, id })))} />
      : page === 'market' ? <MarketAnalysis desk={desk} onFlows={() => go('flows')} />
      : page === 'brokers' ? <BrokersPage status={status} onChange={readStatus} />
      : page === 'orders' ? <DayBook kite={account} configured={!!status?.kite.configured} />
      : page === 'study' ? <StudyView key={symbol} symbol={symbol} index={isIndex} login={!!status?.kite.configured} />
        : page === 'screener' ? <main><Screener desk={desk} onGo={goTo} /></main>
          : <><main className={page === 'strategy' || page === 'stockdata' || (page === 'chain' && (lone || panel !== 'open')) ? 'full' : undefined}>
            {error && <div className="notice bad" role="alert"><span>{error}{c && ` Figures below are from ${clock(c.captured_at)}.`}</span>
              {status?.kite.configured && /log(ged)? in/i.test(error) && <LoginButton />}</div>}
            <Notice status={status} chain={c} />
            {shown?.main ?? <Card><p className="empty">{error ? 'No data to show yet.' : 'Loading the option chain…'}</p></Card>}
            <p className="note foot">Analysis only. This app can’t place orders. Not investment advice.</p>
          </main>{shown?.side && <aside>{shown.side}</aside>}{info && c && <ChainInfo c={c} h={h} onClose={() => setInfo(false)} onPage={go} />}</>}
    {page !== 'oi' && page !== 'brokers' && page !== 'learn' && <Column />}
    </AboveSlot.Provider>
  </div></div>
}
