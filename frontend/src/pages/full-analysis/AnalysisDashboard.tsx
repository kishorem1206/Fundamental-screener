import DeepReportButton from "../../shared/components/DeepReportButton";
import { FnoLink } from "../../shared/components/FnoLink";
import { StockGlance } from "../../shared/components/StockGlance";
import DeepReportSection from "./tabs/DeepReportSection";
import { useState } from "react";
import { FileText, Download, Gauge, ShieldCheck, Database, Sparkles, IndianRupee, Landmark, Percent, ArrowLeftRight } from "lucide-react";
import type { FullAnalysis } from "../../types";
import type { PageId } from "../../insights/store";
import { useExplain } from "../../insights/useExplain";
import { api } from "../../api";
import KpiCard from "../../shared/charts/KpiCard";
import ScoreGauge from "../../shared/charts/ScoreGauge";
import OverviewSection from "./tabs/OverviewSection";
import SummarySection from "./tabs/SummarySection";
import FinancialsSection from "./tabs/FinancialsSection";
import ScoresSection from "./tabs/ScoresSection";
import SectorSection from "./tabs/SectorSection";
import BusinessModelCard from "../../shared/components/metrics/BusinessModelCard";
import PeerSection from "./tabs/PeerSection";
import RisksSection from "./tabs/RisksSection";
import NewsSection from "./tabs/NewsSection";
import CalendarSection from "./tabs/CalendarSection";
import AiSection from "./tabs/AiSection";
import ConcallSection from "./tabs/ConcallSection";
import CompanyKpis from "../../shared/components/CompanyKpis";
import PlIntelligenceSection from "./tabs/PlIntelligenceSection";
import BalanceSheetIntelligenceSection from "./tabs/BalanceSheetIntelligenceSection";
import CashFlowIntelligenceSection from "./tabs/CashFlowIntelligenceSection";
import QuarterlySection from "./tabs/QuarterlySection";
import BankRoeSection from "./tabs/BankRoeSection";
import EditorialReport from "./EditorialReport";
import { lastTrade, peName, priceName } from "./priceLabel";
import { StockDetail as FrameworkDetail } from "../combined-score/CombinedScore";
import { ResearchPanel } from "./research/ResearchCards";
import { CapitalQuality } from "../../shared/components/metrics/CapitalQuality";
import { ResultsMoves } from "../../shared/components/metrics/ResultsMoves";
import { ResultsOdds } from "../../shared/components/metrics/ResultsOdds";
import { YourRatios } from "../../shared/components/metrics/YourRatios";
import { fixed } from "../../shared/lib/display";

type Tab = "overview" | "company_kpis" | "stock_quality" | "editorial" | "deep_report" | "summary" | "financials" | "quarterly" | "bank_roe" | "pl_intelligence" | "balance_sheet_intelligence" | "cash_flow_intelligence" | "scores" | "sector" | "peers" | "risks" | "news" | "calendar" | "concall" | "ai";

const TABS: { key: Tab; label: string }[] = [
  { key: "overview", label: "Overview" },
  { key: "stock_quality", label: "Stock Quality" },
  { key: "editorial", label: "Editorial Report" },
  { key: "deep_report", label: "Deep Report" },
  { key: "summary", label: "Summary" },
  { key: "financials", label: "Financials" },
  { key: "quarterly", label: "Quarterly" },
  { key: "company_kpis", label: "Company KPIs" },
  { key: "bank_roe", label: "ROE & Valuation" },
  { key: "pl_intelligence", label: "P&L Intelligence" },
  { key: "balance_sheet_intelligence", label: "Balance Sheet" },
  { key: "cash_flow_intelligence", label: "Cash Flow" },
  { key: "scores", label: "Scores" },
  { key: "sector", label: "Sector" },
  { key: "peers", label: "Peers" },
  { key: "risks", label: "Risks & Catalysts" },
  { key: "news", label: "News" },
  { key: "calendar", label: "Calendar" },
  { key: "concall", label: "Concall" },
  { key: "ai", label: "AI Analysis" },
];

// ROE -> book value -> P/B modelling only makes sense for balance-sheet lenders.
const LENDER_SECTORS = new Set(["Banks", "NBFCs", "Housing Finance", "Microfinance", "Gold Loans"]);

// Tabs explained from here. The four with a consolidated or standalone choice, and the deep report, do it themselves once their
// figures are in. Stock Quality, Summary and AI Analysis have no summary.
const EXPLAINED: Partial<Record<Tab, PageId>> = {
  overview: "fa.overview", editorial: "fa.editorial", financials: "fa.financials", company_kpis: "fa.kpis", bank_roe: "fa.lender", scores: "fa.scores", sector: "fa.sector",
  peers: "fa.peers", risks: "fa.risks", news: "fa.news", calendar: "fa.calendar", concall: "fa.concall",
};

