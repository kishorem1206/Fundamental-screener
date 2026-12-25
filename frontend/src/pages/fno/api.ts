export type Right = 'CE' | 'PE'
export type LegRight = Right | 'FUT'
export type Side = 'BUY' | 'SELL'

export type Buildup = 'Long build-up' | 'Short build-up' | 'Short covering' | 'Long unwinding'

export interface OptionView {
  symbol: string; lot_size: number; ltp: number | null; bid: number | null; ask: number | null
  volume: number; oi: number; price: number | null; price_basis: 'mid' | 'last' | 'close' | 'none'
  iv: number | null; change: number | null; oi_change: number | null; buildup: Buildup | null; spread_pct: number | null
  delta: number | null; gamma: number | null; theta: number | null; vega: number | null
  ltp_change: number | null; stale: boolean; chance: number | null
}
export interface Row { strike: number; call: OptionView | null; put: OptionView | null; iv: number | null; iv_change: number | null }
export interface Chain {
  symbol: string; kind: 'index' | 'stock'; source: string; live: boolean; captured_at: string; notes: string[]
  streaming?: boolean // pushed by Kite as prices change
  expiry: string; expiries: string[]; spot: number; prev_close: number | null; today: [open: number, high: number, low: number] | null
  vix_prev: number | null; atm_iv_change: number | null
  future: { symbol: string; ltp: number; expiry: string } | null; vix: number | null
  forward: number; forward_basis: string; days: number; atm_strike: number; atm_iv: number | null
  straddle: number | null; expected_move: number | null; pcr_oi: number | null; pcr_volume: number | null
  max_pain: number | null; call_oi: number; put_oi: number; call_wall: number | null; put_wall: number | null
  oi_change_basis: string | null; rows: Row[]
}
export interface Leg {
  id: number; right: LegRight; side: Side; strike: number; expiry: string; lots: number; lot_size: number
  entry: number; iv: number | null; iv_shift?: number
  off?: boolean // kept in the list but left out of every figure
}
export interface Payoff {
  curve: { underlying: number; at_expiry: number; scenario: number }[]
  grid: { moves: number[]; times: string[]; pnl: number[][] }
  horizon: string; net_premium: number; entry_charges: number; exit_charges: number
  max_profit: number | null; max_loss: number | null; breakevens: number[]; prob_profit: number | null
  delta: number; gamma: number; theta: number; vega: number; warnings: string[]
  sd: number; when: string; target: number; target_pnl: number; target_expiry_pnl: number
  legs: LegValue[]; table: Payoff['curve']
  target_breakevens: number[]; target_forwards: [string, number][]
}
/** One leg at the target price and day. Per share, with a sold leg's Greeks and decay as minus. */
export interface LegValue { price: number; delta: number; gamma: number; theta: number; vega: number; decay: number }
export interface Margin { final: number; initial: number; source: string | null }
/** `every`: day, saved (closes, then every 15 minutes from saved ones) or 15 minutes. */
export interface PastPrices { every: string; future: string | null; points: { at: string; price: number; future: number | null }[] }
export interface CandlePattern { day: string; name: string; side: number; means: string; times: number; rose: number | null }
export interface SymbolInfo {
  day: string; lot: number | null; future_oi: number | null; future_oi_before: number | null; future_oi_moves: number[]
  patterns: { after: number; sessions: number; since: string | null; usual: number | null; found: CandlePattern[] }
}
type Points = (number | null)[]
/** A set of options over time, per share. `before` is what the same options closed at the session before. */
export interface StrategyLine { price: Points; before: Points; vwap: Points; strike: Points; volume: Points; ce_oi: Points; pe_oi: Points; legs: Points[] }
export interface ChartLeg { right: Right; strike: number; expiry: string; lots: number } // sold ones have minus lots
export type Every = '1m' | '5m' | '15m' | '30m' | '1h' | '1d'
/** Open interest of every strike at two moments. No start means the close of the session before. */
export interface StrikesAt {
  start: string | null; end: string; strikes: number[]; unlisted: string[]; expiries: string[]; spot: [number | null, number | null]
  was: { ce: number[]; pe: number[] }; now: { ce: number[]; pe: number[] }
}
export type Roll = 'week' | 'next_week' | 'month' | 'next_month'
export type Kind = 'Long buildup' | 'Short covering' | 'Short buildup' | 'Long unwinding' | 'No change'
/** Open interest day by day of whatever was the current or next week or month on that day. Before `since` only all futures together are stored. */
export interface Rolling {
  ce: Points; pe: Points; pcr: Points; futures: Points; futures_change: Points; kinds: (Kind | null)[]; since: string | null; weekly: boolean
}
/** Figures left out are still being fetched. Every list has one value per moment in `at`. */
export interface TimeCharts {
  symbol: string; every: Every; live: boolean; at: string[]; spot: Points; spot_before: Points; nearest: (string | null)[]
  atm: number | null; expiries: string[]; futures_listed: string[]
  strategies?: (StrategyLine | null)[]; oi?: { ce: Points; pe: Points }; oi_change?: { ce: Points; pe: Points }; pcr?: { pcr: Points }; by_strike?: StrikesAt
  max_pain?: Points; futures?: Points; futures_change?: Points; future_price?: Points; rolling?: Rolling; iv?: Points[]; ivp?: Points; vix: Points | null
  loading: { done: number; total: number; seconds: number } | null; error: string | null
}
export interface Status {
  /** `account`: logged in. `connected`: the key also gives prices, which needs Zerodha’s paid plan. */
  kite: { configured: boolean; account: boolean; connected: boolean; /** Zerodha’s live feed is bringing prices now. */ streaming?: boolean; feed_problem?: string | null }; dhan: { configured: boolean; connected: boolean; problem: string | null }; nse: { connected: boolean; problem: string | null }; study: boolean
  closes: { first: string | null; last: string | null; sessions: number }
  /** NSE's prices saved every minute by a job of its own. */
  minutes: { symbols: string[]; since: string | null; last: string | null; days: number; bytes: number; large: boolean }
}
export interface Underlying { symbol: string; kind: 'index' | 'stock' }
export interface Day {
  day: string; close: number; iv: number | null; rv: number | null; call_oi: number; put_oi: number
}
export interface Standing {
  day: string; iv: number; low: number; high: number; days: number; rv: number | null; percentile: number; rank: number | null
  place: 'LOW' | 'USUAL' | 'HIGH' // among the same past days, by the lowest and highest quarter
}
export interface History {
  days: Day[]; standing: Standing | null; term: { expiry: string; days: number; iv: number }[]
  scorecard: { start: string; expiry: string; strike: number; cost: number; move: number; close: number }[]
  expiry_oi: { day: string; call_oi: number; put_oi: number }[]
}
/** One F&O name for one monthly expiry. `future_oi_change`, `pcr`, `iv` and `percentile` are over all expiries; the `month` and `atm` ones belong to the chosen one. */
export interface ScreenRow {
  symbol: string; day: string; close: number; change: number | null; change_5d: number | null; change_20d: number | null
  iv: number | null; rv: number | null; percentile: number | null; pcr: number | null; future_oi_change: number | null
  buildup: Buildup | null; lots: number | null; spark: number[]
  name: string; sector: string; result: string | null; event: { day: string; kind: StockEventKind; detail: string } | null
  expiry: string; future: number | null; future_change: number | null; oi_change: number | null; month_oi_change: number | null; near_oi_change: number | null
  oi_live: boolean // the running count rather than the exchange’s final one
  oi_action: Buildup | null // only when both changes are big enough; `buildup` has no such limit
  atm_iv: number | null; atm_iv_change: number | null; ivp: number | null; month_pcr: number | null; max_pain: number | null; volume_ratio: number | null
  near_pcr: number | null; pcrs: [string, number | null, boolean][] // PCR of the nearest expiries together; then of each, and whether it is counted
  liquid: boolean
}
export interface Screen { month: string; months: string[]; live: boolean; at: string | null; note: string | null; day: string | null; liquid: number; rows: ScreenRow[] } // `liquid` counts the liquid stocks; 0 means no volumes are stored yet
export type Frame = 'H' | 'D' | 'W' | 'M'
/** A candle that held a moving average in its range, or a candle pattern. `more` marks patterns Sensibull does not list. */
export interface TechSignal {
  symbol: string; day: string; kind: 'ma' | 'candle'; name: string; side: number; level: number | null; above: boolean | null; more: boolean; frame: Frame; so_far: boolean
}
export interface Technical { day: string | null; live: boolean; note: string | null; rows: TechSignal[]; symbols: Record<string, { price: number; change: number | null; sector: string; nifty50: boolean }> }
export interface TechHours { rows: TechSignal[]; loading: { done: number; total: number } | null; error: string | null }
export interface TechRecord {
  means: string; candles: { day: string; close: number; high: number; low: number }[]; average: (number | null)[] | null; signals: string[]
  after: number; since: string | null; times: number; rose: number | null; usual: number | null
}
export interface Note { id: string; symbol: string; day: string; text: string }
export interface Group { id: string; name: string; keys: string[] }
/** Kept on this computer. `manual` is P&L typed in by hand, by underlying. */
export interface WatchLeg { symbol: string; right: LegRight; strike: number; expiry: string; lots: number; lot_size: number } // sold ones have minus lots
/** A name by itself without legs, one contract with one leg, or a named set followed as one price. */
export interface WatchItem { id: string; symbol: string; name: string; legs: WatchLeg[] }
export interface WatchList { name: string; items: WatchItem[] }
export interface WatchPrice {
  price: number | null; before: number | null; note: string | null; open?: number; high?: number; low?: number; day?: string
  per_share?: boolean; legs?: { price: number | null; before: number | null; iv: number | null; delta: number | null; oi: number | null }[]
}
export interface WatchPrices { items: Record<string, WatchPrice>; live: boolean; streaming?: boolean; errors: string[] }
export interface WatchAbout { expiry: string; atm_iv: number | null; ivp: number | null; pcr: number | null; max_pain: number | null; oi: { strike: number; ce: number; pe: number }[] }
export type DayCandle = [day: string, open: number, high: number, low: number, close: number]
export interface DeskDoc { revision: number; lists: WatchList[]; last: number; notes: Note[]; groups: Group[]; manual: Record<string, number>; verdicts: Verdict[] }
/** Your own words about a close. */
export interface Verdict { day: string; verdict: string; trades: string }
export interface MarketDay {
  days: { day: string; for: string; change: number }[]; day: string
  sections: { key: string; title: string; lines: string[] }[]
}
export interface BacktestLeg { side: Side; right: Right; quantity: number }
export interface Catalogue {
  strategies: { id: string; name: string; view: string; legs: (BacktestLeg & { delta: number })[] }[]; signals: Record<string, string>
}
export interface Summary {
  trades: number; win_rate: number; average: number; total: number; gross: number; charges: number; best: number; worst: number
  average_win: number | null; average_loss: number | null; drawdown: number; range: [number, number] | null; profit_factor: number | null; estimated: number
}
export interface BacktestResult {
  symbol: string; strategy: string; first: string; last: string; sessions: number; restarted: boolean; allowed_days: number; unmatched_days: number
  summary: Summary | null; verdict: 'NONE' | 'TOO_FEW' | 'MADE_MONEY' | 'LOST_MONEY' | 'COULD_BE_LUCK'
  trades: { opened: string; closed: string; expiry: string; lot: number; reason: string; estimated: boolean; premium: number; points: number
    gross: number; charges: number; net: number; legs: (BacktestLeg & { strike: number; entry: number; exit: number })[] }[]
}
export interface Compared { strategy: string; summary: Summary | null }
export type Check = 'squeeze' | 'band' | 'previous' | 'rsi' | 'macd' | 'histogram'
export interface Candle { t: string; end: string; open: number; high: number; low: number; close: number; mid: number | null; upper: number | null; lower: number | null }
export interface Signal {
  side: number; in: string; out: string; entry: number; exit: number; stop: number; atr: number; reason: string; best: number; net: number; net_pct: number
}
export interface Signals {
  symbol: string; until: string; closed: string; live: boolean; note: string | null; candles: Candle[]; checks: Record<'long' | 'short', Record<Check, boolean>>
  now: Record<'close' | 'upper' | 'lower' | 'rsi' | 'atr' | 'hist' | 'hist_before' | 'high_before' | 'low_before', number>
  in_hours: boolean; fresh: { side: number; at: string; price: number; stop: number }[]; signals: Signal[]
}
export interface Tested {
  n: number; win_rate: number; net: number; mean: number; range: [number, number]; before_costs: number; cost: number
  profit_factor: number | null; drawdown: number; false: number; reach: number; usual: number
}
interface Period { nifty_days: string[]; stock_days: string[]; NIFTY: Record<string, Tested>; stocks: Record<string, Tested>; by_stock: Record<string, Tested> }
export interface Study {
  dev: Period; held: Period; names: { id: string; name: string; note: string }[]; stocks: string[]
  earlier: { n: number; points: number; points_before_costs: number }
  verdicts: Record<'NIFTY' | 'stocks', { verdict: 'PASSED' | 'LOST' | 'NO_EDGE'; average: 'BELOW' | 'ABOVE' | 'MIXED' } | null> // worked out from the figures above
}

