import { useContext, createContext, useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import type { Buildup } from './api'
import { DASH, signed, signedPct } from './format'

export function Card({ title, sub, right, hero, children, label, className }: {
  title?: ReactNode; sub?: ReactNode; right?: ReactNode; hero?: boolean; children?: ReactNode; label?: string; className?: string
}) {
  return <section className={['card', hero && 'hero', className].filter(Boolean).join(' ')} aria-label={label}>
    {(title || right) && <header><div>{title && <h2>{title}</h2>}{sub && <p className="note">{sub}</p>}</div>{right && <div className="r wrap">{right}</div>}</header>}
    {children}
  </section>
}

export type Option<T extends string> = { id: T; label: ReactNode; title?: string }

export function Seg<T extends string>({ label, value, options, onChange, blue, more }: {
  label: string; value: T; options: Option<T>[]; onChange: (v: T) => void; blue?: boolean; more?: Option<T>[]
}) {
  const [open, setOpen] = useState(false)
  const box = useDismiss(open, () => setOpen(false))
  const picked = more?.find(o => o.id === value)
  return <div className={['seg', blue && 'blue', more?.length && 'has-menu'].filter(Boolean).join(' ')} role="group" aria-label={label}>
    {options.map(o => <button key={o.id} aria-pressed={o.id === value} title={o.title} onClick={() => onChange(o.id)}>{o.label}</button>)}
    {!!more?.length && <div className="menu" ref={box}>
      <button aria-pressed={!!picked} aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}>{picked?.label ?? 'More'} ▾</button>
      {open && <div className="pop" role="menu">{more.map(o =>
        <button key={o.id} role="menuitemradio" aria-checked={o.id === value} aria-current={o.id === value} onClick={() => { onChange(o.id); setOpen(false) }}>{o.label}</button>)}</div>}
    </div>}
  </div>
}

/** Closes on Escape or a click outside. */
export function useDismiss(open: boolean, close: () => void) {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const out = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) close() }
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') close() }
    addEventListener('mousedown', out); addEventListener('keydown', esc)
    return () => { removeEventListener('mousedown', out); removeEventListener('keydown', esc) }
  })
  return ref
}

export interface Stat { id: string; label: string; value: ReactNode; sub?: ReactNode; hint?: string }
export function Stats({ items, selected, onPick, label }: { items: Stat[]; selected?: string; onPick?: (id: string) => void; label: string }) {
  return <div className="stats" role="group" aria-label={label}>{items.map(s => {
    const body = <><div className="k">{s.label}</div><div className="v">{s.value}</div><div className="s">{s.sub ?? ' '}</div></>
    return onPick ? <button key={s.id} aria-pressed={selected === s.id} title={s.hint} onClick={() => onPick(s.id)}>{body}</button> : <div key={s.id} title={s.hint}>{body}</div>
  })}</div>
}

const tone = (v: number | null | undefined) => (v == null || v === 0 ? 'mut' : v > 0 ? 'up' : 'dn')
export const Pct = ({ v, d = 1 }: { v: number | null | undefined; d?: number }) => <span className={tone(v)}>{signedPct(v, d)}</span>
export const Move = ({ v, d = 2 }: { v: number | null | undefined; d?: number }) => <span className={tone(v)}>{signed(v, d)}</span>

export const READING: Record<Buildup, { tone: 'up' | 'dn'; means: string }> = {
  'Long build-up': { tone: 'up', means: 'Price up, open interest up: new buyers are leading' },
  'Short build-up': { tone: 'dn', means: 'Price down, open interest up: new sellers are leading' },
  'Short covering': { tone: 'up', means: 'Price up, open interest down: sellers are closing' },
  'Long unwinding': { tone: 'dn', means: 'Price down, open interest down: buyers are closing' },
}
export const Reading = ({ v }: { v: Buildup | null | undefined }) =>
  v ? <span className={`tag ${READING[v].tone}`} title={READING[v].means}>{v}</span> : <span className="mut">{DASH}</span>

/** Which count an open interest figure rests on. The two can differ a lot in the days before an expiry. */
export const basis = (live: boolean) => live ? 'live' : 'closing'
const BASIS = { live: 'From the running count while the market is open. The exchange’s final count can be far lower', closing: 'From the exchange’s final count for the day' }
export const Basis = ({ live }: { live: boolean }) => <small className="mut" title={BASIS[basis(live)]}>{basis(live)}</small>

export const Meter = ({ share, children }: { share: number | null; children: ReactNode }) =>
  <span className="meter">{children}<span className="bar"><i style={{ width: `${(share ?? 0) * 100}%` }} /></span></span>

