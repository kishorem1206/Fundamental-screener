/** Several option strategies compared over time, then the chosen one in detail: price, VWAP, each option and open interest. */
import { useExplain } from '../../insights/useExplain'
import { useMemo, useState, type ReactNode } from 'react'
import type { ChartLeg } from './api'
import { HEIGHT, lineFor, LookDialog, SetList, specs, useLook, useTime, type Within } from './charttools'
import { compact, num, signedPct, strike } from './format'
import { icons } from './icons'
import { colorOf, movedBy, MoveNote, nameOf, useSets } from './sets'
import { big, ends, inView, Loading, makeHover, plain, TimeChart, TimeNav, TimeStrip, useTimeCharts, type TimeLine } from './timecharts'
import { Card } from './ui'

const CHARTS = { several: 'Strategies compared' }
const priced = (v: number) => num(v), oi = (v: number) => compact(v), oiTick = (v: number, step: number) => big(v, step)

const Eyes = ({ items, off, onFlip }: { items: { id: string; name: string; color: string; hint?: string; no?: boolean }[]; off: string[]; onFlip: (id: string) => void }) =>
  <>{items.map(x => { const shown = !off.includes(x.id) && !x.no; return <button key={x.id} className={`btn eye ${shown ? '' : 'off'}`} aria-pressed={shown} disabled={x.no} title={x.hint} onClick={() => onFlip(x.id)}>{shown ? icons.eye : icons.hidden}<i style={{ background: x.color }} />{x.name}</button> })}</>

