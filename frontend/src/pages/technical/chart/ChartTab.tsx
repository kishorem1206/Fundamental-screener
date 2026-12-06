// Technical Screener → Chart. Holds the open stock, timeframe, indicators (the active list is kept in the browser like
// the screeners' own settings; named templates are saved per user) and the drawing tools (drawings saved per user).
import { useEffect, useState } from "react";
import { getIndices, getSector, isIndex, type IndexInfo } from "./chartApi";
import { SectorPanel } from "./sector/SectorPanel";
import { useCompare } from "./sector/useCompare";
import { ChartWorkspace } from "./ChartWorkspace";
import { INTRADAY_TFS, type ChartTf, type IndicatorSpec } from "./chartApi";
import { DrawingBar } from "./drawings/DrawingBar";
import { useDrawings } from "./drawings/useDrawings";
import type { ChartHandle } from "./engine/ChartView";
import { IndicatorMenu } from "./indicators/IndicatorMenu";
import { MtfPanel } from "./MtfPanel";
import { PatternsPanel } from "./patterns/PatternsPanel";
import { loadPrefs, savePrefs, usePatterns, type PatternPrefs } from "./patterns/usePatterns";
import { useIndicatorLayer } from "./indicators/useIndicatorLayer";

const KEY = "chart_indicators_v1";
const load = (): IndicatorSpec[] => { try { return JSON.parse(localStorage.getItem(KEY) || "[]"); } catch { return []; } };

export function ChartTab({ symbol, tf, onSymbol, onTf }: { symbol: string; tf: ChartTf; onSymbol: (s: string) => void; onTf: (tf: ChartTf) => void }) {
  const [handle, setHandle] = useState<ChartHandle | null>(null);
  const [specs, setSpecs] = useState<IndicatorSpec[]>(load);
  useEffect(() => { localStorage.setItem(KEY, JSON.stringify(specs)); }, [specs]);
  const errors = useIndicatorLayer(handle, symbol, tf, specs);
  const dr = useDrawings(handle, symbol, tf);
  const [side, setSide] = useState<"mtf" | "patterns" | "sector" | null>("mtf");
  const [against, setAgainst] = useState<string | null>(null);
  const [indices, setIndices] = useState<IndexInfo[]>([]);
  const [sectorIndex, setSectorIndex] = useState<string | null>(null);
  useEffect(() => { getIndices().then((r) => setIndices(r.indices)).catch(() => {}); }, []);
  useEffect(() => { setSectorIndex(null); getSector(symbol).then((r) => setSectorIndex(r.sector_index)).catch(() => {}); }, [symbol]);
  const cmp = useCompare(handle, symbol, tf, against);
  // an index has daily candles only: opening one on an intraday timeframe switches to 1D
  useEffect(() => { if (isIndex(symbol) && INTRADAY_TFS.includes(tf)) onTf("1D"); }, [symbol, tf, onTf]);
  const [prefs, setPrefsState] = useState<PatternPrefs>(loadPrefs);
  const setPrefs = (p: PatternPrefs) => { setPrefsState(p); savePrefs(p); };
  const pat = usePatterns(handle, symbol, tf, side === "patterns", prefs);
  const intraday = INTRADAY_TFS.includes(tf);
  return (
    <div className="flex flex-1 min-h-0 flex-col">
      <ChartWorkspace symbol={symbol} tf={tf} onSymbol={onSymbol} onTf={onTf} onHandle={setHandle}
                      toolbarExtra={<>
                        <IndicatorMenu specs={specs} onChange={setSpecs} errors={errors} intraday={intraday} />
                        <button className="stage-pill" aria-pressed={side === "mtf"} onClick={() => setSide(side === "mtf" ? null : "mtf")} title="Multi-timeframe matrix">Timeframes</button>
                        <select value={against ?? ""} onChange={(e) => setAgainst(e.target.value || null)} aria-label="Compare with" disabled={!cmp.available}
                                title={cmp.available ? "Compare with an NSE index: rebased overlay and ratio line" : "Comparison uses daily index closes: choose 1D, 1W or 1M"}
                                className="px-2 py-1.5 rounded text-sm max-w-[13rem]" style={{ background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" }}>
                          <option value="">Compare: off</option>
                          {sectorIndex && <option value={sectorIndex}>Sector · {sectorIndex}</option>}
                          <option value="Nifty 50">Nifty 50</option>
                          <option value="Nifty 500">Nifty 500</option>
                          <optgroup label="All NSE indices">{indices.map((i) => <option key={i.name} value={i.name}>{i.name}</option>)}</optgroup>
                        </select>
                        <button className="stage-pill" aria-pressed={side === "sector"} onClick={() => setSide(side === "sector" ? null : "sector")} title="Sector, index and peers">Sector</button>
                        <button className="stage-pill" aria-pressed={side === "patterns"} onClick={() => setSide(side === "patterns" ? null : "patterns")} title="Candlestick and chart patterns">Patterns</button>
                      </>}
                      sidePanel={side === "mtf" ? <MtfPanel symbol={symbol} tf={tf} onTf={onTf} onClose={() => setSide(null)} />
                        : side === "sector" ? <SectorPanel symbol={symbol} onSymbol={onSymbol} onClose={() => setSide(null)} />
                        : side === "patterns" ? <PatternsPanel tf={tf} intraday={intraday} prefs={prefs} setPrefs={setPrefs} onClose={() => setSide(null)}
                                                               all={pat.data?.candlestick ?? []} candles={pat.candles} charts={pat.charts} note={pat.data?.note ?? ""}
                                                               error={pat.error} errors={pat.data?.errors} selected={pat.selected} select={pat.setSelected} focus={pat.focus} />
                        : undefined}
                      subToolbar={<>
                        <DrawingBar tool={dr.tool} setTool={dr.setTool} selected={dr.selected} update={dr.update} remove={dr.remove} tf={tf} count={dr.count} />
                        {cmp.error && <span className="text-xs" style={{ color: "var(--accent-red)" }}>Compare: {cmp.error}</span>}
                        {against && cmp.data?.latest && <span className="text-xs" style={{ color: "var(--text-secondary)" }}>vs {against}: {cmp.data.latest.quadrant?.toLowerCase()} · RS {cmp.data.latest.rs_ratio?.toFixed(1)} / {cmp.data.latest.rs_momentum?.toFixed(1)} · 3M {cmp.data.latest.rel_3m ?? "—"}%</span>}
                        {dr.note && <button className="text-xs" style={{ color: "var(--accent-red)" }} onClick={dr.clearNote}>{dr.note} ✕</button>}
                      </>} />
    </div>
  );
}
