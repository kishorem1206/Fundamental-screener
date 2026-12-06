// Technical Screener → Chart. Holds the open stock, timeframe, indicators (the active list is kept in the browser like
// the screeners' own settings; named templates are saved per user) and the drawing tools (drawings saved per user).
import { useEffect, useState } from "react";
import { ChartWorkspace } from "./ChartWorkspace";
import { INTRADAY_TFS, type ChartTf, type IndicatorSpec } from "./chartApi";
import { DrawingBar } from "./drawings/DrawingBar";
import { useDrawings } from "./drawings/useDrawings";
import type { ChartHandle } from "./engine/ChartView";
import { IndicatorMenu } from "./indicators/IndicatorMenu";
import { MtfPanel } from "./MtfPanel";
import { useIndicatorLayer } from "./indicators/useIndicatorLayer";

const KEY = "chart_indicators_v1";
const load = (): IndicatorSpec[] => { try { return JSON.parse(localStorage.getItem(KEY) || "[]"); } catch { return []; } };

export function ChartTab({ symbol, tf, onSymbol, onTf }: { symbol: string; tf: ChartTf; onSymbol: (s: string) => void; onTf: (tf: ChartTf) => void }) {
  const [handle, setHandle] = useState<ChartHandle | null>(null);
  const [specs, setSpecs] = useState<IndicatorSpec[]>(load);
  useEffect(() => { localStorage.setItem(KEY, JSON.stringify(specs)); }, [specs]);
  const errors = useIndicatorLayer(handle, symbol, tf, specs);
  const dr = useDrawings(handle, symbol, tf);
  const [mtf, setMtf] = useState(true);
  return (
    <div className="flex flex-1 min-h-0 flex-col">
      <ChartWorkspace symbol={symbol} tf={tf} onSymbol={onSymbol} onTf={onTf} onHandle={setHandle}
                      toolbarExtra={<>
                        <IndicatorMenu specs={specs} onChange={setSpecs} errors={errors} intraday={INTRADAY_TFS.includes(tf)} />
                        <button className="stage-pill" aria-pressed={mtf} onClick={() => setMtf(!mtf)} title="Multi-timeframe matrix">Timeframes</button>
                      </>}
                      sidePanel={mtf ? <MtfPanel symbol={symbol} tf={tf} onTf={onTf} onClose={() => setMtf(false)} /> : undefined}
                      subToolbar={<>
                        <DrawingBar tool={dr.tool} setTool={dr.setTool} selected={dr.selected} update={dr.update} remove={dr.remove} tf={tf} count={dr.count} />
                        {dr.note && <button className="text-xs" style={{ color: "var(--accent-red)" }} onClick={dr.clearNote}>{dr.note} ✕</button>}
                      </>} />
    </div>
  );
}
