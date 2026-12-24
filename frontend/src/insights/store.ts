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
}
const EMPTY: State = { page: null, choices: null, open: false, summary: null, of: null, asked: 0, moved: false, loading: false, error: '' }
const FRESH = 60_000 // opened again within a minute, the same summary is shown without asking

let state = EMPTY, running: AbortController | null = null, shows = 0
const watchers = new Set<() => void>()
const set = (next: Partial<State>) => { state = { ...state, ...next }; watchers.forEach(f => f()) }
const place = (s: State) => (s.page && s.choices != null ? `${s.page} ${s.choices}` : null)

export const read = () => state
export const watch = (f: () => void) => { watchers.add(f); return () => { watchers.delete(f) } }
/** The page's choices are no longer those the summary was made for, or its findings have changed. */
export const isOld = (s: State) => s.summary != null && ((place(s) != null && place(s) !== s.of) || s.moved)

/** A page says what it shows. Called again whenever a choice changes; it never asks for a summary by itself. */
export function show(page: PageId, choices: unknown) {
  shows++
  const json = choices == null ? null : JSON.stringify(choices)
  if (page !== state.page || json !== state.choices) set({ page, choices: json })
  if (state.open && !state.summary && !state.loading && !state.error) void ask() // opened before the page had its figures
}

/** The page is gone. A page drawn again at once, as when the symbol changes, keeps the panel. */
export function leave(page: PageId) {
  if (state.page !== page) return
  const before = shows
  set({ choices: null })
  queueMicrotask(() => { if (shows === before) { running?.abort(); set(EMPTY) } })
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
export function close() { running?.abort(); set({ open: false, loading: false, error: '' }) }