export default function Straddles({ symbol, within, onBuilder, info }: { symbol: string; within: Within; onBuilder: (legs: ChartLeg[]) => void; info: ReactNode }) {
  const [look, setLook] = useLook(), time = useTime(within), { every } = time
  const [hover] = useState(makeHover), [settings, setSettings] = useState(false), [narrow, setNarrow] = useState(false)
  const [first, setFirst] = useState<{ expiry?: string; atm: number | null }>({ atm: null })
  const [sets, change] = useSets(symbol, first.expiry, first.atm)
  const [picked, setPicked] = useState(''), [off, setOff] = useState<string[]>([]), [legsOn, setLegsOn] = useState<string[]>([])
  const { d, lineOf, error } = useTimeCharts({ symbol, every, years: +time.years, strategies: specs(sets) })
  useExplain('fno.straddles', !d?.at.length || d.loading ? null : { symbol, every, years: +time.years, strategies: specs(sets.filter(s => !s.hidden)), ...inView(time.span, d.at) })
  if (d && !first.expiry && d.atm) setFirst({ expiry: d.expiries[0], atm: d.atm })

  const chosen = sets.find(s => s.id === picked) ?? sets.find(s => !s.hidden) ?? sets[0], detail = chosen ? lineFor(lineOf, chosen) : null, own = chosen ? colorOf(chosen.slot) : ''
  const span = d ? ends(time.span, d.at.length) : ([0, 0] as [number, number]), spotOn = !look.noSpot.includes('several'), last = (d?.at.length ?? 0) - 1
  const flip = (list: string[], id: string) => (list.includes(id) ? list.filter(x => x !== id) : [...list, id])
  const spot = useMemo(() => d && { name: symbol, values: d.spot, before: d.spot_before }, [d, symbol])
  const lines = useMemo<TimeLine[]>(() => sets.filter(s => !s.hidden).flatMap(s => {
    const line = lineFor(lineOf, s)
    return line ? [{ name: nameOf(s), color: colorOf(s.slot), values: line.price, strong: s.id === chosen?.id, note: (i: number) => <><MoveNote v={movedBy(line, i)} />{!s.legs && line.strike[i] != null && <span className="mut">at {strike(line.strike[i])}</span>}</> }] : []
  }), [sets, lineOf, chosen?.id])
  // Colours the strategy itself does not use, so an option is never mistaken for the whole.
  const legNames = useMemo(() => {
    const free = Array.from({ length: 8 }, (_, i) => i).filter(i => i !== chosen?.slot).map(colorOf)
    return (chosen?.legs ?? [{ right: 'CE' }, { right: 'PE' }] as { right: string; strike?: number; expiry?: string }[]).map((l, i) => ({ id: `leg${i}`, name: l.strike ? `${strike(l.strike)} ${l.right}` : `ATM ${l.right}`, color: free[i % free.length] }))
  }, [chosen])
  const inside = useMemo<TimeLine[]>(() => (!detail ? [] : [
    ...(off.includes('price') ? [] : [{ name: 'Price', color: own, values: detail.price, note: (i: number) => <MoveNote v={movedBy(detail, i)} /> }]),
    ...(off.includes('vwap') || every === '1d' ? [] : [{ name: 'VWAP', color: own, values: detail.vwap, dash: '9 3 2 3' }]),
    ...legNames.flatMap((l, i) => (legsOn.includes(l.id) ? [{ name: `${l.name}${legNames.some((x, j) => j < i && x.name === l.name) ? ` (${i + 1})` : ''}`, color: l.color, values: detail.legs[i] }] : []))]), [detail, off, own, every, legNames, legsOn])
  const open = useMemo<TimeLine[]>(() => (!detail ? [] : [['ce', 'CE OI', 'var(--s1)', detail.ce_oi], ['pe', 'PE OI', 'var(--s2)', detail.pe_oi]] as const).flatMap(([id, name, color, values]) => (off.includes(id) || !values.some(v => v != null) ? [] : [{ name, color, values }])), [detail, off])
  const has = (r: string) => !chosen?.legs || chosen.legs.some(l => l.right === r)

  const plot = (label: string, what: TimeLine[], ready: boolean, empty: string, height: number, share?: boolean) => (d
    ? <TimeChart label={label} at={d.at} span={span} hover={hover} lines={what} spot={share && spotOn ? spot! : undefined} format={label === 'Open interest' ? oi : priced} tick={label === 'Open interest' ? oiTick : plain} height={height} waiting={!!d.loading && !ready} empty={empty} />
    : <p className="empty" style={{ minHeight: height }}>{error ? 'No figures to show yet.' : 'Loading…'}</p>)
  const tall = HEIGHT[look.size]
  const price = d?.spot[last], was = d?.spot_before[last]
  return <>
    <TimeNav every={every} onEvery={time.setEvery} within={within.on} d={d} span={time.span} onSpan={time.setSpan} years={time.years} onYears={time.setYears}>{info}<button className="btn" onClick={() => setSettings(true)}>{icons.gear}Settings</button></TimeNav>
    <Loading d={d} error={error} />
    <div className={`straddles ${narrow ? 'narrow' : ''}`}>
      <Card label="Strategies" className="set-card"><header><h2>Strategies</h2><button className="x" aria-expanded={!narrow} aria-label={narrow ? 'Show the strategy list' : 'Hide the strategy list'} onClick={() => setNarrow(!narrow)}>{narrow ? '»' : '«'}</button></header>
        {!narrow && <SetList symbol={symbol} sets={sets} change={change} d={d} lineOf={lineOf} onBuilder={onBuilder} picked={chosen?.id} onPick={setPicked}>
          <li className={spotOn ? '' : 'off'}><i className="dash" /><span className="what"><b>{symbol}</b><small>{num(price)} {price != null && was ? <span className={price >= was ? 'up' : 'dn'}>({signedPct(price / was - 1, 2)})</span> : null}</small></span>
            <button className="x" aria-pressed={spotOn} aria-label={`Show ${symbol}`} title={spotOn ? 'Hide' : 'Show'} onClick={() => setLook({ noSpot: flip(look.noSpot, 'several') })}>{spotOn ? icons.eye : icons.hidden}</button></li></SetList>}</Card>
      <div className="stack">
        <Card title={CHARTS.several} sub="Price per share. The highlighted one is broken down below.">{plot(CHARTS.several, lines, lines.length > 0, sets.some(s => !s.hidden) ? 'There are no prices for this period.' : 'Add or show a strategy to draw it.', tall, true)}</Card>
        {chosen && <Card title="Strategy details" sub={nameOf(chosen, true)} right={<Eyes off={[...off, ...legNames.filter(l => !legsOn.includes(l.id)).map(l => l.id)]} onFlip={id => (id.startsWith('leg') ? setLegsOn(flip(legsOn, id)) : setOff(flip(off, id)))}
          items={[{ id: 'price', name: 'Price', color: own }, { id: 'vwap', name: 'VWAP', color: own, no: every === '1d', hint: every === '1d' ? 'Needs prices within the day' : 'Average price paid since the day began, weighted by volume' }, ...legNames]} />}>
          {plot('Strategy details', inside, !!detail, detail && !inside.length ? 'Turn on a line above to draw it.' : 'There are no prices for this period.', tall)}</Card>}
        {chosen && <Card title="Open interest" sub={chosen.legs ? 'Contracts still open in this strategy’s strikes, in shares' : 'Contracts still open at the ATM strike, in shares. It jumps when that strike changes.'}
          right={<Eyes off={off} onFlip={id => setOff(flip(off, id))} items={[{ id: 'ce', name: 'CE OI', color: 'var(--s1)', no: !has('CE') }, { id: 'pe', name: 'PE OI', color: 'var(--s2)', no: !has('PE') }]} />}>
          {plot('Open interest', open, !!detail, detail && off.includes('ce') && off.includes('pe') ? 'Turn on a line above to draw it.' : 'There is no open interest for this period.', Math.round(tall * 0.75))}</Card>}
      </div>
    </div>
    {d && d.at.length > 0 && <TimeStrip d={d} span={time.span} onSpan={time.setSpan} hover={hover} />}
    {settings && <LookDialog look={look} change={setLook} charts={{}} onClose={() => setSettings(false)} />}
  </>
}