export interface DraftOrder {
  id: string; symbol: string; right: LegRight; strike: number; expiry: string; side: Side; lots: number; lot_size: number; price: number; at: string
}
export interface StrategyDraft { id: string; name: string; notes: string; orders: DraftOrder[] }
export interface Portfolio { id: string; name: string; created: string; updated: string; strategies: StrategyDraft[] }
export interface Doc { revision: number; portfolios: Portfolio[] }
export interface Position {
  key: string; symbol: string; expiry: string; right: LegRight; strike: number; lot_size: number; qty: number; avg: number | null
  price: number | null; note: string | null; iv: number | null; expired: boolean; booked: number; unbooked: number | null; charges: number
  delta: number | null; gamma: number | null; theta: number | null; vega: number | null
}
export interface Underlier {
  spot: number; prev_close: number | null; captured_at: string; live: boolean; source: string; forwards: Record<string, number>; atm_iv: Record<string, number | null>
}
export interface Values { positions: Record<string, Position[]>; underlyings: Record<string, Underlier>; errors: string[] }
/** One F&O position open in Kite. `quantity` is in shares, minus when sold. */
export interface OpenLeg { symbol: string; right: LegRight; strike: number; expiry: string; lot_size: number; quantity: number; average: number; last: number | null; pnl: number; product: string }
export interface OpenLegs { rows: OpenLeg[]; others: number }
/** The same valued, with those closed today. */
export const CHARGE_PARTS = { brokerage: 'Brokerage', stt: 'STT', txn: 'Exchange transaction charges', gst: 'GST', stamp: 'Stamp duty', sebi: 'SEBI turnover fee' } as const
export type ChargeParts = Record<keyof typeof CHARGE_PARTS, number>
export interface HeldRow extends Position { product: string; parts: ChargeParts }
/** What an order, stop or alert is about. `right` is null for a share, or a contract Kite does not list as an option or future. */
export interface BookInstrument { symbol: string; exchange: string; right: LegRight | null; strike: number | null; expiry: string | null; lot_size: number | null; last: number | null }
export interface DayOrder extends BookInstrument {
  id: string; at: string | null; side: Side; product: string; kind: string; variety: string; quantity: number; filled: number; price: number | null; trigger: number | null; average: number | null
  state: 'done' | 'open' | 'waiting' | 'cancelled' | 'rejected'; message: string | null; parts: ChargeParts | null
}
export interface StopOrder extends BookInstrument { id: string; status: string; at: string | null; until: string | null; triggers: number[]; legs: { side: Side; quantity: number; price: number | null; product: string; message: string | null }[] }
export interface AlertSide { exchange: string; symbol: string; of: string }
export interface KiteAlert {
  id: string; name: string; acts: boolean; enabled: boolean; why: string | null; left: AlertSide; operator: string; right: AlertSide | null; value: number | null; count: number; at: string | null; changed: string | null
  legs: (BookInstrument & { side: Side; quantity: number; price: number | null; product: string; kind: string })[]
}
export interface HeldShare { symbol: string; quantity: number; average: number; last: number | null; booked: number }
export interface HeldBook { rows: HeldRow[]; others: number; shares: HeldShare[]; underlyings: Record<string, Underlier>; errors: string[]; streaming?: boolean }
export interface FutureQuote { symbol: string; ltp: number; expiry: string; lot_size: number | null; prev_close: number | null; oi: number | null }

