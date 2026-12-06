// Opening a stock in the chart workspace from anywhere in the Technical Screener (detail panels, scanner rows).
// TechnicalScreener listens and switches to its Chart tab; a later phase lets any page do the same.
import type { ChartTf } from "./chartApi";

const EVENT = "technical-chart:open";
export interface OpenChart { symbol: string; tf?: ChartTf }

export function openTechnicalChart(symbol: string, tf?: ChartTf) {
  window.dispatchEvent(new CustomEvent<OpenChart>(EVENT, { detail: { symbol, tf } }));
}

export function onOpenTechnicalChart(handler: (o: OpenChart) => void): () => void {
  const listener = (e: Event) => handler((e as CustomEvent<OpenChart>).detail);
  window.addEventListener(EVENT, listener);
  return () => window.removeEventListener(EVENT, listener);
}
