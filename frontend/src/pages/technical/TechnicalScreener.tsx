import { useCallback, useEffect, useState } from "react";
import { OscillatorScreen } from "./components/MtfPage";
import { MACD_CONFIG, RSI_CONFIG } from "./mtfConfigs";
import { TVScreenerPage } from "./components/TVScreenerPage";
import { BollingerPage } from "./components/BollingerPage";
import { ElliottPage } from "./components/ElliottPage";
import { ChartTab } from "./chart/ChartTab";
import { onOpenTechnicalChart } from "./chart/open";
import type { SideId } from "./chart/shell/Bars";
import type { ChartTf } from "./chart/chartApi";
import { readParam, writeParams } from "../../app/urlState";
import { onReturn, pushView } from "../../app/pageState";
import type { PageFocus } from "../../shared/components/StockGlance";
import type { Section } from "../../app/TopBar";
import "./technical.css";
import { Slot } from "../../daylight/AppFrame";

type Tab = "rsi" | "macd" | "bollinger" | "elliott" | "tv" | "chart";
const TABS: Tab[] = ["rsi", "macd", "bollinger", "elliott", "tv", "chart"];
const TAB_LABEL: Record<Tab, string> = { rsi: "RSI", macd: "MACD", bollinger: "Bollinger", elliott: "Elliott Wave", tv: "TradingView", chart: "Chart" };
const TAB_TITLE: Record<Tab, string> = {
  rsi: "RSI momentum and divergence, every timeframe.",
  macd: "MACD crosses and momentum, every timeframe.", bollinger: "Bollinger Bands across ten timeframes.",
  elliott: "Where each stock's wave is, where the next could go, and where the count fails.", tv: "TradingView's screener, inside the app.",
  chart: "One stock, every timeframe.",
};
const TAB_NOTE: Record<Tab, string> = {
  rsi: "RSI 14 with 60 as the momentum line, and divergences, from monthly to 5-minute. Scored for alignment across timeframes.",
  macd: "MACD 12/26/9 signal-line and zero-line crosses and histogram momentum, from monthly to 5-minute. Scored for alignment across timeframes.",
  bollinger: "Squeezes, breakouts, pullbacks and band rides from monthly to 5-minute. Scored for alignment across timeframes.",
  elliott: "Elliott Wave counts with Fibonacci built in, on 1M, 1W, 1D, 4H and 1H: a primary count with alternates, its Fibonacci zone and the price where it fails. Counts are interpretations, not facts.",
  tv: "Filters and columns from TradingView's own screener.",
  chart: "Candles from NSE (recorded every minute while the market is open) with Yahoo filling older days; each candle shows its source. Prices are adjusted for splits and bonuses only.",
};

export default function TechnicalScreener({ initialChart, onSection, onFullPage }: {
  /** a stock another page opened in the chart */
  initialChart?: Pick<PageFocus, "symbol" | "tf" | "side">;
  /** the app's pages: the chart page has its own left menu (Daylight) */
  onSection?: (s: Section) => void;
  /** the chart page draws the whole screen; the app hides its own header while it is open */
  onFullPage?: (full: boolean) => void;
} = {}) {
  // tab, stock and timeframe live in the address bar, so a reload comes back to the same view
  const [tab, putTab] = useState<Tab>(() => initialChart ? "chart" : (TABS.includes(readParam("tab") as Tab) ? readParam("tab") as Tab : "rsi"));
  const [chartSymbol, setChartSymbol] = useState(() => initialChart?.symbol ?? readParam("symbol") ?? "RELIANCE");
  const [chartTf, setChartTf] = useState<ChartTf>(() => initialChart?.tf ?? (readParam("tf") as ChartTf | null) ?? "1D");
  // another tab, or a stock's chart, is a step the browser's Back returns from
  const setTab = useCallback((t: Tab) => { pushView({ tab: t, ...(t === "chart" ? {} : { symbol: null, tf: null }) }); putTab(t); }, []);
  useEffect(() => onReturn(() => {
    if (readParam("section") && readParam("section") !== "technical") return;
    const t = readParam("tab") as Tab;
    putTab(TABS.includes(t) ? t : "rsi");
    if (t === "chart") { if (readParam("symbol")) setChartSymbol(readParam("symbol")!); if (readParam("tf")) setChartTf(readParam("tf") as ChartTf); }
  }), []);
  useEffect(() => { writeParams(tab === "chart" ? { tab, symbol: chartSymbol, tf: chartTf } : { tab, symbol: null, tf: null }); }, [tab, chartSymbol, chartTf]);
  const [chartSide, setChartSide] = useState<{ side: SideId | null; n: number }>({ side: initialChart?.side ?? null, n: 0 });
  useEffect(() => onOpenTechnicalChart(({ symbol, tf, side }) => {
    pushView({ tab: "chart", symbol, tf: tf ?? null });
    setChartSymbol(symbol); if (tf) setChartTf(tf); putTab("chart");
    if (side) setChartSide((x) => ({ side, n: x.n + 1 }));
  }), []);
  useEffect(() => { onFullPage?.(tab === "chart"); return () => onFullPage?.(false); }, [tab, onFullPage]);
  // the chart is its own page (the Daylight design): the left menu, top bar and tabs are part of it
  if (tab === "chart") {
    return <ChartTab symbol={chartSymbol} tf={chartTf} onSymbol={setChartSymbol} onTf={setChartTf} initialSide={chartSide}
                     tabs={TABS.map((t) => ({ id: t, label: TAB_LABEL[t] }))} onTab={(t) => setTab(t as Tab)} onSection={(s) => onSection?.(s)} />;
  }
  // every other tab sits in the app's Daylight frame: the tabs go in its tabs row, the title and the long note in the page's info button
  return (
    <>
      <Slot name="tabs">
        <div role="tablist" aria-label="Technical screener" className="dl-seg dl-seg-card">
          {TABS.map((t) => <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)}>{TAB_LABEL[t]}</button>)}
        </div>
      </Slot>
      <Slot name="info"><p style={{ fontWeight: 600 }}>{TAB_LABEL[tab]}: {TAB_TITLE[tab]}</p><p className="mut" style={{ marginTop: 4 }}>{TAB_NOTE[tab]}</p></Slot>
      {tab === "rsi" ? <OscillatorScreen key="rsi" config={RSI_CONFIG} />
        : tab === "macd" ? <OscillatorScreen key="macd" config={MACD_CONFIG} />
        : tab === "bollinger" ? <div style={{ display: "contents" }}><BollingerPage /></div>
        : tab === "elliott" ? <ElliottPage />
        : <TVScreenerPage />}
    </>
  );
}
