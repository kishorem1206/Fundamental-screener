/** What the Explain panel knows: the page in view with its choices, and the summary last made. One for the whole app, because
 *  the button is drawn in three different frames. Without React, so tests can run it alone (tests/ui/explain.test.ts). */
export interface Evidence { label: string; value: string; note: string }
export interface Finding {
  id: string; rule: string; rule_version: number; class: string; part: string; weight: 'high' | 'medium' | 'low'; grade: 'A' | 'B' | 'C'
  text: string; limit: string; against: string[]; evidence: Evidence[]
}
/** The record made by backend/app/insights/build.py; only what the panel shows. */
export interface Summary {
  page: string; title: string; head: string[]; live: boolean; data_timestamp: string; data_time: string; made_at: string; sources: { name: string; as_of: string | null; provisional: boolean }[]
  findings: Finding[]; sections: { id: string; title: string; findings: string[] }[]; means: string[]; limits: string[]; fingerprint: string
}

/** Pages that can be explained, and where their findings are made. */
export const WHERE = {
  'fno.oi.change': '/api/fno/insights/oi-change', 'fno.oi.total': '/api/fno/insights/oi-total', 'fno.oi.strikes': '/api/fno/insights/oi-strikes',
  'fno.oi.options': '/api/fno/insights/oi-options', 'fno.oi.futures': '/api/fno/insights/oi-futures',
  'fno.overview': '/api/fno/insights/overview', 'fno.chain': '/api/fno/insights/chain', 'fno.stock': '/api/fno/insights/stock', 'fno.volatility': '/api/fno/insights/volatility', 'fno.iv': '/api/fno/insights/iv',
  'fno.market': '/api/fno/insights/market', 'fno.screener': '/api/fno/insights/screener', 'fno.technical': '/api/fno/insights/technical', 'fno.live': '/api/fno/insights/live', 'fno.straddles': '/api/fno/insights/straddles',
  'fno.strategy': '/api/fno/insights/strategy', 'fno.wizard': '/api/fno/insights/wizard', 'fno.expirytrades': '/api/fno/insights/expiry', 'fno.study': '/api/fno/insights/study', 'fno.backtest': '/api/fno/insights/backtest',
  'fno.flows.summary': '/api/fno/insights/flows-summary', 'fno.flows.contracts': '/api/fno/insights/flows-contracts', 'fno.flows.cash': '/api/fno/insights/flows-cash', 'fno.flows.history': '/api/fno/insights/flows-history',
  'fno.calendar.economic': '/api/fno/insights/calendar-economic', 'fno.calendar.results': '/api/fno/insights/calendar-results', 'fno.calendar.holidays': '/api/fno/insights/calendar-holidays',
  'fno.my.watchlist': '/api/fno/insights/my-watchlist', 'fno.my.positions': '/api/fno/insights/my-held', 'fno.my.drafts': '/api/fno/insights/my-drafts', 'fno.my.orders': '/api/fno/insights/my-day',
  'ta.rsi': '/api/insights/ta-rsi', 'ta.macd': '/api/insights/ta-macd', 'ta.bollinger': '/api/insights/ta-bollinger', 'ta.elliott': '/api/insights/ta-elliott',
  'tl.stock': '/api/insights/tl-stock', 'tl.list': '/api/insights/tl-list', 'st.stock': '/api/insights/st-stock', 'st.list': '/api/insights/st-list',
  'list.rsi': '/api/insights/list-rsi', 'list.macd': '/api/insights/list-macd', 'list.bollinger': '/api/insights/list-bollinger', 'list.elliott': '/api/insights/list-elliott',
  'su.list': '/api/insights/su-list', 'su.stock': '/api/insights/su-stock', 'opp.lists': '/api/insights/opp-lists', 'opp.stock': '/api/insights/opp-stock', 'tv.rows': '/api/insights/tv-rows',
  'ta.chart': '/api/insights/ta-chart', 'ta.technicals': '/api/insights/ta-technicals', 'ta.seasonals': '/api/insights/ta-seasonals',
  'fa.overview': '/api/insights/fa-overview', 'fa.editorial': '/api/insights/fa-editorial', 'fa.financials': '/api/insights/fa-financials', 'fa.quarterly': '/api/insights/fa-quarterly', 'fa.kpis': '/api/insights/fa-kpis',
  'fa.lender': '/api/insights/fa-lender', 'fa.pl': '/api/insights/fa-pl', 'fa.balance': '/api/insights/fa-balance', 'fa.cash': '/api/insights/fa-cash', 'fa.scores': '/api/insights/fa-scores',
  'fa.sector': '/api/insights/fa-sector', 'fa.peers': '/api/insights/fa-peers', 'fa.risks': '/api/insights/fa-risks', 'fa.news': '/api/insights/fa-news', 'fa.calendar': '/api/insights/fa-calendar',
  'fa.concall': '/api/insights/fa-concall', 'fa.deep': '/api/insights/fa-deep',
  'chart.financials': '/api/insights/chart-financials', 'chart.business': '/api/insights/chart-business', 'chart.quality': '/api/insights/chart-quality', 'chart.forecast': '/api/insights/chart-forecast',
  'cs.list': '/api/insights/cs-list', 'cs.stock': '/api/insights/cs-stock', 'fa.quality': '/api/insights/fa-quality', 'qs.list': '/api/insights/qs-list', 'cn.list': '/api/insights/cn-list',
  'cn.stock': '/api/insights/cn-stock', 'gl.stock': '/api/insights/gl-stock', 'ex.universe': '/api/insights/ex-universe', 'as.estimates': '/api/insights/as-estimates',
  'mk.daily': '/api/insights/mk-daily', 'ms.structure': '/api/insights/ms-structure', 'ms.breadth': '/api/insights/ms-breadth', 'ms.history': '/api/insights/ms-history', 'ms.index': '/api/insights/ms-index', 'mc.macro': '/api/insights/mc-macro',
  'pf.overview': '/api/insights/pf-overview', 'pf.holdings': '/api/insights/pf-holdings', 'pf.holding-analytics': '/api/insights/pf-holding-analytics', 'pf.heatmap': '/api/insights/pf-heatmap',
  'pf.review': '/api/insights/pf-review', 'pf.allocation': '/api/insights/pf-allocation', 'pf.global': '/api/insights/pf-global', 'pf.positions': '/api/insights/pf-positions',
  'pf.performance': '/api/insights/pf-performance', 'pf.journal': '/api/insights/pf-journal', 'pf.pnl': '/api/insights/pf-pnl', 'pf.intraday': '/api/insights/pf-intraday', 'pf.tradebook': '/api/insights/pf-tradebook',
  'pf.reconciliation': '/api/insights/pf-reconciliation', 'pf.stocks': '/api/insights/pf-stocks', 'pf.alpha': '/api/insights/pf-alpha', 'pf.benchmarks': '/api/insights/pf-benchmarks', 'pf.projections': '/api/insights/pf-projections',
  'pf.daily': '/api/insights/pf-daily', 'pf.tax': '/api/insights/pf-tax', 'pf.anomalies': '/api/insights/pf-anomalies', 'pf.behaviour': '/api/insights/pf-behaviour', 'pf.strategy': '/api/insights/pf-strategy',
} as const
export type PageId = keyof typeof WHERE

