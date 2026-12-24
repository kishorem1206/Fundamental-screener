/** The Explain button and its panel (docs/ai-insights/AI_SUMMARY_UI_UX_BLUEPRINT.md). The button draws nothing on a page
 *  without a summary. The panel opens in a box beside the page: at the height of the chart that is wrapped in Beside, or else as a
 *  column that starts level with the page's first box (Column). On a narrow screen App.tsx draws it over the page. */
import { useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { amounts, ask, close, hold, isOld, open, read, watch, type Finding, type Summary } from './store'
import './insights.css'

const AGAIN = 60_000, LIVE = 15 * 60_000 // while prices are coming in, look once a minute whether the findings still hold
let opener: HTMLElement | null = null // the button that opened the panel; a view over the page has its own
const useStore = () => useSyncExternalStore(watch, read)
const wide = matchMedia('(min-width: 1200px)'), onWide = (f: () => void) => { wide.addEventListener('change', f); return () => wide.removeEventListener('change', f) }
const useWide = () => useSyncExternalStore(onWide, () => wide.matches)
const roomy = matchMedia('(min-width: 1800px)'), onRoomy = (f: () => void) => { roomy.addEventListener('change', f); return () => roomy.removeEventListener('change', f) }
const Bubble = () => <svg width={16} height={16} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d="M5 4h14a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-8l-5 4v-4H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Z" /><path d="M7.5 9h9M7.5 12.5h6" /></svg>
const time = (iso: string) => new Date(iso).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Kolkata' })

export function ExplainButton({ className = 'ex-btn' }: { className?: string }) {
  const s = useStore(), old = s.open && isOld(s)
  if (!s.page) return null
  return <button className={`${className} ex-open`} data-explain disabled={!s.open && s.choices == null} aria-haspopup="dialog" aria-expanded={s.open}
    aria-label={old ? 'Explain, the page has changed' : 'Explain'} title="What this page shows, in words" onClick={e => { opener = e.currentTarget; if (s.open) close(); else open() }}>
    <Bubble /><span className="ex-word">Explain</span>{old && <i className="ex-dot" aria-hidden />}</button>
}

function Line({ f, others }: { f: Finding; others: Finding[] }) {
  const { veiled } = useStore(), of = (text: string) => amounts(text, veiled)
  const [shown, setShown] = useState(false), against = others.filter(x => f.against.includes(x.id))
  return <li><button className="ex-line" aria-expanded={shown} onClick={() => setShown(!shown)}><span>{of(f.text)}</span><i aria-hidden>{shown ? '▾' : '▸'}</i></button>
    {shown && <div className="ex-why">
      {f.evidence.length > 0 && <table><tbody>{f.evidence.map((e, i) => <tr key={i}><th scope="row">{e.label}</th><td><b>{of(e.value)}</b>{e.note && <small>{of(e.note)}</small>}</td></tr>)}</tbody></table>}
      {against.map(x => <p key={x.id}>Points the other way: {of(x.text)}</p>)}
      <p>{f.limit}</p>
      <p className="ex-rule">Rule {f.rule}, version {f.rule_version} · evidence grade {f.grade}</p></div>}</li>
}

function Body({ s }: { s: Summary }) {
  const by = new Map(s.findings.map(f => [f.id, f])), lines = (ids: string[]) => ids.flatMap(id => by.get(id) ?? [])
  return <>
    {!s.findings.length && <p className="ex-note">There is nothing to describe for these choices.</p>}
    {s.sections.map(x => <section key={x.id}><h3>{x.title}</h3><ul>{lines(x.findings).map(f => <Line key={f.id} f={f} others={s.findings} />)}</ul></section>)}
    {s.means.length > 0 && <section><h3>What this means</h3>{s.means.map(x => <p key={x}>{x}</p>)}</section>}
    {s.limits.length > 0 && <section className="ex-limits"><h3>Limits</h3><ul>{s.limits.map(x => <li key={x}>{x}</li>)}</ul></section>}
  </>
}

function Panel({ inPage }: { inPage?: boolean }) {
  const s = useStore(), box = useRef<HTMLDivElement>(null), old = isOld(s), x = s.summary
  useEffect(() => {
    box.current?.focus({ preventScroll: true })
    const at = box.current?.getBoundingClientRect()
    if (inPage && at && (at.top < 0 || at.bottom > innerHeight)) box.current!.scrollIntoView({ block: at.height > innerHeight ? 'start' : 'center' }) // the chart can be far below the button
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape' && !e.defaultPrevented && !document.querySelector('dialog[open]')) { e.preventDefault(); close() } }
    addEventListener('keydown', esc)
    return () => { removeEventListener('keydown', esc); opener?.focus({ preventScroll: true }) }
  }, [])
  useEffect(() => {
    const t = setInterval(() => { const y = read().summary; if (y?.live && !document.hidden && !isOld(read()) && Date.now() - Date.parse(y.data_timestamp) < LIVE) void ask(true) }, AGAIN)
    return () => clearInterval(t)
  }, [])
  return <div className={`ex-panel${inPage ? ' in-page' : ''}${s.over ? ' by-drawer' : ''}`} role={inPage ? 'region' : 'dialog'} aria-label={x ? `Explain: ${x.title}` : 'Explain'} tabIndex={-1} ref={box}>
    <header><div><h2>{x?.title ?? 'Explain'}</h2>{x?.head.map(h => <p key={h}>{h}</p>)}</div>
      <button aria-label="Make it again" title="Make it again" disabled={s.loading || s.choices == null} onClick={() => void ask()}>↻</button><button aria-label="Close" title="Close" onClick={close}>✕</button></header>
    {old && <div className="ex-strip" role="status"><span>{s.moved ? 'The findings have changed since this was written.' : 'The page has changed since this was written.'}</span><button disabled={s.loading} onClick={() => void ask()}>Update</button></div>}
    {s.error && <p className="ex-strip bad" role="alert">{s.error}</p>}
    <div className="ex-body" key={x?.made_at} aria-busy={s.loading}>{x ? <Body s={x} /> : !s.error && <p className="ex-note" role="status">Reading the page’s figures…</p>}</div>
    {x && <footer>{x.sources.length > 0 && <p>Data: {x.data_time}{x.sources.some(y => y.provisional) && ' · not final'}</p>}<p>Written by the app, {time(x.made_at)} · {x.findings.length} {x.findings.length === 1 ? 'finding' : 'findings'}</p></footer>}
  </div>
}

/** Goes around one chart. While the panel is open the chart gives up its right side to it. `off` while another view lies over it. */
export function Beside({ children, off }: { children: ReactNode; off?: boolean }) {
  const s = useStore(), wide = useWide(), on = s.open && wide && !off && !s.over
  useEffect(hold, [])
  return <div className={`ex-beside${on ? ' on' : ''}`}>{children}{on && <div className="ex-slot"><Panel inPage /></div>}</div>
}

/** How far below the top of the page's scrolling part its first box begins, so that the panel starts on the same line. A box is
 *  something with a ground of its own at the left edge: a heading or a note above it does not count. */
function firstLine(main: Element): number {
  const from = main.getBoundingClientRect(), top = from.top - main.scrollTop
  let best = Infinity
  const look = (e: Element) => {
    const b = e.getBoundingClientRect()
    if (!b.width || b.top >= best) return
    const c = getComputedStyle(e)
    if (b.left - from.left < 24 && b.width > 120 && b.height > 35 && parseFloat(c.borderTopLeftRadius) > 7 && !/^(transparent|rgba\(0, 0, 0, 0\))$/.test(c.backgroundColor)) best = b.top
    else for (const x of e.children) look(x)
  }
  for (const x of main.children) look(x)
  const by = Math.round(best - top)
  return by > 0 && by < from.height * 0.4 ? by : 0
}

/** The panel as a column at the right of a page, from its first box down to its bottom. It takes the place of the page's own right
 *  column where there is no room for both (insights.css, .ex-column). The frame (AppFrame) has one for every page, `spare` where the
 *  page has a chart that holds the panel itself. */
export function Column({ spare }: { spare?: boolean }) {
  const s = useStore(), wide = useWide(), on = s.open && wide && !s.over && !(spare && s.beside > 0)
  const box = useRef<HTMLDivElement>(null), [from, setFrom] = useState(0)
  useEffect(() => (spare ? undefined : hold()), [spare])
  useLayoutEffect(() => {
    const main = box.current?.parentElement?.querySelector(':scope > main')
    if (!on || !main) return
    let wait = 0
    const measure = () => setFrom(firstLine(main)), soon = () => { wait ||= requestAnimationFrame(() => { wait = 0; measure() }) }
    measure()
    const size = new ResizeObserver(soon), inside = new MutationObserver(soon)
    size.observe(main); inside.observe(main, { childList: true, subtree: true })
    return () => { size.disconnect(); inside.disconnect(); cancelAnimationFrame(wait) }
  }, [on])
  return on ? <div className="ex-column" ref={box}><div style={{ top: from }}><Panel inPage /></div></div> : null
}

/** For a chart that fills its page. The panel stands at its right edge, at its height: next to the right column where there is room
 *  for both, in place of the column otherwise (insights.css, .ex-dock). */
export function Dock() {
  const s = useStore(), wide = useWide()
  useEffect(hold, [])
  return s.open && wide && !s.over ? <div className="ex-dock"><Panel inPage /></div> : null
}
/** Whether the chart on such a page is narrower now because of the panel. */
export const useSqueezed = () => { const s = useStore(); return useSyncExternalStore(onRoomy, () => roomy.matches) && s.open && !s.over }

export function ExplainPanel() {
  const s = useStore(), wide = useWide()
  return s.open && (s.over || !wide) ? createPortal(<Panel />, document.body) : null
}
