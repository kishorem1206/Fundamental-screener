import DailyPage from "./pages/markets/daily/DailyPage";
import { GlanceDrawer, useOpenOnPage, type PageFocus } from "./shared/components/StockGlance";
import { useState, useEffect, useCallback } from "react";
import { api } from "./api";
import type { FullAnalysis, Stock } from "./types";
import { type Section } from "./app/TopBar";
import { AppFrame } from "./daylight/AppFrame";
import CanslimPage from "./pages/canslim/CanslimPage";
import MacroPage from "./pages/markets/macro/MacroPage";
import StageScreener from "./pages/stage-screener/StageScreener";
import TrendlinePage from "./pages/trendlines/TrendlinePage";
import AssistantPage from "./pages/assistant/AssistantPage";
import MarketStructurePage from "./pages/markets/structure/MarketStructurePage";
import RunningAnalyses from "./app/RunningAnalyses";
import { AlertNotifier } from "./pages/technical/chart/alerts/AlertNotifier";
import QuickScreener from "./pages/quick-screener/QuickScreener";
import ExploreView from "./pages/full-analysis/ExploreView";
import AssumptionCenter from "./pages/assumptions/AssumptionCenter";
import CombinedScore from "./pages/combined-score/CombinedScore";
import PortfolioApp from "./pages/portfolio/PortfolioApp";
import AdminPage from "./pages/admin/AdminPage";
import { setUsageSection, startUsage } from "./app/usage";
import { readParam, writeParams } from "./app/urlState";
import TechnicalScreener from "./pages/technical/TechnicalScreener";
import AnalysisProgress from "./pages/full-analysis/AnalysisProgress";
import AnalysisDashboard from "./pages/full-analysis/AnalysisDashboard";

type Phase = "explore" | "progress" | "result";

const SECTIONS: Section[] = ["combined", "explore", "quick", "canslim", "stages", "trendlines", "technical", "assistant", "portfolio", "market", "macro", "daily", "assumptions", "admin"];
// the page in the address bar (a reload opens it again); Zerodha's login sends people back to /?section=portfolio
const initialSection = (): Section => { const s = readParam("section") as Section | null; return s && SECTIONS.includes(s) ? s : "explore"; };
// the sub-page parameters that belong to one section, cleared when the user moves to another
const SECTION_PARAMS: Record<string, string[]> = { technical: ["tab", "symbol", "tf"], assistant: ["chat"] };

