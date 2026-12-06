// Technical Screener → Chart. Holds the open stock and timeframe; later phases add indicators, drawings and layouts.
import { ChartWorkspace } from "./ChartWorkspace";
import type { ChartTf } from "./chartApi";

export function ChartTab({ symbol, tf, onSymbol, onTf }: { symbol: string; tf: ChartTf; onSymbol: (s: string) => void; onTf: (tf: ChartTf) => void }) {
  return <ChartWorkspace symbol={symbol} tf={tf} onSymbol={onSymbol} onTf={onTf} />;
}