/** How soon to ask again: every second while Kite pushes its prices, else as often as the page usually does. */
export const again = (x: { streaming?: boolean } | null | undefined, usual: number) => (x?.streaming ? 1000 : usual)

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let r: Response
  try {
    r = await fetch(`/api/fno${path}`, init)
  } catch (e) {
    if (e instanceof DOMException && e.name === 'AbortError') throw e
    throw new Error('The app’s server did not answer. If it is starting, reload this page in a minute.')
  }
  if (!r.ok) {
    const body = await r.json().catch(() => null)
    const detail = body?.detail
    throw new Error(typeof detail === 'string' ? detail : Array.isArray(detail) ? 'One of the values is out of range. Check the numbers you entered.' : `The request failed (${r.status}).`)
  }
  return r.json()
}

const post = (body: unknown, signal: AbortSignal): RequestInit => ({ method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal })
const query = (o: Record<string, string | string[]>) =>
  new URLSearchParams(Object.entries(o).flatMap(([k, v]) => [v].flat().map(x => [k, x]))).toString()

export type Country = 'IN' | 'US' | 'CN'
export type Impact = 'High' | 'Medium' | 'Low'
export interface EconomicEvent {
  id: string; at: string; all_day: boolean; country: Country; name: string; period: string; impact: Impact; usual: boolean
  expected: string | null; actual: string | null; previous: string | null
  what: string; why: string; source: string; url: string; recent: { period: string; value: string }[]
}
export type StockEventKind = 'Results' | 'Dividend' | 'Split' | 'Bonus' | 'Other'
export interface StockEvent {
  day: string; symbol: string; name: string; sector: string; kind: StockEventKind; detail: string
  price: number; price_day: string; change: number | null; contracts: number; liquid: boolean
}
export interface Holiday { day: string; country: Country; name: string }
export interface CalendarData { economy: EconomicEvent[]; economy_until: string; stocks: StockEvent[]; liquid: number; holidays: Holiday[] }

