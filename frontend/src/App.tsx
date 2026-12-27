import DailyPage from "./pages/markets/daily/DailyPage";
import { GlanceDrawer, openGlance, useOpenOnPage, type PageFocus } from "./shared/components/StockGlance";
import { Suspense, lazy, useState, useEffect, useCallback, useLayoutEffect, useRef } from "react";
import { api } from "./api";
import type { FullAnalysis, Stock } from "./types";
import { type Section } from "./app/TopBar";
import { AppFrame } from "./daylight/AppFrame";
import { ExplainPanel } from "./insights/Explain";
import { SIDES, SideProvider, keepSides, readSides, sideOf, type Side } from "./daylight/WorkspaceSwitch";
import { useAuth } from "./app/auth";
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
import AssumptionsPage from "./pages/assumptions/AssumptionsPage";
import CombinedScore from "./pages/combined-score/CombinedScore";
import PortfolioApp from "./pages/portfolio/PortfolioApp";
import AdminPage from "./pages/admin/AdminPage";
import { JobsPage } from "./pages/jobs/JobsPage";
import { JobStatus } from "./pages/jobs/JobStatus";
import { StatusLine } from "./app/StatusLine";
import { setUsageSection, startUsage } from "./app/usage";
import { readParam, writeParams } from "./app/urlState";
import { onReturn, pushView } from "./app/pageState";
import { OpportunitiesPage } from "./pages/opportunities/OpportunitiesPage";
import { SetupsPage } from "./pages/setups/SetupsPage";
import TechnicalScreener from "./pages/technical/TechnicalScreener";
import AnalysisProgress from "./pages/full-analysis/AnalysisProgress";
import AnalysisDashboard from "./pages/full-analysis/AnalysisDashboard";

// the F&O side is an app of its own size, fetched when it is first opened
const FnoApp = lazy(() => import("./pages/fno/FnoApp"));

type Phase = "explore" | "progress" | "result";

const SECTIONS: Section[] = ["combined", "explore", "quick", "canslim", "stages", "trendlines", "opportunities", "technical", "setups", "assistant", "portfolio", "market", "macro", "daily", "fno", "assumptions", "admin", "jobs"];
// the page in the address bar (a reload opens it again); Zerodha's login sends people back to /?section=portfolio
const MOVED: Record<string, Section> = { setups: "setups", dashboard: "opportunities" };      // Technical Screener tabs that became pages: their old addresses
const initialSection = (): Section => {
  const s = readParam("section") as Section | null;
  return (s === "technical" && MOVED[readParam("tab") ?? ""]) || (s && SECTIONS.includes(s) ? s : "explore");
};
// the sub-page parameters that belong to one section, cleared when the user moves to another
const SECTION_PARAMS: Record<string, string[]> = { technical: ["tab", "symbol", "tf"], setups: ["setup", "setup_view"], market: ["market_tab"], daily: ["daily_view", "daily_list", "daily_on"], assistant: ["chat"], fno: ["fno", "fno_symbol", "fno_expiry", "fno_tab", "fno_strategy", "fno_portfolio"] };

