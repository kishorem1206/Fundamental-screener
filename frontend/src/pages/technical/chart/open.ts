// Opening a stock in the chart workspace from anywhere in the Technical Screener (detail panels, scanner rows).
// TechnicalScreener listens and switches to its Chart tab; a later phase lets any page do the same.
import type { ChartTf } from "./chartApi";
import type { SideId } from "./shell/Bars";

const EVENT = "technical-chart:open";
export interface OpenChart { symbol: string; tf?: ChartTf; side?: SideId }

/** `side`: a panel to open with the chart (the Elliott detail opens the Elliott panel and its overlay) */
export function openTechnicalChart(symbol: string, tf?: ChartTf, side?: SideId) {
  window.dispatchEvent(new CustomEvent<OpenChart>(EVENT, { detail: { symbol, tf, side } }));
}

export function onOpenTechnicalChart(handler: (o: OpenChart) => void): () => void {
  const listener = (e: Event) => handler((e as CustomEvent<OpenChart>).detail);
  window.addEventListener(EVENT, listener);
  return () => window.removeEventListener(EVENT, listener);
}
