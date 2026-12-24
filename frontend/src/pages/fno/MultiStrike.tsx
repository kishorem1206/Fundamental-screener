/** Open interest of chosen strikes over time: the most traded ones, any others, and named groups added up into one line. */
import { useCallback, useEffect, useState, type ReactNode } from 'react'
import type { Right } from './api'
import { Beside } from '../../insights/Explain'
import { useExplain } from '../../insights/useExplain'
import { useTime, type Within } from './charttools'
import { compact, day, shortDay, strike } from './format'
import { chainOf, colorOf, MOST, useStrikes } from './sets'
import { big, ends, inView, Loading, makeHover, TimeChart, TimeNav, TimeStrip, useTimeCharts, type Points, type SetSpec, type TimeLine } from './timecharts'
import { Card, Dialog, Menu, Seg } from './ui'

interface Pick { right: Right; strike: number; expiry: string }
interface Item { id: string; name: string; legs: Pick[]; group?: boolean }
interface Kept { own: Pick[]; groups: Item[] }

const ACTIVE = 3, KEY = 'fno:oi-strikes', NONE: Kept = { own: [], groups: [] }
const idOf = (p: Pick) => `${p.expiry} ${p.strike} ${p.right}`
const nameOf = (p: Pick) => `${shortDay(p.expiry)} ${strike(p.strike).replace(/,/g, '')} ${p.right}`
const item = (p: Pick): Item => ({ id: idOf(p), name: nameOf(p), legs: [p] })
const spec = (i: Item): SetSpec => ({ expiry: null, legs: i.legs.map(l => ({ ...l, lots: 1 })) })
const readAll = (): Record<string, Kept> => { try { return JSON.parse(localStorage.getItem(KEY) ?? '{}') } catch { return {} } }

/** Your own strikes and groups of one symbol, kept in this browser. Ended contracts drop out. */
function useKept(symbol: string, expiries: string[]) {
  const [all, setAll] = useState(readAll), live = (p: Pick) => expiries.includes(p.expiry), saved = all[symbol] ?? NONE
  const change = useCallback((next: Partial<Kept>) => setAll(() => {
    const was = readAll(), made = { ...was, [symbol]: { ...(was[symbol] ?? NONE), ...next } }
    try { localStorage.setItem(KEY, JSON.stringify(made)) } catch { /* private window: lasts until the page closes */ }
    return made
  }), [symbol])
  return [{ own: saved.own.filter(live), groups: saved.groups.map(g => ({ ...g, legs: g.legs.filter(live) })).filter(g => g.legs.length) }, change] as const
}

/** The three CE and the three PE strikes of the nearest expiry that traded most in the latest session. */
function useActive(symbol: string, expiry: string) {
  const [got, setGot] = useState<{ key: string; picks: Pick[] } | null>(null), key = symbol + expiry
  useEffect(() => {
    if (!expiry) return
    let on = true
    chainOf(symbol, expiry).then(c => {
      const top = (side: 'call' | 'put', right: Right) => c.rows.filter(r => r[side]?.volume).sort((a, b) => b[side]!.volume - a[side]!.volume).slice(0, ACTIVE).map(r => ({ right, strike: r.strike, expiry }))
      if (on) setGot({ key, picks: [...top('call', 'CE'), ...top('put', 'PE')] })
    }).catch(() => { if (on) setGot({ key, picks: [] }) }) // strikes can still be added by hand
    return () => { on = false }
  }, [symbol, expiry, key])
  return got?.key === key ? got.picks : null
}

function StrikePicker({ symbol, expiries, has, full, onPick }: { symbol: string; expiries: string[]; has: (p: Pick) => boolean; full: boolean; onPick: (p: Pick) => void }) {
  const [expiry, setExpiry] = useState(expiries[0] ?? ''), at = expiries.includes(expiry) ? expiry : expiries[0] ?? '', listed = useStrikes(symbol, at ? [at] : []), [chosen, setChosen] = useState<number | null>(null)
  const k = chosen != null && listed?.strikes.includes(chosen) ? chosen : listed?.atm ?? null
  return <div className="strike-pick"><select className="input" aria-label="Expiry" value={at} onChange={e => setExpiry(e.target.value)}>{expiries.map(e => <option key={e} value={e}>{day(e)}</option>)}</select>
    <select className="input" aria-label="Strike" value={k ?? ''} disabled={!listed} onChange={e => setChosen(+e.target.value)}>{(listed?.strikes ?? []).map(x => <option key={x} value={x}>{strike(x)}{x === listed?.atm ? ' (ATM)' : ''}</option>)}</select>
    {(['CE', 'PE'] as const).map(right => { const p = k == null ? null : { right, strike: k, expiry: at }, on = !!p && has(p); return <button key={right} type="button" className="btn mini" aria-pressed={on} disabled={!p || (!on && full)} onClick={() => p && onPick(p)} aria-label={`${on ? 'Remove' : 'Add'} ${strike(k)} ${right}`}>{right}</button> })}</div>
}