export default function App() {
  // an analysis open at the reload opens again (its progress first, if it is still running)
  const [analysisId, setAnalysisId] = useState<string | null>(() => readParam("analysis"));
  const [analysis, setAnalysis] = useState<FullAnalysis | null>(null);
  const [recentAnalyses, setRecentAnalyses] = useState<FullAnalysis[]>([]);
  const [allStocks, setAllStocks] = useState<Stock[]>([]);
  const [startError, setStartError] = useState("");
  const [section, setSection] = useState<Section>(initialSection);
  // the Technical Screener's chart draws the whole screen (the Daylight design): no app header under it
  const [fullPage, setFullPage] = useState(false);
  useEffect(() => {
    const stale = Object.entries(SECTION_PARAMS).filter(([k]) => k !== section).flatMap(([, v]) => v);
    writeParams({ section, ...Object.fromEntries(stale.map((k) => [k, null])) });
  }, [section]);
  useEffect(() => { writeParams({ analysis: analysisId }); }, [analysisId]);

  const phase: Phase = analysis ? "result" : analysisId ? "progress" : "explore";

  useEffect(startUsage, []);
  useEffect(() => setUsageSection(phase === "explore" ? section : "analysis"), [phase, section]);

  const loadRecent = useCallback(async () => {
    try {
      const { analyses } = await api.getAnalyses();
      setRecentAnalyses(analyses.slice(0, 8));
    } catch {
      // silent
    }
  }, []);

  useEffect(() => {
    loadRecent();
    // 2000 comfortably covered the ~1610-company universe on 2026-09-17
    // (raised from the old 1000, which silently truncated the alphabetical
    // list before "P" — "pin" never matched "Pine Labs"). By 2026-09-28
    // the universe grew to 2624 active stocks (IPO-promotion backfill),
    // silently recreating the identical truncation bug here AND in
    // QuickScreener's coverage counter (`totalStocks={allStocks.length}`
    // in the JSX below) — that counter showed "2,624 of 2,000 stocks
    // scored" once every stock actually had a score. Raised to 5000, with
    // real headroom this time. Backend ceiling: routes/platform/stocks.py's
    // `list_stocks(limit: ... le=5000)`, raised to match.
    api.getStocks(undefined, 5000).then(({ stocks }) => setAllStocks(stocks)).catch(() => {});
  }, [loadRecent]);

  const handleAnalysisStarted = (id: string) => {
    setStartError("");
    setAnalysisId(id);
    setAnalysis(null);
  };

  const handleAnalysisComplete = async (id: string) => {
    try {
      const data = await api.getAnalysis(id);
      setAnalysis(data);
      loadRecent();
    } catch (e) {
      console.error("Failed to load analysis", e);
    }
  };

  const handleViewAnalysis = async (id: string) => {
    try {
      const data = await api.getAnalysis(id);
      setAnalysis(data);
      setAnalysisId(id);
    } catch { /* silent */ }
  };

  const handleBack = () => {
    setAnalysisId(null);
    setAnalysis(null);
    setStartError("");
    loadRecent();
  };

  // a stock opened on its own page from the "across the app" drawer
  const [focus, setFocus] = useState<PageFocus | null>(null);
  const onOpenOnPage = useCallback((f: PageFocus) => { handleBack(); setFocus(f); setSection(f.section); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  useOpenOnPage(onOpenOnPage);

  const startFullAnalysis = async (stockId: string) => {
    setStartError("");
    try {
      const { analysis_id } = await api.startAnalysis(stockId);
      handleAnalysisStarted(analysis_id);
    } catch (e: unknown) {
      setStartError(e instanceof Error ? e.message : "Failed to start analysis");
    }
  };

  const handleTopBarPick = async (stock: Stock) => {
    setStartError("");
    try {
      const { analysis_id } = await api.startAnalysis(stock.id);
      handleAnalysisStarted(analysis_id);
    } catch (e: unknown) {
      setStartError(e instanceof Error ? e.message : "Failed to start analysis");
    }
  };

  return (
    <>
      <GlanceDrawer onAnalyse={startFullAnalysis} />
      <AlertNotifier />
      <RunningAnalyses openId={analysisId} onOpenRunning={handleAnalysisStarted} onOpenFinished={handleViewAnalysis} />
      {/* Every page sits in the Daylight frame (daylight/AppFrame.tsx); the chart draws its own frame, so there the frame steps aside
          ("bare") without unmounting the page. */}
      <AppFrame section={section} onSection={(next) => { handleBack(); setSection(next); }} allStocks={allStocks} onPick={handleTopBarPick}
                onBack={handleBack} showBack={phase !== "explore"} bare={fullPage && phase === "explore" && section === "technical"}>
        {startError && (
          <div className="dl-card" role="alert" style={{ padding: "12px 16px", color: "var(--dn-t)", background: "var(--dn-soft)" }}>{startError}</div>
        )}
        {phase === "explore" && section === "technical" && (
          <TechnicalScreener key={focus?.section === "technical" ? focus.n : 0} initialChart={focus?.section === "technical" ? focus.symbol : undefined}
                             onSection={(next) => { handleBack(); setSection(next); }} onFullPage={setFullPage} />)}
        {phase === "explore" && section === "stages" && (
          <StageScreener key={focus?.section === "stages" ? focus.n : 0} onAnalyse={startFullAnalysis} initialStock={focus?.section === "stages" ? focus.stock_id : null} />)}
        {phase === "explore" && section === "trendlines" && (
          <TrendlinePage key={focus?.section === "trendlines" ? focus.n : 0} initialStock={focus?.section === "trendlines" ? focus : null} />)}
        {phase === "explore" && section === "market" && <MarketStructurePage />}
        {phase === "explore" && section === "daily" && <DailyPage />}
        {phase === "explore" && section === "portfolio" && <PortfolioApp />}
        {/* Always mounted, so a conversation is still there after the assistant opens another page. */}
        <div style={phase === "explore" && section === "assistant" ? { display: "flex", flexDirection: "column", flex: "1 1 0", minHeight: 0 } : { display: "none" }}>
          <AssistantPage active={phase === "explore" && section === "assistant"} allStocks={allStocks}
                         onPage={(next) => { handleBack(); setSection(next); }} onWatch={handleAnalysisStarted} onView={handleViewAnalysis} />
        </div>
        {phase === "explore" && section === "quick" && <QuickScreener onAnalyse={startFullAnalysis} totalStocks={allStocks.length} />}
        {phase === "explore" && section === "assumptions" && <AssumptionCenter />}
        {phase === "explore" && section === "combined" && <CombinedScore onAnalyse={startFullAnalysis} />}
        {phase === "explore" && section === "canslim" && <CanslimPage onAnalyse={startFullAnalysis} />}
        {phase === "explore" && section === "admin" && <AdminPage />}
        {phase === "explore" && section === "macro" && <MacroPage />}
        {phase === "explore" && section === "explore" && (
          <ExploreView onAnalysisStarted={handleAnalysisStarted} recentAnalyses={recentAnalyses} onViewAnalysis={handleViewAnalysis} />
        )}
        {phase === "progress" && analysisId && <AnalysisProgress analysisId={analysisId} onComplete={handleAnalysisComplete} />}
        {phase === "result" && analysis && <AnalysisDashboard analysis={analysis} />}
      </AppFrame>
    </>
  );
}
