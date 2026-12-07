import { useEffect, useState } from "react";
import { MtfPage } from "./components/MtfPage";
import { MACD_CONFIG, RSI_CONFIG } from "./mtfConfigs";
import { TVScreenerPage } from "./components/TVScreenerPage";
import { BollingerPage } from "./components/BollingerPage";
import { OpportunityDashboard } from "./components/OpportunityDashboard";
import { ChartTab } from "./chart/ChartTab";
import { onOpenTechnicalChart } from "./chart/open";
import type { ChartTf } from "./chart/chartApi";
import { readParam, writeParams } from "../../app/urlState";
import "./technical.css";

type Tab = "dashboard" | "rsi" | "macd" | "bollinger" | "tv" | "chart";
const TABS: Tab[] = ["dashboard", "rsi", "macd", "bollinger", "tv", "chart"];
const TAB_LABEL: Record<Tab, string> = { dashboard: "Opportunities", rsi: "RSI", macd: "MACD", bollinger: "Bollinger", tv: "TradingView", chart: "Chart" };
const TAB_TITLE: Record<Tab, string> = {
  dashboard: "Today's technical shortlists.", rsi: "RSI momentum and divergence, every timeframe.",
  macd: "MACD crosses and momentum, every timeframe.", bollinger: "Bollinger Bands across ten timeframes.", tv: "TradingView's screener, inside the app.",
  chart: "One stock, every timeframe.",
};
const TAB_NOTE: Record<Tab, string> = {
  dashboard: "Every stock scanned automatically into five setups, each ranked its own way, with the reasons behind each name. Stocks worth researching, not buy or sell calls.",
  rsi: "RSI 14 with 60 as the momentum line, and divergences, from monthly to 5-minute. Scored for alignment across timeframes.",
  macd: "MACD 12/26/9 signal-line and zero-line crosses and histogram momentum, from monthly to 5-minute. Scored for alignment across timeframes.",
  bollinger: "Squeezes, breakouts, pullbacks and band rides from monthly to 5-minute. Scored for alignment across timeframes.",
  tv: "Filters and columns from TradingView's own screener.",
  chart: "Candles from NSE (recorded every minute while the market is open) with Yahoo filling older days; each candle shows its source. Prices are adjusted for splits and bonuses only.",
};

export default function TechnicalScreener({ initialChart }: { initialChart?: string } = {}) {
  // tab, stock and timeframe live in the address bar, so a reload comes back to the same view
  const [tab, setTab] = useState<Tab>(() => initialChart ? "chart" : (TABS.includes(readParam("tab") as Tab) ? readParam("tab") as Tab : "dashboard"));
  const [chartSymbol, setChartSymbol] = useState(() => initialChart ?? readParam("symbol") ?? "RELIANCE");
  const [chartTf, setChartTf] = useState<ChartTf>(() => (readParam("tf") as ChartTf | null) ?? "1D");
  useEffect(() => { writeParams(tab === "chart" ? { tab, symbol: chartSymbol, tf: chartTf } : { tab, symbol: null, tf: null }); }, [tab, chartSymbol, chartTf]);
  useEffect(() => onOpenTechnicalChart(({ symbol, tf }) => { setChartSymbol(symbol); if (tf) setChartTf(tf); setTab("chart"); }), []);
  return (
    <div className="technical-root overflow-hidden flex flex-col" style={{ height: "calc(100vh - var(--header-h, 65px))" }}>
      {/* Header: the app's eyebrow, title and pill tabs */}
      <header className="px-6 pt-5 pb-4 shrink-0" style={{ borderBottom: "1px solid var(--border-subtle)" }}>
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <p className="eyebrow">Technical Screener / {TAB_LABEL[tab]}</p>
          <p className="text-xs" style={{ color: "var(--text-dim)" }}>India · NSE · a research screen, not buy or sell calls</p>
        </div>
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold mb-1">{TAB_TITLE[tab]}</h1>
            <p className="text-sm" style={{ color: "var(--text-secondary)" }}>{TAB_NOTE[tab]}</p>
          </div>
          <div className="flex flex-wrap gap-2">
            {TABS.map((t) => <button key={t} className="stage-pill" aria-pressed={tab === t} onClick={() => setTab(t)}>{TAB_LABEL[t]}</button>)}
          </div>
        </div>
      </header>

      <div className="flex flex-1 min-h-0">
        {tab === "dashboard" ? <OpportunityDashboard />
          : tab === "rsi" ? <MtfPage key="rsi" config={RSI_CONFIG} />
          : tab === "macd" ? <MtfPage key="macd" config={MACD_CONFIG} />
          : tab === "bollinger" ? <BollingerPage />
          : tab === "chart" ? <ChartTab symbol={chartSymbol} tf={chartTf} onSymbol={setChartSymbol} onTf={setChartTf} />
          : <TVScreenerPage />}
      </div>
    </div>
  );
}
