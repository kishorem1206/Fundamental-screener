/** The Explain button and its panel (docs/ai-insights/AI_SUMMARY_UI_UX_BLUEPRINT.md). The button draws nothing on a page
 *  without a summary. The panel is drawn once, in App.tsx, over whichever page is open. */
import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { createPortal } from 'react-dom'
import { ask, close, isOld, open, read, watch, type Finding, type Summary } from './store'
import './insights.css'

const AGAIN = 60_000, LIVE = 15 * 60_000 // while prices are coming in, look once a minute whether the findings still hold
const useStore = () => useSyncExternalStore(watch, read)
const Bubble = () => <svg width={16} height={16} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d="M5 4h14a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-8l-5 4v-4H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Z" /><path d="M7.5 9h9M7.5 12.5h6" /></svg>
const time = (iso: string) => new Date(iso).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Kolkata' })

export function ExplainButton({ className = 'ex-btn' }: { className?: string }) {
  const s = useStore(), old = s.open && isOld(s)
  if (!s.page) return null
  return <button className={`${className} ex-open`} data-explain disabled={!s.open && s.choices == null} aria-haspopup="dialog" aria-expanded={s.open}
    aria-label={old ? 'Explain, the page has changed' : 'Explain'} title="What this page shows, in words" onClick={() => (s.open ? close() : open())}>
    <Bubble /><span className="ex-word">Explain</span>{old && <i className="ex-dot" aria-hidden />}</button>
}

function Line({ f, others }: { f: Finding; others: Finding[] }) {
  const [shown, setShown] = useState(false), against = others.filter(x => f.against.includes(x.id))
  return <li><button className="ex-line" aria-expanded={shown} onClick={() => setShown(!shown)}><span>{f.text}</span><i aria-hidden>{shown ? '▾' : '▸'}</i></button>
    {shown && <div className="ex-why">
      {f.evidence.length > 0 && <table><tbody>{f.evidence.map(e => <tr key={e.label}><th scope="row">{e.label}</th><td><b>{e.value}</b>{e.note && <small>{e.note}</small>}</td></tr>)}</tbody></table>}
      {against.map(x => <p key={x.id}>Points the other way: {x.text}</p>)}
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

function Panel() {
  const s = useStore(), box = useRef<HTMLDivElement>(null), old = isOld(s), x = s.summary
  useEffect(() => {
    box.current?.focus()
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape' && !e.defaultPrevented && !document.querySelector('dialog[open]')) close() }
    addEventListener('keydown', esc)
    return () => { removeEventListener('keydown', esc); document.querySelector<HTMLElement>('[data-explain]')?.focus() }
  }, [])
  useEffect(() => {
    const t = setInterval(() => { const y = read().summary; if (y?.live && !document.hidden && !isOld(read()) && Date.now() - Date.parse(y.data_timestamp) < LIVE) void ask(true) }, AGAIN)
    return () => clearInterval(t)
  }, [])
  return <div className="ex-panel" role="dialog" aria-label={x ? `Explain: ${x.title}` : 'Explain'} tabIndex={-1} ref={box}>
    <header><div><h2>{x?.title ?? 'Explain'}</h2>{x?.head.map(h => <p key={h}>{h}</p>)}</div>
      <button aria-label="Make it again" title="Make it again" disabled={s.loading || s.choices == null} onClick={() => void ask()}>↻</button><button aria-label="Close" title="Close" onClick={close}>✕</button></header>
    {old && <div className="ex-strip" role="status"><span>{s.moved ? 'The findings have changed since this was written.' : 'The page has changed since this was written.'}</span><button disabled={s.loading} onClick={() => void ask()}>Update</button></div>}
    {s.error && <p className="ex-strip bad" role="alert">{s.error}</p>}
    <div className="ex-body" key={x?.made_at} aria-busy={s.loading}>{x ? <Body s={x} /> : !s.error && <p className="ex-note" role="status">Reading the page’s figures…</p>}</div>
    {x && <footer><p>Data: {x.data_time}{x.sources.some(y => y.provisional) && ' · not final'}</p><p>Written by the app, {time(x.made_at)} · {x.findings.length} {x.findings.length === 1 ? 'finding' : 'findings'}</p></footer>}
  </div>
}

export function ExplainPanel() {
  return useStore().open ? createPortal(<Panel />, document.body) : null
}
