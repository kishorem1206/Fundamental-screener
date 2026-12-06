// One chart of the layout: its candles, indicators, drawings, comparison and patterns. The active cell puts its
// controls in the shared bars above the grid and its side panel beside it (portals), so every chart keeps its own
// state while only one set of controls is on screen.
import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import type { Time, UTCTimestamp } from "lightweight-charts";
import { ChartWorkspace } from "../ChartWorkspace";
import { INTRADAY_TFS, getIndices, getSector, isIndex, type CellState, type ChartCandle, type IndexInfo } from "../chartApi";
import { DrawingBar } from "../drawings/DrawingBar";
import { useDrawings } from "../drawings/useDrawings";
import type { ChartHandle } from "../engine/ChartView";
import { IndicatorMenu } from "../indicators/IndicatorMenu";
import { useIndicatorLayer } from "../indicators/useIndicatorLayer";
import { MtfPanel } from "../MtfPanel";
import { PatternsPanel } from "../patterns/PatternsPanel";
import { usePatterns, type PatternPrefs } from "../patterns/usePatterns";
import { SectorPanel } from "../sector/SectorPanel";
import { useCompare } from "../sector/useCompare";

export type Side = "mtf" | "patterns" | "sector" | null;
export interface CrosshairEvent { t: number | null; from: number }
export type CrosshairBus = Set<(e: CrosshairEvent) => void>;

interface Props {
  index: number; cell: CellState; active: boolean; grid: number;
  onActivate: () => void; onChange: (patch: Partial<CellState>) => void;
  side: Side; setSide: (s: Side) => void; prefs: PatternPrefs; setPrefs: (p: PatternPrefs) => void;
  barEl: HTMLElement | null; subEl: HTMLElement | null; sideEl: HTMLElement | null;
  replayT: number | null; onCandles: (c: ChartCandle[]) => void; picking: boolean; onPick: (t: number) => void;
  bus: CrosshairBus; syncCrosshair: boolean;
}

const selectStyle = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" } as const;