interface Props { analysis: FullAnalysis; }

export default function AnalysisDashboard({ analysis }: Props) {
  const [tab, setTab] = useState<Tab>("overview");
  const [generatingPdf, setGeneratingPdf] = useState(false);
  const [pdfReady, setPdfReady] = useState(analysis.report_available);

  const company = analysis.company_info;
  useExplain(tab === "stock_quality" && company?.symbol ? "fa.quality" : EXPLAINED[tab] ?? null, tab === "stock_quality" ? { symbol: company?.symbol } : { analysis_id: analysis.id });

  const scores = analysis.scores;
  const score = analysis.overall_score;
  const confidence = analysis.confidence_score;
  const dq = analysis.data_quality_score;
  // the rating and valuation view worked out from the score, not the language model's own
  const aiRating = scores?.overall_rating || analysis.ai_rating;
  const valRating = analysis.valuation_rating || scores?.valuation_view;

  const handleGeneratePdf = async () => {
    setGeneratingPdf(true);
    try {
      await api.generateReport(analysis.id);
      setPdfReady(true);
    } catch (e) {
      console.error(e);
    } finally {
      setGeneratingPdf(false);
    }
  };

  const ratingColor: Record<string, string> = {
    STRONG: "var(--accent-green)", GOOD: "var(--accent-gold)", FAIR: "var(--accent-yellow)", WEAK: "var(--accent-red)", POOR: "var(--accent-red)",
  };

  return (
    <div className="space-y-6 fade-in">
      {/* Company header */}
      <div className="card-rich p-6">
        <div className="flex flex-col xl:flex-row xl:items-center gap-6">
          {/* Company info */}
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-1">
              <span className="badge badge-blue text-xs">
                {company?.exchange}: {company?.symbol}
              </span>
              {company?.market_cap_category && (
                <span className="badge badge-gray text-xs">
                  {company.market_cap_category.replace("_", " ")}
                </span>
              )}
              {aiRating && (
                <span className="badge" style={{
                  color: ratingColor[aiRating] || "var(--text-secondary)",
                  background: `color-mix(in srgb, ${ratingColor[aiRating] || "var(--text-secondary)"} 9.4%, transparent)`,
                  border: `1px solid color-mix(in srgb, ${ratingColor[aiRating] || "var(--text-secondary)"} 20.8%, transparent)`,
                }}>{aiRating}{valRating ? ` · ${valRating}` : ""}</span>
              )}
            </div>
            <h1 className="text-2xl font-bold mt-1" style={{ color: "var(--text-primary)" }}>
              {company?.company_name || analysis.stock_id}
            </h1>
            <p className="text-sm mt-1" style={{ color: "var(--text-secondary)" }}>
              {company?.sector}
              {company?.industry ? ` · ${company.industry}` : ""}
            </p>
            {company?.symbol && <div className="mt-3 flex flex-wrap items-center gap-2">{!window.__EXPORT_BUNDLE__ && <DeepReportButton symbol={company.symbol} />}<FnoLink symbol={company.symbol} /></div>}
            {company?.current_price?.price != null && (
              <div className="flex items-baseline gap-2 mt-2 flex-wrap">
                <span className="text-xl font-bold tabular-nums" style={{ color: "var(--text-primary)" }}>
                  ₹{company.current_price.price.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </span>
                {company.current_price.change_pct != null && (
                  <span className="text-sm font-semibold tabular-nums"
                        style={{ color: company.current_price.change_pct >= 0 ? "var(--accent-green)" : "var(--accent-red)" }}>
                    {company.current_price.change_pct >= 0 ? "+" : ""}
                    {fixed(company.current_price.change_pct, 2)}%
                  </span>
                )}
                <span className="text-xs" style={{ color: "var(--text-dim)" }}>
                  {[priceName(company.current_price), lastTrade(company.current_price)].filter(Boolean).join(" · ")}
                </span>
              </div>
            )}
            {analysis.metrics?.data_years !== undefined && (
              <p className="text-xs mt-2" style={{ color: "var(--text-dim)" }}>
                {analysis.metrics.data_years} years of financial data
                {analysis.metrics.years_available?.length > 0
                  ? ` (${analysis.metrics.years_available[0]}–${analysis.metrics.years_available.at(-1)})`
                  : ""}
              </p>
            )}
          </div>

          <ScoreGauge value={score} />
        </div>

        {/* Live snapshot — price, market cap, P/E, 52-week range */}
        <div className="flex flex-wrap gap-3 mt-5">
          <KpiCard label="Price"
                   value={company?.current_price?.price != null ? `₹${company.current_price.price.toLocaleString("en-IN", { maximumFractionDigits: 2 })}` : "—"}
                   sub={company?.current_price?.change_pct != null ? `${company.current_price.change_pct >= 0 ? "+" : ""}${fixed(company.current_price.change_pct, 2)}% from the close before` : undefined}
                   icon={IndianRupee} accent={company?.current_price?.change_pct != null && company.current_price.change_pct >= 0 ? "var(--accent-green)" : "var(--accent-red)"} />
          <KpiCard label="Market Cap"
                   value={(() => {
                     const mc = company?.market_cap ?? analysis.metrics?.market_cap;
                     return mc != null ? `₹${(mc / 1e7).toLocaleString("en-IN", { maximumFractionDigits: 0 })} Cr` : "—";
                   })()}
                   sub={company?.market_cap_category?.replace(/_/g, " ") || undefined}
                   icon={Landmark} accent="var(--accent-gold)" />
          <KpiCard label="P/E (TTM)"
                   value={analysis.metrics?.pe_ratio != null ? `${fixed(analysis.metrics.pe_ratio, 1)}x` : "—"}
                   sub={peName(analysis.metrics)} icon={Percent} accent="var(--accent-yellow)" />
          <KpiCard label="52-Week Range"
                   value={company?.week52_low != null && company?.week52_high != null
                     ? `₹${fixed(company.week52_low, 0)}–₹${fixed(company.week52_high, 0)}` : "—"}
                   sub="NSE" icon={ArrowLeftRight} accent="var(--accent-sky)" />
        </div>

        {/* KPI row */}
        <div className="flex flex-wrap gap-3 mt-3">
          <KpiCard label="Confidence" value={confidence !== null ? `${fixed(confidence, 0)} of 100` : "—"}
                   sub="analysis confidence" icon={ShieldCheck} accent="var(--accent-gold-bright)" />
          <KpiCard label="Data Quality" value={dq !== null ? `${fixed(dq, 0)} of 100` : "—"}
                   sub="data completeness" icon={Database} accent="var(--accent-sky)" />
          <KpiCard label="AI Rating" value={aiRating || "—"} sub={valRating || undefined}
                   icon={Sparkles} accent={ratingColor[aiRating || ""] || "var(--text-secondary)"} />
          <KpiCard label="Overall Rating" value={scores?.overall_rating || "—"}
                   sub="composite score band" icon={Gauge} accent="var(--accent-gold)" />
        </div>

        {/* PDF buttons */}
        <div className="mt-5 pt-4 flex items-center gap-3 flex-wrap"
             style={{ borderTop: "1px solid var(--border-subtle)" }}>
          {pdfReady ? (
            <>
              <a href={api.getReportUrl(analysis.id)} target="_blank" rel="noreferrer"
                 className="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium"
                 style={{ background: "rgba(var(--accent-gold-rgb),0.15)", color: "var(--accent-gold-bright)",
                          border: "1px solid rgba(var(--accent-gold-rgb),0.3)", textDecoration: "none" }}>
                <FileText className="h-3.5 w-3.5" /> View Report
              </a>
              <a href={api.getReportUrl(analysis.id)} download
                 className="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium"
                 style={{ background: "rgba(var(--accent-gold-rgb),0.15)", color: "var(--accent-gold-bright)",
                          border: "1px solid rgba(var(--accent-gold-rgb),0.3)", textDecoration: "none" }}>
                <Download className="h-3.5 w-3.5" /> Download PDF
              </a>
            </>
          ) : (
            <button
              onClick={handleGeneratePdf}
              disabled={generatingPdf}
              className="px-4 py-2 rounded-lg text-sm font-medium"
              style={{ background: "var(--accent-gold)", color: "white", border: "none",
                       cursor: generatingPdf ? "not-allowed" : "pointer",
                       opacity: generatingPdf ? 0.7 : 1 }}>
              {generatingPdf ? "Generating PDF…" : "Generate PDF Report"}
            </button>
          )}
          {company?.symbol && (
            <a href={`/api/framework/${encodeURIComponent(company.symbol)}/integrated-report.pdf`} target="_blank" rel="noreferrer"
               title="One PDF: the Stock Quality framework, this editorial report and the deep report (when built)"
               className="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium"
               style={{ background: "rgba(var(--accent-green-rgb),0.15)", color: "var(--accent-green)", border: "1px solid rgba(var(--accent-green-rgb),0.3)", textDecoration: "none" }}>
              <FileText className="h-3.5 w-3.5" /> Integrated report (PDF)
            </a>
          )}
          <a href={api.getHtmlReportUrl(analysis.id)} download
             className="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium"
             style={{ background: "rgba(var(--accent-sky-rgb),0.15)", color: "var(--accent-sky)",
                      border: "1px solid rgba(var(--accent-sky-rgb),0.3)", textDecoration: "none" }}>
            <Download className="h-3.5 w-3.5" /> Download HTML
          </a>
          <span className="text-xs" style={{ color: "var(--text-dim)" }}>
            Analysis ID: {analysis.id}
          </span>
        </div>
      </div>

      {/* Tab navigation */}
      <div className="flex items-center gap-1 flex-wrap"
           style={{ borderBottom: "1px solid var(--border-subtle)", paddingBottom: "0" }}>
        {TABS.filter(({ key }) => key !== "bank_roe" || LENDER_SECTORS.has(analysis.sector_analysis?.sector_name ?? "")).map(({ key, label }) => (
          <button
            key={key}
            onClick={() => setTab(key)}
            className="tab-btn"
            style={{
              borderBottom: tab === key ? "2px solid var(--accent-gold)" : "2px solid transparent",
              borderRadius: "0",
              paddingBottom: "10px",
              color: tab === key ? "var(--accent-gold-bright)" : "var(--text-muted)",
            }}
          >
            {label}
          </button>
        ))}
      </div>

      {/* Tab content */}
      <div className="min-w-0">
        {tab === "overview" && <div className="card-rich p-4 mb-6"><StockGlance stockId={analysis.stock_id} hide={["analysis"]} /></div>}
        {tab === "overview" && <OverviewSection analysis={analysis} />}
        {tab === "overview" && <div className="mb-6"><CapitalQuality stockId={analysis.stock_id} parts={["moat", "margin"]} twoColumns /></div>}
        {tab === "overview" && <ResearchPanel stockId={analysis.stock_id} kind="overview" />}
        {tab === "editorial" && <EditorialReport analysis={analysis} />}
        {tab === "company_kpis" && company?.symbol && <CompanyKpis symbol={company.symbol} />}
        {tab === "summary" && <SummarySection analysis={analysis} />}
        {tab === "financials" && <FinancialsSection analysis={analysis} />}
        {tab === "financials" && <div className="mt-6"><YourRatios stockId={analysis.stock_id} /></div>}
        {tab === "deep_report" && <DeepReportSection analysis={analysis} />}
        {tab === "stock_quality" && company?.symbol && (
          <div className="card-rich overflow-hidden"><FrameworkDetail symbol={company.symbol} /></div>
        )}
        {tab === "quarterly" && <QuarterlySection analysis={analysis} />}
        {tab === "bank_roe" && <BankRoeSection analysis={analysis} />}
        {tab === "pl_intelligence" && <PlIntelligenceSection analysis={analysis} />}
        {tab === "balance_sheet_intelligence" && <BalanceSheetIntelligenceSection analysis={analysis} />}
        {tab === "cash_flow_intelligence" && <CashFlowIntelligenceSection analysis={analysis} />}
        {tab === "cash_flow_intelligence" && <div className="mt-6"><CapitalQuality stockId={analysis.stock_id} parts={["roiic", "capex", "gap"]} /></div>}
        {tab === "scores" && <ResearchPanel stockId={analysis.stock_id} kind="scores" />}
        {tab === "scores" && <ScoresSection analysis={analysis} />}
        {tab === "sector" && <div className="mb-4"><BusinessModelCard stockId={analysis.stock_id} /></div>}
        {tab === "sector" && <SectorSection analysis={analysis} />}
        {tab === "sector" && <div className="mt-4"><ResearchPanel stockId={analysis.stock_id} kind="sector" /></div>}
        {tab === "peers" && <PeerSection analysis={analysis} />}
        {tab === "risks" && <RisksSection analysis={analysis} />}
        {tab === "risks" && <div className="mt-4"><ResearchPanel stockId={analysis.stock_id} kind="risks" /></div>}
        {tab === "news" && <NewsSection analysis={analysis} />}
        {tab === "calendar" && <div className="mb-6 space-y-4"><ResultsMoves stockId={analysis.stock_id} /><ResultsOdds stockId={analysis.stock_id} /></div>}
        {tab === "calendar" && <CalendarSection analysis={analysis} />}
        {tab === "concall" && <ConcallSection analysis={analysis} />}
        {tab === "ai" && <AiSection analysis={analysis} />}
      </div>
    </div>
  );
}
