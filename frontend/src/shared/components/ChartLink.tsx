// "Open in chart" from anywhere in the app (W1): switches to Technical Screener → Chart with this stock.
import { CandlestickChart } from "lucide-react";
import { openOnPage } from "./StockGlance";

export function openChart(symbol: string, stockId?: string) {
  openOnPage({ section: "technical", stock_id: stockId ?? symbol, symbol, company_name: "", sector: null });
}

export function ChartLink({ symbol, stockId, label = false }: { symbol: string; stockId?: string; label?: boolean }) {
  return (
    <button type="button" onClick={(e) => { e.stopPropagation(); openChart(symbol, stockId); }} title={`Open ${symbol} in the chart`} aria-label={`Open ${symbol} in the chart`}
            className={label ? "stage-pill flex items-center gap-1 text-xs" : "dl-ch inline-flex items-center align-middle ml-1 opacity-60 hover:opacity-100"}
            style={{ color: "var(--accent-gold-bright)" }}>
      <CandlestickChart size={label ? 13 : 14} />{label && "Open chart"}
    </button>
  );
}
