// Technical Screener → Chart. Holds the open stock, timeframe and the indicators on the chart (the active list is kept in
// the browser like the screeners' own settings; named templates are saved per user on the server).
import { useEffect, useState } from "react";
import { ChartWorkspace } from "./ChartWorkspace";
import { INTRADAY_TFS, type ChartTf, type IndicatorSpec } from "./chartApi";
import type { ChartHandle } from "./engine/ChartView";
import { IndicatorMenu } from "./indicators/IndicatorMenu";
import { useIndicatorLayer } from "./indicators/useIndicatorLayer";

const KEY = "chart_indicators_v1";
const load = (): IndicatorSpec[] => { try { return JSON.parse(localStorage.getItem(KEY) || "[]"); } catch { return []; } };

export function ChartTab({ symbol, tf, onSymbol, onTf }: { symbol: string; tf: ChartTf; onSymbol: (s: string) => void; onTf: (tf: ChartTf) => void }) {
  const [handle, setHandle] = useState<ChartHandle | null>(null);
  const [specs, setSpecs] = useState<IndicatorSpec[]>(load);
  useEffect(() => { localStorage.setItem(KEY, JSON.stringify(specs)); }, [specs]);
  const errors = useIndicatorLayer(handle, symbol, tf, specs);
  return (
    <ChartWorkspace symbol={symbol} tf={tf} onSymbol={onSymbol} onTf={onTf} onHandle={setHandle}
                    toolbarExtra={<IndicatorMenu specs={specs} onChange={setSpecs} errors={errors} intraday={INTRADAY_TFS.includes(tf)} />} />
  );
}