function GroupDialog({ symbol, expiries, edit, count, onSave, onClose }: { symbol: string; expiries: string[]; edit?: Item; count: number; onSave: (g: Item) => void; onClose: () => void }) {
  const [name, setName] = useState(edit?.name ?? `Group ${count + 1}`), [legs, setLegs] = useState<Pick[]>(edit?.legs ?? [])
  const flip = (p: Pick) => setLegs(legs.some(l => idOf(l) === idOf(p)) ? legs.filter(l => idOf(l) !== idOf(p)) : [...legs, p])
  const save = () => onSave({ id: edit?.id ?? 'g' + Math.random().toString(36).slice(2, 10), name: name.trim(), legs, group: true })
  return <Dialog title={edit ? 'Edit group' : 'New group'} onClose={onClose} foot={<><span className="grow" /><button className="btn" onClick={onClose}>Cancel</button><button className="btn dark" disabled={!name.trim() || !legs.length} onClick={save}>Save</button></>}>
    <p className="mut">The open interest of all its strikes is added up and drawn as one line.</p>
    <input className="input name-box" maxLength={40} value={name} onChange={e => setName(e.target.value)} aria-label="Group name" />
    <StrikePicker symbol={symbol} expiries={expiries} has={p => legs.some(l => idOf(l) === idOf(p))} full={legs.length >= MOST} onPick={flip} />
    {legs.length ? <ul className="levels">{legs.map(l => <li key={idOf(l)}><span className="grow">{nameOf(l)}</span><button className="x" aria-label={`Remove ${nameOf(l)}`} onClick={() => flip(l)}>×</button></li>)}</ul> : <p className="note">Choose a strike, then CE or PE. Up to {MOST}.</p>}
  </Dialog>
}

