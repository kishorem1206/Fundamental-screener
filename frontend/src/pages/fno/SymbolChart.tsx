/** Candles of one name by day, week or month, with open interest beside the prices. It takes only a symbol, so another chart can replace it. */
import { useMemo, useState } from 'react'
import { api, type DayCandle, type WatchAbout } from './api'
import { useLoad, usable } from './ChainInfo'
import { DayCandles } from './charts'
import { day, num, shortDay, signed, signedPct } from './format'
import { Seg } from './ui'

const SPANS = { '1m': 1, '3m': 3, '6m': 6, '1y': 12, '3y': 36, '5y': 60 } as const
type Span = keyof typeof SPANS
type Frame = 'D' | 'W' | 'M'
let kept = { frame: 'D' as Frame, span: '6m' as Span, oi: true }

export function SymbolChart({ symbol, height = 460 }: { symbol: string; height?: number }) {
  const [look, setLook] = useState(kept), set = (c: Partial<typeof kept>) => setLook(kept = { ...look, ...c })
  const got = useLoad<DayCandle[]>(s => api.candles(symbol, look.frame, s), symbol + look.frame), about = usable(useLoad<WatchAbout>(s => api.watchAbout(symbol, s), symbol)), all = usable(got)
  const rows = useMemo(() => {
    if (!all?.length) return []
    const from = new Date(all[all.length - 1][0]); from.setMonth(from.getMonth() - SPANS[look.span])
    const first = from.toISOString().slice(0, 10), some = all.filter(c => c[0] >= first)
    return some.length > 1 ? some : all.slice(-2)
  }, [all, look.span])
  const last = all?.[all.length - 1], before = all?.[all.length - 2]
  return <div className="stack symbol-chart"><div className="r wrap between">
    <div className="r wrap"><Seg blue label="Candle length" value={look.frame} onChange={frame => set({ frame })} options={[{ id: 'D', label: 'Day' }, { id: 'W', label: 'Week' }, { id: 'M', label: 'Month' }]} />
      <Seg label="Period" value={look.span} onChange={span => set({ span })} options={(Object.keys(SPANS) as Span[]).map(id => ({ id, label: id }))} /></div>
    <label className="check" title="Open interest at each strike of the nearest expiry, drawn at its price"><input type="checkbox" role="switch" checked={look.oi} onChange={e => set({ oi: e.target.checked })} />OI profile</label></div>
    {last && <p className="mut ohlc">{day(last[0])} <span>O <b>{num(last[1])}</b></span> <span>H <b>{num(last[2])}</b></span> <span>L <b>{num(last[3])}</b></span> <span>C <b>{num(last[4])}</b></span> {before && <b className={last[4] >= before[4] ? 'up' : 'dn'}>{signed(last[4] - before[4])} ({signedPct(last[4] / before[4] - 1, 2)})</b>}</p>}
    {!all ? <p className="empty">{typeof got === 'string' ? got : 'Loading the chart…'}</p> : <DayCandles label={`${symbol} candles`} candles={rows} height={height} profile={look.oi ? about?.oi : undefined} />}
    {look.oi && about && <p className="note">Bars on the right show open interest at each strike of the {shortDay(about.expiry)} expiry, CE in red and PE in green.</p>}</div>
}
