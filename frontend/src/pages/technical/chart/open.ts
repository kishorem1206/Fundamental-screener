// Opening a stock in the chart workspace from anywhere: detail panels, scanner rows, the Opportunities page. While the
// Technical Screener is open it listens and switches to its Chart tab; from another page the app opens it there.
import { openOnPage } from "../../../shared/components/StockGlance";
import type { ChartTf } from "./chartApi";
import type { SideId } from "./shell/Bars";

const EVENT = "technical-chart:open";
let listening = 0;
export interface OpenChart { symbol: string; tf?: ChartTf; side?: SideId }

/** `side`: a panel to open with the chart (the Elliott detail opens the Elliott panel and its overlay) */
export function openTechnicalChart(symbol: string, tf?: ChartTf, side?: SideId) {
  if (!listening) { openOnPage({ section: "technical", stock_id: `NSE:${symbol}`, symbol, company_name: "", sector: null, tf, side }); return; }
  window.dispatchEvent(new CustomEvent<OpenChart>(EVENT, { detail: { symbol, tf, side } }));
}

export function onOpenTechnicalChart(handler: (o: OpenChart) => void): () => void {
  const listener = (e: Event) => handler((e as CustomEvent<OpenChart>).detail);
  window.addEventListener(EVENT, listener); listening += 1;
  return () => { window.removeEventListener(EVENT, listener); listening -= 1; };
}