export function MultiStrike({ symbol, within, expiries, info, help }: { symbol: string; within: Within; expiries: string[]; info: ReactNode; help: ReactNode }) {
  const time = useTime(within), { every } = time, [hover] = useState(makeHover)
  const active = useActive(symbol, expiries[0] ?? ''), [kept, keep] = useKept(symbol, expiries), [price, setPrice] = useState<'spot' | 'future'>('spot')
  const [chosen, setTicked] = useState<{ symbol: string; slots: Record<string, number> } | null>(null), [form, setForm] = useState<{ edit?: Item } | null>(null)
  const busiest = (active ?? []).map(item), own = kept.own.map(item).filter(i => !busiest.some(b => b.id === i.id)), all = [...busiest, ...own, ...kept.groups]
  const first = [busiest.find(i => i.legs[0].right === 'CE'), busiest.find(i => i.legs[0].right === 'PE')]
  // A ticked line keeps its colour until it is unticked.
  const slots = chosen?.symbol === symbol ? chosen.slots : Object.fromEntries(first.flatMap((i, n) => (i ? [[i.id, n]] : [])))
  const on = all.filter(i => slots[i.id] != null), full = on.length >= MOST
  const put = (ids: string[], tick: boolean) => {
    const next = Object.fromEntries(Object.entries(slots).filter(([id]) => all.some(i => i.id === id) && (tick || !ids.includes(id))))
    if (tick) for (const id of ids) {
      const free = Array.from({ length: MOST }, (_, i) => i).find(i => !Object.values(next).includes(i))
      if (next[id] == null && free != null) next[id] = free
    }
    setTicked({ symbol, slots: next })
  }
  const addOwn = (p: Pick) => {
    const id = idOf(p)
    if (busiest.some(b => b.id === id)) put([id], slots[id] == null)
    else if (kept.own.some(o => idOf(o) === id)) { keep({ own: kept.own.filter(o => idOf(o) !== id) }); put([id], false) }
    else { keep({ own: [...kept.own, p] }); setTicked({ symbol, slots: { ...slots, [id]: Array.from({ length: MOST }, (_, i) => i).find(i => !Object.values(slots).includes(i)) ?? 0 } }) }
  }
  const saveGroup = (g: Item) => {
    const old = kept.groups.some(x => x.id === g.id), free = Array.from({ length: MOST }, (_, i) => i).find(i => !Object.values(slots).includes(i))
    keep({ groups: old ? kept.groups.map(x => (x.id === g.id ? g : x)) : [...kept.groups, g] })
    if (!old && free != null && !full) setTicked({ symbol, slots: { ...slots, [g.id]: free } })
    setForm(null)
  }
  const { d, lineOf, error } = useTimeCharts({ symbol, every, years: +time.years, strategies: on.map(spec), future_price: price === 'future' })
  const valuesOf = (i: Item): Points | null => { const l = lineOf(spec(i)); return l && l.ce_oi.map((ce, t) => { const pe = l.pe_oi[t]; return ce == null && pe == null ? null : (ce ?? 0) + (pe ?? 0) }) }
  const lines: TimeLine[] = on.flatMap(i => { const values = valuesOf(i); return values ? [{ name: i.name, color: colorOf(slots[i.id]), values }] : [] }), known = lines.some(l => l.values.some(v => v != null))
  const last = (d?.at.length ?? 0) - 1, span = d ? ends(time.span, d.at.length) : ([0, 0] as [number, number])
  useExplain('fno.oi.strikes', d?.at.length && known ? { symbol, every, years: +time.years, ...inView(time.span, d.at), lines: on.map(i => ({ name: i.group ? i.name : null, legs: i.legs })) } : null)
  const beside = d && (price === 'future' && d.future_price ? { name: `${symbol} future`, values: d.future_price, before: [], axis: true } : { name: symbol, values: d.spot, before: d.spot_before, axis: true })
  const row = (i: Item, extra?: ReactNode) => { const ticked = slots[i.id] != null, l = ticked ? lines.find(x => x.name === i.name)?.values[last] : null
    return <li key={i.id}><label className="check grow"><input type="checkbox" checked={ticked} disabled={!ticked && full} onChange={() => put([i.id], !ticked)} /><i className="swatch" style={{ background: ticked ? colorOf(slots[i.id]) : 'var(--neutral-soft)' }} />{i.name}</label>{l != null && <b>{compact(l)}</b>}{extra}</li> }
  const each = busiest.length > 0 && busiest.every(i => slots[i.id] != null)
  return <>
    <TimeNav every={every} onEvery={time.setEvery} within={within.on} d={d} span={time.span} onSpan={time.setSpan} years={time.years} onYears={time.setYears}>{info}</TimeNav>
    <Loading d={d} error={error} />
    <div className="oi-page">
      <Card label="Choices" className="oi-controls">
        <fieldset className="ctl-group"><legend>Most active strikes</legend>
          {active == null ? <p className="mut">Loading…</p> : !busiest.length ? <p className="mut">Nothing has traded in this expiry yet.</p> : <>
            <label className="check"><input type="checkbox" checked={each} disabled={!each && on.length + busiest.filter(i => slots[i.id] == null).length > MOST} onChange={() => put(busiest.map(i => i.id), !each)} />Select all</label>
            <ul className="strike-list">{busiest.map(i => row(i))}</ul></>}</fieldset>
        <fieldset className="ctl-group"><legend>Your strikes</legend>
          <StrikePicker key={symbol} symbol={symbol} expiries={expiries} has={p => slots[idOf(p)] != null || own.some(o => o.id === idOf(p))} full={full} onPick={addOwn} />
          <ul className="strike-list">{own.map(i => row(i, <button className="x" aria-label={`Remove ${i.name}`} onClick={() => addOwn(i.legs[0])}>×</button>))}</ul></fieldset>
        <fieldset className="ctl-group"><legend>Groups</legend><button className="link reset" onClick={() => setForm({})}>Add new</button>
          {kept.groups.length ? <ul className="strike-list">{kept.groups.map(g => row(g, <Menu label={`More for ${g.name}`} items={[{ label: 'Edit', go: () => setForm({ edit: g }) }, { label: 'Remove', bad: true, go: () => { put([g.id], false); keep({ groups: kept.groups.filter(x => x.id !== g.id) }) } }]} />))}</ul>
            : <p className="mut">Several strikes added up as one line.</p>}</fieldset>
        <p className="note">Most active means most traded in the latest session. Up to {MOST} lines at a time.</p>
      </Card>
      <div className="stack"><Beside><Card title="Open interest of the chosen strikes" sub={`In shares, on the left. The dashed line is ${beside?.name ?? symbol}, on the right.`} right={<>{help}<Seg blue label="Price line" value={price} onChange={setPrice} options={[{ id: 'spot', label: 'Spot' }, { id: 'future', label: 'Future', title: 'The nearest future' }]} /></>}>
        {d ? <TimeChart label="Multi-strike OI" at={d.at} span={span} hover={hover} lines={known ? lines : []} spot={beside!} format={compact} tick={big} height={400} zero waiting={!!d.loading && !lines.length}
          empty={on.length ? 'There is no open interest for this period.' : 'Tick a strike to draw it.'} /> : <p className="empty" style={{ minHeight: 400 }}>{error ? 'No figures to show yet.' : 'Loading…'}</p>}</Card></Beside></div>
    </div>
    {d && d.at.length > 0 && <TimeStrip d={d} span={time.span} onSpan={time.setSpan} hover={hover} />}
    {form && <GroupDialog symbol={symbol} expiries={expiries} edit={form.edit} count={kept.groups.length} onSave={saveGroup} onClose={() => setForm(null)} />}
  </>
}
