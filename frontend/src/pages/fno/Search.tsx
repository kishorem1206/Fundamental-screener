import { useEffect, useRef, useState } from 'react'
import type { Underlying } from './api'
import { icons } from './icons'
import { useDismiss } from './ui'

export function Search({ names, onPick, hotkey }: { names: Underlying[]; onPick: (s: string) => void; hotkey?: boolean }) {
  const [text, setText] = useState('')
  const [open, setOpen] = useState(false)
  const [at, setAt] = useState(0)
  const input = useRef<HTMLInputElement>(null)
  const box = useDismiss(open, () => setOpen(false))
  useEffect(() => {
    if (!hotkey) return
    const key = (e: KeyboardEvent) => { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); input.current?.focus() } }
    addEventListener('keydown', key)
    return () => removeEventListener('keydown', key)
  }, [hotkey])
  const q = text.trim().toUpperCase()
  const found = names.filter(n => n.symbol.includes(q)).sort((a, b) => Number(b.symbol.startsWith(q)) - Number(a.symbol.startsWith(q))).slice(0, 8)
  const pick = (s: string) => { onPick(s); setText(''); setOpen(false); input.current?.blur() }
  const list = hotkey ? 'found' : 'found-too'
  return <div className="pill search" ref={box}>
    {icons.search}<input ref={input} value={text} placeholder="Find an index or stock" aria-label="Find an index or stock" role="combobox" aria-expanded={open} aria-controls={list} aria-activedescendant={open && found[at] ? `${list}-${at}` : undefined}
      onFocus={() => setOpen(true)} onChange={e => { setText(e.target.value); setAt(0); setOpen(true) }}
      onKeyDown={e => {
        if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); setAt(i => Math.min(Math.max(i + (e.key === 'ArrowDown' ? 1 : -1), 0), found.length - 1)) }
        else if (e.key === 'Enter' && found[at]) pick(found[at].symbol)
      }} />{hotkey && <kbd>⌘K</kbd>}
    {open && <div className="pop" id={list} role="listbox">{found.map((n, i) => <button key={n.symbol} id={`${list}-${i}`} role="option" aria-selected={i === at} onMouseEnter={() => setAt(i)} onClick={() => pick(n.symbol)}>
      {n.symbol}<span className="mut">{n.kind === 'index' ? 'Index' : 'Stock'}</span></button>)}{!found.length && <p className="empty">No F&O name matches “{text}”.</p>}</div>}
  </div>
}