/** A modal window, or with `drawer` a panel on the right. Closes on Escape or a click outside. */
export function Dialog({ title, children, foot, onClose, drawer, wide }: { title: string; children: ReactNode; foot?: ReactNode; onClose: () => void; drawer?: boolean; wide?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const d = ref.current!
    d.showModal()
    d.querySelector<HTMLElement>('.name-box, textarea')?.focus() // the browser would pick the close button
    return () => d.close()
  }, [])
  return <dialog ref={ref} className={drawer ? 'drawer' : wide ? 'wide' : undefined} aria-label={title} onCancel={onClose} onMouseDown={e => { if (e.target === ref.current) onClose() }}>
    <div className="sheet"><header><h2>{title}</h2><button className="x" onClick={onClose} aria-label="Close">×</button></header>
      <div className="sheet-body">{children}</div>{foot && <footer>{foot}</footer>}</div></dialog>
}

export function AskName({ title, initial, action, onSave, onClose }: { title: string; initial: string; action: string; onSave: (name: string) => void; onClose: () => void }) {
  const [name, setName] = useState(initial)
  return <Dialog title={title} onClose={onClose}><form onSubmit={e => { e.preventDefault(); if (name.trim()) onSave(name.trim()) }}>
    <input className="input name-box" maxLength={80} value={name} onChange={e => setName(e.target.value)} aria-label="Name" placeholder="Name" />
    <div className="r end"><button type="button" className="btn" onClick={onClose}>Cancel</button><button className="btn dark" disabled={!name.trim()}>{action}</button></div></form></Dialog>
}

export const Confirm = ({ title, action, children, onYes, onClose }: { title: string; action: string; children: ReactNode; onYes: () => void; onClose: () => void }) =>
  <Dialog title={title} onClose={onClose} foot={<><span className="grow" /><button className="btn" onClick={onClose}>Cancel</button><button className="btn bad" onClick={onYes}>{action}</button></>}><p>{children}</p></Dialog>

/** Something small that opens while its text is pointed at, focused or tapped. Placed against the window, so a scrolling table cannot cut it off. */
export function Hint({ children, tip }: { children: ReactNode; tip: ReactNode }) {
  const [at, setAt] = useState<{ top?: number; bottom?: number; right: number } | null>(null), id = useId()
  const show = (e: { currentTarget: HTMLElement }) => { const r = e.currentTarget.getBoundingClientRect(); setAt({ right: Math.max(8, innerWidth - r.right - 20), ...(r.top > 280 ? { bottom: innerHeight - r.top + 6 } : { top: r.bottom + 6 }) }) }
  const hide = () => setAt(null)
  return <><button className="hint" aria-describedby={at ? id : undefined} onMouseEnter={show} onMouseLeave={hide} onFocus={show} onBlur={hide} onClick={show} onKeyDown={e => { if (e.key === 'Escape') hide() }}>{children}</button>{at && createPortal(<div id={id} role="tooltip" className="hint-tip" style={at}>{tip}</div>, document.querySelector('.fno') ?? document.body)}</>
}

/** Placed against the window, so a scrolling table cannot cut it off. */
export function Menu({ label, items, button }: { label: string; items: { label: string; go: () => void; bad?: boolean }[]; button?: ReactNode }) {
  const [at, setAt] = useState<{ top?: number; bottom?: number; right: number } | null>(null)
  const box = useDismiss(!!at, () => setAt(null))
  useEffect(() => {
    if (!at) return
    const away = (e: Event) => { if (!box.current?.contains(e.target as Node)) setAt(null) }
    addEventListener('scroll', away, true); addEventListener('resize', away)
    return () => { removeEventListener('scroll', away, true); removeEventListener('resize', away) }
  }, [at, box])
  const open = (e: { currentTarget: HTMLElement }) => {
    const r = e.currentTarget.getBoundingClientRect(), right = innerWidth - r.right
    setAt(at ? null : r.bottom + 40 * items.length + 20 > innerHeight ? { bottom: innerHeight - r.top + 4, right } : { top: r.bottom + 4, right })
  }
  return <div className="menu" ref={box}><button className={button ? 'btn' : 'x'} aria-label={button ? undefined : label} aria-haspopup="menu" aria-expanded={!!at} onClick={open}>{button ?? '⋮'}</button>
    {at && <div className="pop fixed" role="menu" aria-label={label} style={at}>{items.map((i, n) => <button key={n} role="menuitem" className={i.bad ? 'dn' : undefined} onClick={() => { setAt(null); i.go() }}>{i.label}</button>)}</div>}</div>
}

/** Lines and switches that stand above the first box of a page. They are drawn over the part that scrolls, so they stay in view, and
 *  the page's first box and the Explain panel start on the same line. */
export const AboveSlot = createContext<HTMLElement | null>(null)
export function Above({ children }: { children: ReactNode }) {
  const slot = useContext(AboveSlot)
  return slot && createPortal(children, slot)
}