export interface State {
  page: PageId | null
  choices: string | null // as JSON; null while the page has no figures yet
  open: boolean
  summary: Summary | null
  of: string | null // the page and choices the summary was made for
  asked: number // when, in milliseconds
  moved: boolean // same choices, but newer figures give other findings
  loading: boolean
  error: string
  over: boolean // the stock drawer lies over the page and is what is explained; the page's own state waits in `under`
  veiled: boolean // the person hides amounts on the Portfolio pages
  beside: number // charts on the page that hold the panel next to them; without one it is a column of the frame
}
const EMPTY: State = { page: null, choices: null, open: false, summary: null, of: null, asked: 0, moved: false, loading: false, error: '', over: false, veiled: false, beside: 0 }
const FRESH = 60_000 // opened again within a minute, the same summary is shown without asking

let state = EMPTY, under: State | null = null, running: AbortController | null = null, shows = 0
const watchers = new Set<() => void>()
const set = (next: Partial<State>) => { state = { ...state, ...next }; watchers.forEach(f => f()) }
const page = () => under ?? state // what the page itself says, also while the drawer lies over it
const put = (next: Partial<State>) => { if (under) under = { ...under, ...next }; else set(next) }
const place = (s: State) => (s.page && s.choices != null ? `${s.page} ${s.choices}` : null)