export default function App() {
  // an analysis open at the reload opens again (its progress first, if it is still running)
  const [analysisId, setAnalysisId] = useState<string | null>(() => readParam("analysis"));
  const [analysis, setAnalysis] = useState<FullAnalysis | null>(null);
  const [recentAnalyses, setRecentAnalyses] = useState<FullAnalysis[]>([]);
  const [allStocks, setAllStocks] = useState<Stock[]>([]);
  const [startError, setStartError] = useState("");
  const [section, putSection] = useState<Section>(initialSection);
  // the Technical Screener's chart draws the whole screen (the Daylight design): no app header under it
  const [fullPage, setFullPage] = useState(false);
  useEffect(() => {
    const stale = Object.entries(SECTION_PARAMS).filter(([k]) => k !== section).flatMap(([, v]) => v);
    writeParams({ section, ...Object.fromEntries(stale.map((k) => [k, null])) });
  }, [section]);
  useEffect(() => { writeParams({ analysis: analysisId }); }, [analysisId]);

  /** Opens a page. To or from a Trading page it is a step the browser's Back returns from. */
  const at = useRef(section); at.current = section;
  const setSection = useCallback((next: Section) => {
    const own = (x: Section) => sideOf(x, readSides().side ?? "investing") === "trading";
    if (next !== at.current && (own(next) || own(at.current)))
      pushView({ section: next, ...Object.fromEntries(Object.entries(SECTION_PARAMS).filter(([k]) => k !== next).flatMap(([, v]) => v).map((k) => [k, null])) });
    putSection(next);
  }, []);
  useEffect(() => onReturn(() => { const s = initialSection(); if (s !== at.current) { setFocus(null); putSection(s); } }), []);

  const phase: Phase = analysis ? "result" : analysisId ? "progress" : "explore";

  // The side of the app: Investing, Trading or F&O (daylight/WorkspaceSwitch.tsx). The F&O pages show the owner's own positions.
  const isAdmin = useAuth().user.role === "admin";
  const sides = isAdmin ? SIDES.map((x) => x.id) : SIDES.map((x) => x.id).filter((x) => x !== "fno");
  const [side, setSide] = useState<Side>(() => sideOf(initialSection(), readSides().side ?? "investing"));
  const shown = phase === "explore" ? section : "explore";      // an open analysis is an Investing page
  useEffect(() => { if ((section === "fno" || section === "jobs") && !isAdmin) setSection("explore"); }, [section, isAdmin]);
  useEffect(() => {
    const now = sideOf(shown, side), kept = readSides();
    if (now !== side) setSide(now);
    keepSides({ side: now, left: { ...kept.left, [now]: { section: shown, analysis: analysisId } } });
  }, [shown, side, analysisId]);

  // Trading's own look (daylight/trading.css): the frame on that side, and the pages inside it; Portfolio keeps the app's
  useLayoutEffect(() => {
    const d = document.documentElement.dataset, on = side === "trading";
    if (on) d.side = "trading"; else delete d.side;
    if (on && shown !== "portfolio") d.ws = "trading"; else delete d.ws;
  }, [side, shown]);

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

  const pickSide = (next: Side) => {
    const left = readSides().left?.[next] ?? { section: SIDES.find((x) => x.id === next)!.first };
    handleBack();
    setSide(next);
    setSection(left.section);
    if (left.analysis) handleViewAnalysis(left.analysis);
  };
  useEffect(() => {      // a page asks for another one: the F&O links, and its button to Broker settings
    const go = (e: Event) => { handleBack(); setSection((e as CustomEvent<Section>).detail); };
    window.addEventListener("open-section", go);
    return () => window.removeEventListener("open-section", go);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // a stock opened on its own page from the "across the app" drawer
  const [focus, setFocus] = useState<PageFocus | null>(null);
  const onOpenOnPage = useCallback((f: PageFocus) => { handleBack(); setFocus(f); setSection(f.section); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  useOpenOnPage(onOpenOnPage);

  /** A page picked in the left menu: it opens as it is, not on the stock another page sent it. */
  const openSection = (next: Section) => { handleBack(); setFocus(null); setSection(next); };

  /** From an F&O stock to its last full analysis or its chart. One without an analysis opens the drawer, where it can be started. */
  const openStock = async (symbol: string, to: "analysis" | "chart") => {
    const stock = allStocks.find((x) => x.symbol === symbol && x.exchange === "NSE") ?? allStocks.find((x) => x.symbol === symbol);
    if (to === "chart") { onOpenOnPage({ section: "technical", stock_id: stock?.id ?? `NSE:${symbol}`, symbol, company_name: stock?.company_name ?? symbol, sector: stock?.sector ?? null, n: Date.now() }); return; }
    const id = stock?.id ?? `NSE:${symbol}`;
    const last = await api.stockGlance(id).then((g) => g.analysis).catch(() => null);
    if (last?.status === "COMPLETED") { setSection("explore"); handleViewAnalysis(last.id); } else openGlance(id);
  };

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
    <SideProvider value={{ side, pick: pickSide, sides }}>
      <GlanceDrawer onAnalyse={startFullAnalysis} />
      <AlertNotifier />
      <ExplainPanel />
      <StatusLine>
        <RunningAnalyses openId={analysisId} onOpenRunning={handleAnalysisStarted} onOpenFinished={handleViewAnalysis} />
        {isAdmin && <JobStatus hidden={phase === "explore" && section === "jobs"} onOpen={() => openSection("jobs")} />}
      </StatusLine>
      {/* Every page sits in the Daylight frame (daylight/AppFrame.tsx); the chart draws its own frame, so there the frame steps aside
          ("bare") without unmounting the page. */}
      <AppFrame section={section} onSection={openSection} allStocks={allStocks} onPick={handleTopBarPick}
                onBack={handleBack} showBack={phase !== "explore"} bare={phase === "explore" && (section === "fno" || (fullPage && section === "technical"))}>
        {startError && (
          <div className="dl-card" role="alert" style={{ padding: "12px 16px", color: "var(--dn-t)", background: "var(--dn-soft)" }}>{startError}</div>
        )}
        {phase === "explore" && section === "technical" && (
          <TechnicalScreener key={focus?.section === "technical" ? focus.n : 0} initialChart={focus?.section === "technical" ? focus : undefined}
                             onSection={openSection} onFullPage={setFullPage} />)}
        {phase === "explore" && section === "stages" && (
          <StageScreener key={focus?.section === "stages" ? focus.n : 0} onAnalyse={startFullAnalysis} initialStock={focus?.section === "stages" ? focus.stock_id : null} />)}
        {phase === "explore" && section === "trendlines" && (
          <TrendlinePage key={focus?.section === "trendlines" ? focus.n : 0} initialStock={focus?.section === "trendlines" ? focus : null} />)}
        {phase === "explore" && section === "opportunities" && <OpportunitiesPage />}
        {phase === "explore" && section === "setups" && <SetupsPage />}
        {phase === "explore" && section === "market" && <MarketStructurePage />}
        {phase === "explore" && section === "daily" && <DailyPage />}
        {phase === "explore" && section === "fno" && isAdmin && (
          <Suspense fallback={null}><FnoApp onStock={openStock} onAdmin={() => setSection("admin")} /></Suspense>)}
        {phase === "explore" && section === "portfolio" && <PortfolioApp />}
        {/* Always mounted, so a conversation is still there after the assistant opens another page. */}
        <div style={phase === "explore" && section === "assistant" ? { display: "flex", flexDirection: "column", flex: "1 1 0", minHeight: 0 } : { display: "none" }}>
          <AssistantPage active={phase === "explore" && section === "assistant"} allStocks={allStocks}
                         onPage={(next) => { handleBack(); setSection(next); }} onWatch={handleAnalysisStarted} onView={handleViewAnalysis} />
        </div>
        {phase === "explore" && section === "quick" && <QuickScreener onAnalyse={startFullAnalysis} totalStocks={allStocks.length} />}
        {phase === "explore" && section === "assumptions" && <AssumptionsPage />}
        {phase === "explore" && section === "combined" && <CombinedScore onAnalyse={startFullAnalysis} />}
        {phase === "explore" && section === "canslim" && <CanslimPage onAnalyse={startFullAnalysis} />}
        {phase === "explore" && section === "admin" && <AdminPage />}
        {phase === "explore" && section === "jobs" && isAdmin && <JobsPage />}
        {phase === "explore" && section === "macro" && <MacroPage />}
        {phase === "explore" && section === "explore" && (
          <ExploreView onAnalysisStarted={handleAnalysisStarted} recentAnalyses={recentAnalyses} onViewAnalysis={handleViewAnalysis} />
        )}
        {phase === "progress" && analysisId && <AnalysisProgress analysisId={analysisId} onComplete={handleAnalysisComplete} />}
        {phase === "result" && analysis && <AnalysisDashboard analysis={analysis} />}
      </AppFrame>
    </SideProvider>
  );
}