export function ChartCell({ index, cell, active, grid, onActivate, onChange, side, setSide, prefs, setPrefs, barEl, subEl, sideEl,
                            replayT, onCandles, picking, onPick, bus, syncCrosshair }: Props) {
  const { symbol, tf, specs, compare } = cell;
  const [handle, setHandle] = useState<ChartHandle | null>(null);
  const errors = useIndicatorLayer(handle, symbol, tf, specs);
  const dr = useDrawings(handle, symbol, tf, active ? replayT : null);
  const cmp = useCompare(handle, symbol, tf, compare);
  const pat = usePatterns(handle, symbol, tf, active && side === "patterns", prefs);
  const intraday = INTRADAY_TFS.includes(tf);
  const replaying = active && replayT !== null;

  const [indices, setIndices] = useState<IndexInfo[]>([]);
  const [sectorIndex, setSectorIndex] = useState<string | null>(null);
  useEffect(() => { if (active) getIndices().then((r) => setIndices(r.indices)).catch(() => {}); }, [active]);
  useEffect(() => { setSectorIndex(null); if (active) getSector(symbol).then((r) => setSectorIndex(r.sector_index)).catch(() => {}); }, [symbol, active]);
  // an index has daily candles only: opening one on an intraday timeframe switches to 1D
  useEffect(() => { if (isIndex(symbol) && INTRADAY_TFS.includes(tf)) onChange({ tf: "1D" }); }, [symbol, tf]);   // eslint-disable-line react-hooks/exhaustive-deps

  // crosshair sync: another chart's pointer time, shown here on the candle that contains it
  useEffect(() => {
    if (!handle) return;
    const fn = (e: CrosshairEvent) => {
      if (e.from === index) return;
      const cs = handle.candles;
      let k = -1;
      if (e.t !== null) for (let j = cs.length - 1; j >= 0; j--) if (cs[j].t <= e.t) { k = j; break; }
      try {
        if (k < 0) handle.chart.clearCrosshairPosition();
        else handle.chart.setCrosshairPosition(cs[k].c, cs[k].t as UTCTimestamp, handle.main);
      } catch { /* chart rebuilding */ }
    };
    bus.add(fn);
    return () => { bus.delete(fn); };
  }, [handle, index, bus]);

  // replay: pick the starting candle by clicking the chart
  useEffect(() => {
    if (!handle || !picking || !active) return;
    const fn = (p: { time?: Time }) => { if (p.time !== undefined) onPick(p.time as number); };
    handle.chart.subscribeClick(fn);
    return () => handle.chart.unsubscribeClick(fn);
  }, [handle, picking, active, onPick]);

  const controls = active && barEl ? createPortal(<>
    <IndicatorMenu specs={specs} onChange={(s) => onChange({ specs: s })} errors={errors} intraday={intraday} />
    <select value={compare ?? ""} onChange={(e) => onChange({ compare: e.target.value || null })} aria-label="Compare with" disabled={!cmp.available}
            title={cmp.available ? "Compare with an NSE index: rebased overlay and ratio line" : "Comparison uses daily index closes: choose 1D, 1W or 1M"}
            className="px-2 py-1.5 rounded text-sm max-w-[11rem]" style={selectStyle}>
      <option value="">Compare: off</option>
      {sectorIndex && <option value={sectorIndex}>Sector · {sectorIndex}</option>}
      <option value="Nifty 50">Nifty 50</option>
      <option value="Nifty 500">Nifty 500</option>
      <optgroup label="All NSE indices">{indices.map((i) => <option key={i.name} value={i.name}>{i.name}</option>)}</optgroup>
    </select>
    <button className="stage-pill" aria-pressed={side === "mtf"} onClick={() => setSide(side === "mtf" ? null : "mtf")} title="Multi-timeframe matrix">Timeframes</button>
    <button className="stage-pill" aria-pressed={side === "sector"} onClick={() => setSide(side === "sector" ? null : "sector")} title="Sector, index and peers">Sector</button>
    <button className="stage-pill" aria-pressed={side === "patterns"} onClick={() => setSide(side === "patterns" ? null : "patterns")} title="Candlestick and chart patterns">Patterns</button>
  </>, barEl) : null;

  const sub = active && subEl ? createPortal(<>
    <DrawingBar tool={dr.tool} setTool={dr.setTool} selected={dr.selected} update={dr.update} remove={dr.remove} tf={tf} count={dr.count} />
    {cmp.error && <span className="text-xs" style={{ color: "var(--accent-red)" }}>Compare: {cmp.error}</span>}
    {compare && cmp.data?.latest && !replaying && <span className="text-xs" style={{ color: "var(--text-secondary)" }}>vs {compare}: {cmp.data.latest.quadrant?.toLowerCase()} · RS {cmp.data.latest.rs_ratio?.toFixed(1)} / {cmp.data.latest.rs_momentum?.toFixed(1)} · 3M {cmp.data.latest.rel_3m ?? "—"}%</span>}
    {dr.note && <button className="text-xs" style={{ color: "var(--accent-red)" }} onClick={dr.clearNote}>{dr.note} ✕</button>}
  </>, subEl) : null;

  const today = replaying && (side === "mtf" || side === "sector")
    ? <p className="px-3 py-1 text-xs" style={{ color: "var(--accent-gold-bright)" }}>Replay: this panel shows today's reading, not the replay date's.</p> : null;
  const panel = side === "mtf" ? <MtfPanel symbol={symbol} tf={tf} onTf={(t) => onChange({ tf: t })} onClose={() => setSide(null)} />
    : side === "sector" ? <SectorPanel symbol={symbol} onSymbol={(s) => onChange({ symbol: s })} onClose={() => setSide(null)} />
    : side === "patterns" ? <PatternsPanel tf={tf} intraday={intraday} prefs={prefs} setPrefs={setPrefs} onClose={() => setSide(null)}
                                           all={pat.data?.candlestick ?? []} candles={pat.candles} charts={pat.charts} note={pat.data?.note ?? ""}
                                           error={pat.error} errors={pat.data?.errors} selected={pat.selected} select={pat.setSelected} focus={pat.focus} />
    : null;
  const sidePanel = active && sideEl && panel ? createPortal(<>{today}{panel}</>, sideEl) : null;

  return (
    <div className="flex min-h-0 min-w-0 flex-col" onPointerDownCapture={active ? undefined : onActivate} aria-label={`Chart ${index + 1}`}
         style={grid > 1 ? { outline: active ? "2px solid rgba(var(--accent-gold-rgb),0.6)" : "1px solid var(--border-subtle)", outlineOffset: -1 } : undefined}>
      <ChartWorkspace compact={grid > 1} symbol={symbol} tf={tf} onSymbol={(s) => onChange({ symbol: s })} onTf={(t) => onChange({ tf: t })}
                      onHandle={setHandle} type={cell.type} onType={(t) => onChange({ type: t })}
                      replayT={active ? replayT : null} onCandles={active ? onCandles : undefined}
                      onUserHover={syncCrosshair ? (t) => bus.forEach((fn) => fn({ t, from: index })) : undefined} />
      {controls}{sub}{sidePanel}
    </div>
  );
}