export const read = () => state
export const watch = (f: () => void) => { watchers.add(f); return () => { watchers.delete(f) } }
/** The page's choices are no longer those the summary was made for, or its findings have changed. */
export const isOld = (s: State) => s.summary != null && ((place(s) != null && place(s) !== s.of) || s.moved)

/** A page says what it shows. Called again whenever a choice changes; it never asks for a summary by itself. */
export function show(id: PageId, choices: unknown) {
  shows++
  const json = choices == null ? null : JSON.stringify(choices)
  if (id !== page().page || json !== page().choices) put({ page: id, choices: json })
  askIfWaiting()
}
function askIfWaiting() {
  if (state.open && !state.summary && !state.loading && !state.error) void ask() // opened before the page had its figures
}

/** Hides every amount of the panel at once, as the Portfolio pages do. Shares in % stay, as they do there. */
export function veil(on: boolean) { if (on !== state.veiled) set({ veiled: on }) }
export const amounts = (text: string, veiled: boolean) => (veiled ? text.replace(/[−-]?₹[\d,.]*\d(Cr|L)?/g, '••••••') : text)

/** The page is gone. A page drawn again at once, as when the symbol changes, keeps the panel. */
export function leave(id: PageId) {
  if (page().page !== id) return
  const before = shows
  put({ choices: null })
  queueMicrotask(() => { if (shows !== before) return; if (!under) running?.abort(); put({ ...EMPTY, veiled: state.veiled, beside: state.beside }) })
}

/** The stock drawer opens over the page: until it is closed the button explains the stock in it. The page's own panel comes back after. */
export function cover(id: PageId, choices: unknown) {
  if (!under) { running?.abort(); under = { ...state, loading: false }; state = { ...EMPTY, over: true, veiled: state.veiled, beside: state.beside } }
  set({ page: id, choices: choices == null ? null : JSON.stringify(choices) })
  askIfWaiting()
}
export function uncover() {
  if (!under) return
  running?.abort()
  const back = { ...under, veiled: state.veiled, beside: state.beside }
  under = null
  set(back)
  askIfWaiting()
}

async function fetchSummary(page: PageId, choices: string, signal: AbortSignal): Promise<Summary> {
  let r: Response
  try {
    r = await fetch(WHERE[page], { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: choices, signal })
  } catch (e) {
    if (signal.aborted) throw e
    throw new Error('The app’s server did not answer. The page itself is not affected.')
  }
  if (r.ok) return r.json()
  const detail = (await r.json().catch(() => null))?.detail
  throw new Error(typeof detail === 'string' ? detail : `The summary could not be made (${r.status}).`)
}

/** Makes the summary for what the page shows now. `quietly` only looks whether the findings are still the same. */
export async function ask(quietly = false) {
  const { page, choices, summary } = state, of = place(state)
  if (!page || choices == null || (quietly && (!summary || of !== state.of || state.loading))) return
  running?.abort()
  const mine = (running = new AbortController())
  if (!quietly) set({ loading: true, error: '' })
  try {
    const made = await fetchSummary(page, choices, mine.signal)
    if (mine.signal.aborted) return
    if (quietly) { if (made.fingerprint !== summary!.fingerprint) set({ moved: true }) }
    else set({ summary: made, of, asked: Date.now(), moved: false, loading: false })
  } catch (e) {
    if (!mine.signal.aborted && !quietly) set({ loading: false, error: (e as Error).message })
  }
}

export function open() {
  const same = state.summary != null && state.of === place(state)
  set({ open: true, error: '', ...(same ? {} : { summary: null, of: null, moved: false }) })
  if (!same || state.moved || Date.now() - state.asked > FRESH) void ask()
}
export const hold = () => { set({ beside: state.beside + 1 }); return () => set({ beside: state.beside - 1 }) }
export function close() { running?.abort(); set({ open: false, loading: false, error: '' }) }