export type FlowView = 'Bullish' | 'Bearish' | 'Indecisive' | 'Neutral' | 'Volatile'
export type FlowSegment = 'index_futures' | 'stock_futures' | 'index_options'
export type Who = 'fii' | 'pro' | 'client' | 'dii'
export interface Lean { net: number; change: number | null; view: FlowView | null; strength: 'Mild' | 'Medium' | 'Strong' | null }
/** Contracts held bought and held sold at the close, and how each moved that day. */
export interface TwoSides { bought: number; sold: number; bought_change: number | null; sold_change: number | null }
export interface CashSide { buy: number | null; sell: number | null; net: number; view: FlowView; strength: Lean['strength'] }
interface Close { close: number; change: number | null }
export interface FlowDay {
  day: string; nifty: Close | null; banknifty: Close | null
  who: Record<Who, { index_futures: Lean & TwoSides; stock_futures: Lean & TwoSides; index_options: Lean & { ce: Lean & TwoSides; pe: Lean & TwoSides } }> | null
  fii_futures: { change: number; amount: number; split: { name: string; change: number; amount: number }[] } | null
  cash: { fii: CashSide; dii: CashSide; source: string } | null
}

/** A trade that makes its most when the index closes past `low` or `high`, or between them. No legs means a price is missing. */
export interface ExpiryIdea {
  risk: 'Defensive' | 'Moderate' | 'Aggressive' | 'YOLO'; name: string; low: number | null; high: number | null; profit: number | null; loss: number | null; premium: number | null
  legs: { right: Right; side: Side; strike: number; price: number; lot_size: number; iv: number | null }[]
}
export interface ExpiryIdeas {
  symbol: string; expiry: string; opens: string; price: number; prev_close: number | null; live: boolean; at: string; days: string[]; iv: number | null; forward: number
  ideas: Record<'bullish' | 'bearish' | 'neutral', ExpiryIdea[]>
}

/** A trade that gains if the prediction comes true. Amounts are for one lot, before charges; `loss` or `most` is null where there is no limit. */
export interface WizardTrade {
  name: string; tag: 'BUY' | 'SELL' | 'BULL' | 'BEAR' | 'NEUTRAL'; expiry: string; profit: number; breakevens: number[]; capital: number; share: number; most: number | null; loss: number | null; chance: number | null
  legs: { right: Right; side: Side; strike: number; price: number; iv: number | null; lot_size: number }[]
}
export type WizardView = 'above' | 'below' | 'between'
export interface WizardTrades { symbol: string; view: WizardView; low: number; high: number | null; day: string; price: number; at: string; live: boolean; iv: number | null; expiries: string[]; forwards: Record<string, number>; trades: WizardTrade[] }

/** One stored day, prices adjusted for later splits. IV comes from the nearest expiry after that day. */
export interface IvDay { day: string; open: number | null; high: number | null; low: number | null; close: number; iv: number | null; expiry: string | null }
export interface IvDays { symbol: string; lot: number | null; days: IvDay[] }

export const api = {
  status: () => call<Status>('/status'),
  underlyings: () => call<Underlying[]>('/underlyings'),
  expiries: (symbol: string, signal: AbortSignal) => call<string[]>(`/expiries?${query({ symbol })}`, { signal }),
  chain: (symbol: string, expiry: string, signal: AbortSignal) =>
    call<Chain>(`/chain?${query({ symbol, expiry })}`, { signal }),
  history: (symbol: string, expiry: string, signal: AbortSignal, years = '1') =>
    call<History>(`/history?${query({ symbol, expiry, years })}`, { signal }),
  ivChart: (symbol: string, signal: AbortSignal) => call<IvDays>(`/iv-chart?${query({ symbol })}`, { signal }),
  calendar: () => call<CalendarData>('/calendar'),
  calendarPrices: () => call<Record<string, { price: number; change: number | null }>>('/calendar/prices'),
  wizard: (q: Record<string, string>, signal: AbortSignal) => call<WizardTrades>(`/wizard?${query(q)}`, { signal }),
  flows: () => call<FlowDay[]>('/flows'),
  screener: (signal: AbortSignal, month = '') => call<Screen>(`/screener${month && `?${query({ month })}`}`, { signal }),
  technical: (signal: AbortSignal) => call<Technical>('/technical', { signal }),
  technicalHours: (signal: AbortSignal) => call<TechHours>('/technical/hours', { signal }),
  technicalRecord: (s: TechSignal, signal: AbortSignal) => call<TechRecord>(`/technical/record?${query({ symbol: s.symbol, frame: s.frame, kind: s.kind, name: s.name })}`, { signal }),
  desk: () => call<DeskDoc>('/desk').then(d => { if (!d.lists || !d.verdicts) throw new Error('This page is newer than the running server. Restart the backend.'); return d }),
  watch: (list: number, signal: AbortSignal) => call<WatchPrices>(`/watch?${query({ list: String(list) })}`, { signal }),
  watchAbout: (symbol: string, signal: AbortSignal) => call<WatchAbout>(`/watch/about?${query({ symbol })}`, { signal }),
  candles: (symbol: string, frame: string, signal: AbortSignal) => call<DayCandle[]>(`/candles?${query({ symbol, frame })}`, { signal }),
  saveDesk: (doc: DeskDoc) => call<{ revision: number }>('/desk', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(doc) }),
  held: (signal: AbortSignal) => call<HeldBook>('/open-legs/worth', { signal }),
  marketDay: (day: string, signal: AbortSignal) => call<MarketDay>(`/market-day${day && `?${query({ day })}`}`, { signal }),
  dayBook: (signal: AbortSignal) => call<{ at: string; rows: DayOrder[] }>('/day-book', { signal }),
  stops: (signal: AbortSignal) => call<StopOrder[]>('/stops', { signal }),
  alerts: (signal: AbortSignal) => call<KiteAlert[]>('/alerts', { signal }),
  futures: (symbol: string, signal: AbortSignal) => call<FutureQuote[]>(`/futures?${query({ symbol })}`, { signal }),
  drafts: () => call<Doc>('/drafts'),
  saveDrafts: (doc: Doc) => call<{ revision: number }>('/drafts', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(doc) }),
  draftValues: (portfolio: string, signal: AbortSignal) => call<Values>(`/drafts/values${portfolio && `?${query({ portfolio })}`}`, { signal }),
  signals: (symbol: string, signal: AbortSignal) => call<Signals>(`/signals?${query({ symbol })}`, { signal }),
  study: (symbol: string, signal: AbortSignal) => call<Study>(`/study?${query({ symbol })}`, { signal }),
  strategies: () => call<Catalogue>('/strategies'),
  backtest: (q: Record<string, string | string[]>, signal: AbortSignal) => call<BacktestResult>(`/backtest?${query(q)}`, { signal }),
  compare: (q: Record<string, string>, signal: AbortSignal) => call<Compared[]>(`/backtest/compare?${query(q)}`, { signal }),
  payoff: (body: unknown, signal: AbortSignal) => call<Payoff>('/payoff', post(body, signal)),
  margin: (symbol: string, legs: Leg[], signal: AbortSignal) => call<Margin>('/margin', post({ symbol, legs }, signal)),
  funds: (signal: AbortSignal) => call<{ available: number }>('/funds', { signal }),
  openLegs: (signal: AbortSignal) => call<OpenLegs>('/open-legs', { signal }),
  timeCharts: (body: unknown, signal: AbortSignal) => call<TimeCharts>('/live-charts', post(body, signal)),
  strategyPrices: (symbol: string, legs: Leg[], signal: AbortSignal) => call<PastPrices>('/strategy-prices', post({ symbol, legs }, signal)),
  expiryIdeas: (symbol: string, signal: AbortSignal) => call<ExpiryIdeas>(`/expiry-ideas?${query({ symbol })}`, { signal }),
  symbolInfo: (symbol: string, signal: AbortSignal) => call<SymbolInfo>(`/symbol-info?${query({ symbol })}`, { signal }),
}
