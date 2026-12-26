/**
 * Editorial Report — a long-form, cover-page narrative view of a completed
 * analysis, styled as an institutional research note (forest-green/gold
 * editorial palette). Same visual language for every sector: nothing here
 * is hand-written per company. Every displayed value is either read
 * directly off `FullAnalysis` (already-computed scores, sector metrics,
 * peers, risks, AI output) or a deterministic template built from those
 * real fields — never invented prose.
 *
 * Provenance discipline (2026-09-20, user's explicit instruction after a
 * reference report was found to contain fabricated per-hospital detail):
 * every figure carries a `ProvenanceTag` — REPORTED / CALCULATED /
 * BENCHMARK / AI · THIRD-PARTY / UNAVAILABLE — and a missing field renders
 * as "Not disclosed in supplied sources", never a guess. See the
 * Methodology section at the foot of the report for the legend and the
 * real source list (NSE/BSE/Screener.in/Yahoo Finance — this app's actual
 * ingestion pipeline, not an aspirational one).
 */
import ScoreExplained from "../../shared/components/metrics/ScoreExplained";
import WorkingCapitalMeasures from "../../shared/components/metrics/WorkingCapitalMeasures";
import { ConsistencyNote, CoreProfitShare, CoverageNote, DataQualityParts, FreeCashFlowNote, RANK_NOTE, RoceNote, OtherDuesNote, inrAxis, isNeutralWord, rankText, statusWord, targetText } from "../../shared/components/metrics/FigureNotes";
import { CASH_RATIO_NAME, CSR_WORDS, averageLabel, cashRatioSum, cashRatioYear, cumulativeLabel, growthOnRecordText, netDebtText } from "./statedFigures";
import { useEffect, useState } from "react";
import type {
  AIAnalysis, FullAnalysis, SectorMetric, PeerEntry, CompanySummaryResponse,
  PlIntelligence, BalanceSheetIntelligence, CashFlowIntelligence, QuarterlyIntelligence,
  BankRoeAnalysis, ConcallIntelligenceResponse, NewsItem, EarningsCalendarResponse,
  AnalystConsensusEntry, PricePoint, SalesMarginPoint, ValuationHistoryPoint, RoceHistoryPoint,
  PeerPerformanceSeries, Scores, ResearchContext,
} from "../../types";
import type { CreditRatings, RatingItem } from "../combined-score/types";
import { api } from "../../api";
import { coverPrice, lastTrade, multiplesNote, peName, peSources } from "./priceLabel";
import { dayIST, instant, timeIST } from "../../shared/lib/when";
import { peBenchmarkCell, peBenchmarkNote } from "./peBenchmark";
import { aiMethod, NOT_MEANINGFUL, basisWords, directionWords, readable as readableOr } from "./words";
import ComboTrendChart from "../../shared/charts/ComboTrendChart";
import TrendChart from "./TrendChart";
import WaterfallChart from "../../shared/charts/WaterfallChart";
import type { WaterfallStep } from "../../shared/charts/WaterfallChart";
import DonutChart from "../../shared/charts/DonutChart";
import type { DonutSlice } from "../../shared/charts/DonutChart";
import RadarScoreChart from "../../shared/charts/RadarScoreChart";
import PeerScatterChart from "../../shared/charts/PeerScatterChart";
import RebasedPerformanceChart from "../../shared/charts/RebasedPerformanceChart";
import {
  AcquisitionsCard, CyclicalityCard, FairValuesCard, Grid, IndustryCard, LensesCards, MacroCard, ManagementCard, OwnershipCard,
  ReturnsCard, SegmentsCard, TechnicalPositionCard, TrendTableCard, StatedFiguresCard, ValueChainCard, VariantProvider,
} from "./research/ResearchCards";
import { CATEGORY_COLORS, CHART, PEER_COLORS, PEER_DASHES, P, REPORT_LOOK, SCORE_LOOK, type Provenance } from "./report/design";
import { EDITORIAL_CSS, nameClass, pageFurniture } from "./report/styles";
import { ChartLegend, PAPER_BRIDGE, PAPER_COMBO, Amounts, keep, EditorialPriceChart, Mark, TableKey, LETTER, MetricCard, SectionHead, Sep, Tag } from "./report/parts";
import { fixed } from "../../shared/lib/display";

// Same "FY26" style axis labels + year->series conversion
// OverviewSection.tsx's own toSeries()/fyLabel() already use for the live
// dashboard's Sales & Margins / EPS & P/E charts — duplicated here (not
// imported) since that file's helpers are module-private, not exported.
function fyLabel(period: string): string {
  const year = period.slice(0, 4);
  return year ? `FY${year.slice(2)}` : period;
}
function toSeries<T extends { period: string }>(points: T[], key: keyof T): Record<string, number | null> {
  const out: Record<string, number | null> = {};
  for (const p of points) {
    const v = p[key];
    out[fyLabel(p.period)] = typeof v === "number" ? v : null;
  }
  return out;
}
// Same latest-common-year P&L bridge OverviewSection.tsx builds for its own
// Waterfall chart — duplicated for the same module-private reason above.
// Screener's table (₹ Cr) in rupees, so the waterfall's formatter is shared with the fallback.
function screenerPnlBridge(rows: SalesMarginPoint[]): WaterfallStep[] | null {
  const r = [...rows].reverse().find((p) => p.sales != null && p.operating_profit != null && p.net_profit != null);
  if (!r) return null;
  return [
    { label: "Revenue", value: r.sales! * 1e7 },
    { label: "EBITDA", value: r.operating_profit! * 1e7 },
    { label: "PAT", value: r.net_profit! * 1e7 },
  ];
}
function latestPnlBridge(m: FullAnalysis["metrics"]): WaterfallStep[] {
  if (!m?.revenue_series || !m?.ebitda_series || !m?.pat_series) return [];
  const years = Object.keys(m.revenue_series)
    .filter((y) => m.revenue_series[y] != null && m.ebitda_series[y] != null && m.pat_series[y] != null)
    .sort();
  const latest = years.at(-1);
  if (!latest) return [];
  return [
    { label: "Revenue", value: m.revenue_series[latest]! },
    { label: "EBITDA", value: m.ebitda_series[latest]! },
    { label: "PAT", value: m.pat_series[latest]! },
  ];
}

// Backs the "Margin trend" card's direction labels with real numbers —
// previously showed only "Volatile"/"Expansion"/etc. with nothing to
// substantiate it, leaving a reader unable to tell a mild wobble from a
// wide swing without cross-checking the chart above by eye.
function marginSeriesStats(series: Record<string, number>): { latest: number | null; min: number | null; max: number | null } {
  const periods = Object.keys(series).sort();
  if (periods.length === 0) return { latest: null, min: null, max: null };
  const values = periods.map((p) => series[p]);
  return { latest: series[periods[periods.length - 1]], min: Math.min(...values), max: Math.max(...values) };
}

const NA = "Not disclosed in supplied sources";
const FEW = 3;       // years or fewer: a chart of these is drawn small, with its name and key beside it
const BULLETS = 6;   // of each highlight list; the rest are on the Concall tab
const readable = (s: string | null | undefined): string => readableOr(s, NA);

function fmtNum(v: number | null | undefined, unit = "", digits = 2): string {
  if (v === null || v === undefined || Number.isNaN(v)) return NA;
  const u = unit.toLowerCase();
  if (u === "%") return `${fixed(v, 1)}%`;
  if (u === "x") return `${fixed(v, 2)}x`;
  if (u === "cr" || u === "inr cr") return `${v < 0 ? "−" : ""}₹${Math.abs(v).toLocaleString("en-IN", { maximumFractionDigits: 0 })} Cr`;
  if (u === "inr" || u === "rs") return `₹${v.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
  if (u === "count" || u === "units" || u === "days") {
    const rounded = Number.isInteger(v) ? v.toLocaleString("en-IN") : fixed(v, 2);
    return `${rounded}${u === "days" ? " days" : ""}`;
  }
  return `${fixed(v, digits)}${unit ? ` ${unit}` : ""}`;
}

// Same formatting as fmtNum, but "—" instead of the full "Not disclosed…"
// sentence for a missing value — used only in dense many-column comparison
// tables (sector-specific peer metrics), where repeating that sentence in
// most cells makes the table unreadable both on screen and (worse) in
// print, where narrow fixed-width columns wrap it mid-word. The table's own
// footnote explains what "—" means once, rather than per cell.
function fmtDense(v: number | null | undefined, unit = ""): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  return fmtNum(v, unit);
}

// The rating the backend works out from the score (scoring.py classify_overall_rating). The cover used to carry the language
// model's own rating beside a second scale of this page: JK Paper read "STRONG" next to "WATCH" (23 Dec 2026).
const RATING_WORDS: Record<string, string> = {
  STRONG: "A strong operator across most measured dimensions.",
  GOOD: "A good operator, with more strengths than gaps.",
  FAIR: "A fair operator, with real strengths and real gaps.",
  WEAK: "A business under pressure on several fronts.",
  POOR: "A business under material stress on the metrics measured here.",
};

function scoreBand(score: number | null, rating: string | null | undefined): { headline: string; band: string } {
  if (score === null) return { headline: "Scoring incomplete for this company.", band: "UNSCORED" };
  const band = rating && RATING_WORDS[rating] ? rating : score >= 80 ? "STRONG" : score >= 65 ? "GOOD" : score >= 50 ? "FAIR" : score >= 35 ? "WEAK" : "POOR";
  return { headline: RATING_WORDS[band], band };
}

const SCORE_DIMENSION_LABEL: Record<string, string> = {
  growth: "growth", profitability: "profitability", cash_flow: "cash flow",
  balance_sheet: "balance sheet", efficiency: "efficiency", valuation: "valuation",
};

// Joins two already-formatted display strings with " · " — collapses to
// just `a` when either side is the "Not disclosed…" placeholder, so two
// missing fields next to each other don't render as "Not disclosed in
// supplied sources · Not disclosed in supplied sources".
function pairText(a: string, b: string, sep = " · "): string {
  if (a === NA || b === NA) return a === NA ? b : a;
  return `${a}${sep}${b}`;
}

// Same "which years" pattern PlIntelligenceSection.tsx's own doublingLabel()
// already uses for the live dashboard tab — the editorial report's version
// omitted the actual FY-to-FY window, showing only the derived years-to-double
// figure with no way to see which two data points it was measured between.
function doublingLabel(d: { doubling_years: number | null; method: string | null; start_year?: number; end_year?: number }): string {
  if (d.doubling_years == null) return d.method === "TOO_FEW_YEARS" ? "Too few years on file" : "Not doubling";
  if (d.method === "EMPIRICAL" && d.start_year && d.end_year) {
    return `${fixed(d.doubling_years, 1)}y (FY${d.start_year} → FY${d.end_year})`;
  }
  const methodNote = d.method === "CAGR_THEORETICAL" ? " (est. from historical CAGR)" : "";
  return `${fixed(d.doubling_years, 1)}y${methodNote}`;
}

type FlagTone = "risk" | "watch" | "good" | "info";
const FLAG_TONE_COLOR: Record<FlagTone, string> = { risk: P.risk, watch: P.gold, good: P.green2, info: P.slate };

function FlagList({ items, emptyMessage }: { items: { label: string; detail?: string | null; tone: FlagTone }[]; emptyMessage?: string }) {
  if (items.length === 0) return <p className="er-muted" style={{ fontSize: 12.5 }}>{emptyMessage || "No flags evaluated for this company/period."}</p>;
  return (
    <ul style={{ margin: 0, padding: 0, listStyle: "none", display: "grid", gap: 11 }}>
      {items.map((it, i) => (
        <li key={i} style={{ display: "flex", gap: 10, alignItems: "flex-start" }}>
          <span style={{ width: 7, height: 7, borderRadius: 999, background: FLAG_TONE_COLOR[it.tone], marginTop: 5, flexShrink: 0 }} />
          <div>
            <div style={{ fontSize: 12.5, fontWeight: 700, color: "var(--er-ink)" }}>{it.label}</div>
            {it.detail && <div style={{ fontSize: 11.5, color: "var(--er-muted)", marginTop: 2 }}><Amounts text={it.detail} /></div>}
          </div>
        </li>
      ))}
    </ul>
  );
}

// Groups flags by quarter instead of one bullet per flag (each repeating
// its own quarter in the heading) — real gap found live on TANLA
// (2026-09-23, user's own report — "Quarterly values are so big. club
// each quarters."): a company with a persistent Other Income Dependency
// and swinging tax rate raised 2-3 flags in nearly every one of 8
// trailing quarters, so the flat list ran to 16-24 verbose two-line
// bullets and spilled across two PDF pages. Grouping means the quarter
// date is stated once per group, not once per flag within it.
function GroupedFlagList({ flags, emptyMessage }: { flags: { flag: string; period: string; detail: string }[]; emptyMessage?: string }) {
  if (flags.length === 0) return <p className="er-muted" style={{ fontSize: 12.5 }}>{emptyMessage || "No flags evaluated for this company/period."}</p>;
  const byPeriod = new Map<string, { flag: string; detail: string }[]>();
  for (const f of flags) byPeriod.set(f.period, [...(byPeriod.get(f.period) || []), { flag: f.flag, detail: f.detail }]);
  const periods = [...byPeriod.keys()].sort().reverse();
  return (
    <div style={{ display: "grid", gap: 12 }}>
      {periods.map((period) => (
        <div key={period}>
          <div style={{ fontSize: 12.5, fontWeight: 700, color: "var(--er-deep)", marginBottom: 4 }}>{period}</div>
          <ul style={{ margin: 0, padding: 0, listStyle: "none", display: "grid", gap: 4 }}>
            {(byPeriod.get(period) || []).map((f, i) => (
              <li key={i} style={{ display: "flex", gap: 7, alignItems: "flex-start", fontSize: 11.5, color: "var(--er-muted)" }}>
                <span style={{ width: 6, height: 6, borderRadius: 999, background: FLAG_TONE_COLOR.watch, marginTop: 4, flexShrink: 0 }} />
                <span><strong style={{ color: "var(--er-deep)", fontWeight: 600 }}>{readable(f.flag)}:</strong> {f.detail}</span>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}

// How many rules could really be checked: "each rule was actually checked" stood above lines reading "Not available".
function flagCount(flags: { status: string }[]): string {
  const raised = flags.filter((f) => f.status === "TRIGGERED").length;
  const checked = flags.filter((f) => !["SOURCE_REQUIRED", "MISSING_DATA", "NOT_APPLICABLE"].includes(f.status)).length;
  const missing = flags.length - checked;
  return `${raised} raised out of ${checked} rule(s) that could be checked${missing ? `; ${missing} could not, for want of a figure` : ""}.`;
}

// The rules that were checked and not met stood in the same bulleted list as the ones that were, and read as if they had been.
function NotRaised({ flags }: { flags: { name: string; status: string; why?: string }[] }) {
  const missing = flags.filter((f) => ["SOURCE_REQUIRED", "MISSING_DATA", "NOT_APPLICABLE", "INSUFFICIENT_DATA"].includes(f.status));
  const clear = flags.filter((f) => f.status !== "TRIGGERED" && f.status !== "OBSERVED" && !missing.includes(f));
  if (!clear.length && !missing.length) return null;
  return (
    <div className="er-muted" style={{ fontSize: 11, marginTop: 12 }}>
      {clear.length > 0 && <p style={{ margin: 0 }}><strong>Checked and not met:</strong> {clear.map((f) => readable(f.name)).join(", ")}.</p>}
      {missing.length > 0 && <p style={{ margin: "4px 0 0" }}><strong>Could not be checked:</strong> {missing.map((f) => `${readable(f.name)}${f.why ? ` (${f.why})` : ""}`).join("; ")}.</p>}
    </div>
  );
}

interface Props { analysis: FullAnalysis; }

const ratingLine = (r: RatingItem) =>
  `${r.agency ?? "Agency not named"} ${[r.rating, r.short_term].filter(Boolean).join(" / ") || "rating not read"}${r.outlook ? ` (${r.outlook})` : ""}`;

// What the rating agencies say, as the company filed it with NSE. For reading only:
// credit ratings feed no score, gate or classification anywhere in this app.
function CreditRatingCard({ credit }: { credit: CreditRatings }) {
  const agencies = Object.values(credit.by_agency);
  return (
    <div className="er-card" style={{ marginBottom: 16 }}>
      <div className="er-eyebrow">Credit ratings</div>
      <h3>What the rating agencies say <Tag kind="reported" /></h3>
      {agencies.length > 0 ? (
        <table style={{ width: "100%", fontSize: 13, marginTop: 8, borderCollapse: "collapse" }}>
          <thead><tr style={{ textAlign: "left", color: "var(--er-muted)" }}>
            <th>Agency</th><th>Rating</th><th>Outlook</th><th>Latest action</th><th>Instrument</th><th>Date</th><th>Source</th></tr></thead>
          <tbody>{agencies.sort((a, b) => b.date.localeCompare(a.date)).map((r) => (
            <tr key={r.filing_url}>
              <td>{r.agency}</td>
              <td>{[r.rating, r.short_term].filter(Boolean).join(" / ") || "—"}</td>
              <td>{r.outlook ?? "—"}</td>
              <td>{r.action ? readable(r.action) : "—"}{r.previous_rating ? ` from ${r.previous_rating}` : ""}</td>
              <td>{r.instrument ?? "—"}</td>
              <td className="er-whole">{r.date}</td>
              <td><a href={r.filing_url} target="_blank" rel="noreferrer">Filing</a>{r.rationale_url && <> · <a href={r.rationale_url} target="_blank" rel="noreferrer">Rationale</a></>}</td>
            </tr>))}</tbody>
        </table>
      ) : <p className="er-muted">The company filed {credit.letters} rating letter(s), but no rating on the Indian scale could be read from them.</p>}
      <p className="er-muted" style={{ marginTop: 8, fontSize: 12 }}>
        From {credit.letters} letter(s) filed with NSE, {credit.read} read{credit.current ? `; latest: ${ratingLine(credit.current)} on ${credit.current.date}` : ""}.
        For information only: credit ratings are not part of any score here.
      </p>
    </div>
  );
}

export default function EditorialReport({ analysis }: Props) {
  const [qi, setQi] = useState<QuarterlyIntelligence | null>(null);
  const [kpiLoaded, setKpiLoaded] = useState(false);
  const [companySummary, setCompanySummary] = useState<CompanySummaryResponse["summary"] | null>(null);
  const [pli, setPli] = useState<PlIntelligence | null>(null);
  const [bsi, setBsi] = useState<BalanceSheetIntelligence | null>(null);
  const [cfi, setCfi] = useState<CashFlowIntelligence | null>(null);
  const [bankRoe, setBankRoe] = useState<BankRoeAnalysis | null>(null);
  const [concall, setConcall] = useState<ConcallIntelligenceResponse | null>(null);
  const [news, setNews] = useState<NewsItem[]>([]);
  const [calendar, setCalendar] = useState<EarningsCalendarResponse["calendar"]>(null);
  const [analystConsensus, setAnalystConsensus] = useState<Record<string, AnalystConsensusEntry>>({});
  const [priceChart, setPriceChart] = useState<{ "1y": PricePoint[]; "5y": PricePoint[] }>({ "1y": [], "5y": [] });
  const [perfSeries, setPerfSeries] = useState<PeerPerformanceSeries[]>([]);
  const [salesMargins, setSalesMargins] = useState<SalesMarginPoint[]>([]);
  const [researchCtx, setResearchCtx] = useState<ResearchContext | null>(null);
  const [valuationHistory, setValuationHistory] = useState<ValuationHistoryPoint[]>([]);
  const hasPe = valuationHistory.some((p) => p.pe != null);
  const [roceHistory, setRoceHistory] = useState<RoceHistoryPoint[]>([]);
  const [credit, setCredit] = useState<CreditRatings | null>(null);

  // Every engine below is a separate, independent fetch — each fails
  // silently into its own "not disclosed"/omitted state (never a crash)
  // exactly like the single sector-KPI fetch this replaces. The Editorial
  // Report is meant to be the one place that surfaces every analysis this
  // platform runs on a company, so it now pulls from every engine tab
  // (P&L/Balance Sheet/Cash Flow/Quarterly/ROE/Concall/News/AI), not just
  // the sector-KPI subset it used to.
  useEffect(() => {
    let cancelled = false;
    const companyId = analysis.company_info?.stock_id || analysis.stock_id;
    api.getQuarterlyIntelligence(companyId)
      .then((d) => { if (!cancelled) setQi(d); })
      .catch(() => { /* leave null -> renders as unavailable, not a crash */ })
      .finally(() => { if (!cancelled) setKpiLoaded(true); });
    api.getCompanySummary(companyId)
      .then((d) => { if (!cancelled) setCompanySummary(d.summary ?? null); })
      .catch(() => { /* leave null -> section omitted, not a crash */ });
    api.getPlIntelligence(companyId).then((d) => { if (!cancelled) setPli(d); }).catch(() => {});
    api.getBalanceSheetIntelligence(companyId).then((d) => { if (!cancelled) setBsi(d); }).catch(() => {});
    api.getCashFlowIntelligence(companyId).then((d) => { if (!cancelled) setCfi(d); }).catch(() => {});
    api.getBankRoe(companyId).then((d) => { if (!cancelled) setBankRoe(d); }).catch(() => {});
    api.getCreditRatings(companyId).then((d) => { if (!cancelled) setCredit(d); }).catch(() => {});
    api.getConcallIntelligence(companyId).then((d) => { if (!cancelled) setConcall(d); }).catch(() => {});
    // only the last twelve months: older items are not "recent news" (the ADANIPORTS report listed 2017 and 2022 items)
    api.getCompanyNews(companyId).then((d) => {
      const cutoff = (instant(analysis.completed_at ?? analysis.started_at ?? analysis.created_at) ?? new Date()).getTime() - 365 * 86400000;
      if (!cancelled) setNews((d.news || []).filter((n) => n.published_at && new Date(n.published_at).getTime() >= cutoff));
    }).catch(() => {});
    api.getEarningsCalendar(companyId).then((d) => { if (!cancelled) setCalendar(d.calendar ?? null); }).catch(() => {});
    api.getAnalystConsensus(companyId).then((d) => { if (!cancelled) setAnalystConsensus(d.by_source || {}); }).catch(() => {});
    api.researchContext(companyId.split(":").pop() || companyId).then((d) => { if (!cancelled) setResearchCtx(d); }).catch(() => {});
    // Charts, matching the live dashboard's Overview/Peer tabs (2026-09-21,
    // user's explicit "I want the charts as well as in live dashboard" —
    // the report was previously text/table-only everywhere).
    api.getPremiumExtras(companyId)
      .then((d) => {
        if (cancelled) return;
        setPriceChart(d.price_chart || { "1y": [], "5y": [] });
        setPerfSeries(d.peer_performance?.series || []);
      })
      .catch(() => {});
    api.getHistoryCharts(companyId)
      .then((d) => {
        if (cancelled) return;
        setSalesMargins(d.sales_and_margins || []);
        setValuationHistory(d.valuation || []);
        setRoceHistory(d.roce_history || []);
      })
      .catch(() => {});
    return () => { cancelled = true; };
  }, [analysis.stock_id, analysis.company_info?.stock_id, analysis.id, analysis.completed_at]);

  const sectorKpis = qi?.sector_kpis ?? null;

  const company = analysis.company_info;
  const scores = analysis.scores;
  const sector = analysis.sector_analysis;
  const ai = analysis.ai_analysis;
  const metrics = analysis.metrics;
  const peers = analysis.peers;
  const { headline, band } = scoreBand(analysis.overall_score, scores?.overall_rating);

  const priceChart1y = priceChart["1y"] ?? [];
  // Lenders have no EBITDA: Screener's "operating profit" for a bank is financing profit after interest and
  // provisions, so no bridge, no EBITDA margin, and the peer table compares PAT margin instead.
  const isLender = ["Banks", "NBFCs", "Housing Finance", "Microfinance", "Gold Loans", "Insurance"].includes(sector?.sector_name ?? "");
  const screenerBridge = isLender ? null : screenerPnlBridge(salesMargins);
  const pnlBridge = isLender ? [] : screenerBridge ?? latestPnlBridge(metrics);
  const bridgeYear = screenerBridge ? fyLabel([...salesMargins].reverse().find((p) => p.operating_profit != null)!.period) : null;
  // what a component is really called ("net margin" where a lender's "cash flow" stands)
  const notes = scores?.component_notes ?? {};
  const dimensionLabel = (key: string): string => (notes[key]?.label ?? SCORE_DIMENSION_LABEL[key] ?? key.replace(/_/g, " ")).toLowerCase();
  // the share a part really has: what is left out gives its share to the others (score_breakdown.py works it out)
  const shareOf = (key: string): number | null => {
    const row = analysis.score_breakdown?.rows.find((r) => r.key === key);
    return row && row.score != null ? row.share / 100 : scores?.weights?.[key as keyof typeof scores.weights] ?? null;
  };
  const weightSlices: DonutSlice[] = scores?.weights
    ? Object.entries(scores.weights)
        .filter(([key, w]) => w !== null && w !== undefined && w > 0 && scores[key as keyof typeof scores] != null)
        .map(([key]) => ({ name: dimensionLabel(key), value: shareOf(key) ?? 0, color: CATEGORY_COLORS[key] || "#a9b3c9" }))
    : [];

  const dimEntries = (["growth", "profitability", "cash_flow", "balance_sheet", "efficiency", "valuation"] as const)
    .map((k) => ({ key: k, label: dimensionLabel(k), value: scores?.[k] ?? null, note: notes[k]?.note ?? null }))
    .filter((d) => d.value !== null);
  // a stand-in or fixed number is not called the strongest or weakest side of the business
  const ranked = dimEntries.filter((d) => notes[d.key]?.ranked !== false);
  const strongest = ranked.length ? ranked.reduce((a, b) => (b.value! > a.value! ? b : a)) : null;
  const weakest = ranked.length ? ranked.reduce((a, b) => (b.value! < a.value! ? b : a)) : null;
  const governance = scores?.refinement?.governance ?? null;

  const promoterNow = researchCtx?.ownership?.quarters?.[0]?.promoter ?? null;
  const thirdParty = ANALYST_SOURCE[companySummary?.source ?? ""] ?? companySummary?.source ?? "a third party";
  const perfFrom = perfSeries[0]?.points?.[0]?.date;
  const perfSpan = perfFrom && ((instant(perfSeries[0]?.points?.at(-1)?.date) ?? new Date()).getTime() - new Date(perfFrom).getTime()) / 86_400_000 < 330 ? `Since ${dayIST(perfFrom)}` : "1 year";
  const saved = analysis.consistency ?? metrics?._report_check?.consistency;
  const audit = saved?.version === 2 ? saved : null;      // an earlier count was of the data, not of what is printed

  // `metrics.revenue_series` is yfinance-sourced, in raw Rupees (confirmed live
  // on GPT Healthcare: FY2026 = 4,723,486,000 = Rs 472.3 Cr) — every other
  // absolute-currency yfinance series in this codebase needs the same /1e7
  // Rupees-to-Crores conversion (see balance_sheet_intelligence/snapshot.py's
  // `yfinance_value_in_crores` for the backend precedent this mirrors).
  const toCr = (v: number | null | undefined): number | null => (v == null ? null : v / 1e7);
  const years = metrics?.years_available ?? [];
  const revenueSeries = years.map((y) => ({ year: y, value: toCr(metrics?.revenue_series?.[y]) }));
  const hasRevenue = revenueSeries.some((p) => p.value !== null);
  const maxRevenue = Math.max(1, ...revenueSeries.map((p) => p.value ?? 0));

  const latestYear = years.at(-1);
  // Screener's own Ratios section is a real multi-year table (confirmed
  // live 2026-09-22, user's own report — "we can take ROCE directly from
  // screener right?") — ingest_ratios() previously only stored the latest
  // year (openscreener's own parser discarded the rest; fixed at the
  // source, see screener_client.py's docstring). Preferred here over
  // metrics.roce_series (yfinance) wherever it has a value for a given
  // year, computed ONCE so every consumer (this latest-value card, the
  // peer-scatter subject point, the trend chart+table below) agrees —
  // previously roceLatest stayed yfinance-only even after the chart
  // below was fixed to prefer Screener, showing two different "latest
  // ROCE" numbers in the same report.
  const screenerRoceSeries: Record<string, number> = {};
  for (const p of roceHistory) {
    if (p.roce != null) screenerRoceSeries[`FY${p.period.slice(0, 4)}`] = p.roce;
  }
  const mergedRoceSeries: Record<string, number | null> = {};
  for (const y of years) mergedRoceSeries[y] = screenerRoceSeries[y] ?? metrics?.roce_series?.[y] ?? null;
  const roceUsesScreener = Object.keys(screenerRoceSeries).length > 0;
  // Screener's headline ROCE (user, 23 Dec 2026: the same as on Screener everywhere)
  const roceLatest = metrics?.roce ?? (latestYear ? mergedRoceSeries[latestYear] ?? null : null);
  // One EBITDA definition in the whole report (plan B5): Screener's operating profit and OPM, the same table
  // as the income cascade and the sales & margins chart. Yahoo's EBITDA only where Screener has no year.
  // operating profit ÷ sales (Screener's own OPM column is rounded to whole percent)
  const opmOf = (p: SalesMarginPoint): number | null =>
    p.operating_profit != null && p.sales ? Math.round((p.operating_profit / p.sales) * 10000) / 100 : p.opm;
  const screenerOpmSeries: Record<string, number> = {};
  for (const p of salesMargins) { const v = opmOf(p); if (v != null) screenerOpmSeries[`FY${p.period.slice(0, 4)}`] = v; }
  const marginFor = (y: string): number | null => (isLender ? null : screenerOpmSeries[y] ?? metrics?.ebitda_margin_series?.[y] ?? null);
  const lastOpm = [...salesMargins].reverse().find((p) => opmOf(p) != null);
  // the same table as the chart's last bar and the margin; Yahoo's figure (net of excise, or of a lender's interest) only where Screener has none
  const lastSales = [...salesMargins].reverse().find((p) => p.sales != null);
  const revenueLatest = lastSales?.sales ?? (latestYear ? toCr(metrics?.revenue_series?.[latestYear]) : null);
  const ebitdaMarginLatest = isLender ? null : (lastOpm ? opmOf(lastOpm) : null) ?? (latestYear ? metrics?.ebitda_margin_series?.[latestYear] ?? null : null);
  const peerMarginLabel = isLender ? "PAT margin" : "EBITDA margin";

  const namedPeers: PeerEntry[] = (peers?.peers ?? []).slice(0, 8);
  // several long names take two or three lines each beside their bubbles
  const scatterHeight = (namedPeers.length > 5 ? 262 : 226) + (namedPeers.filter((p) => p.company_name.length > 40).length > 2 ? 70 : 0);
  const peerRoce = roceLatest != null || namedPeers.some((p) => p.roce != null);      // nobody has it among lenders
  const sectorMedians = peers?.sector_medians ?? {};
  const sectorMetricIds = peers?.sector_metric_ids ?? [];
  const sectorMetricMeta = new Map((sector?.key_metrics ?? []).map((m) => [m.name, m]));
  const sectorMetricRows = sectorMetricIds.map((id) => sectorMetricMeta.get(id)).filter((m): m is SectorMetric => !!m);
  const hasValue = (m: SectorMetric): boolean => (
    (peers?.company_metrics?.[m.name] ?? null) !== null || namedPeers.some((p) => (p.sector_metrics?.[m.name] ?? null) !== null));
  const hasAnySectorMetricValue = sectorMetricRows.some(hasValue);

  const availableKeyMetrics: SectorMetric[] = (sector?.key_metrics ?? []).filter((m) => m.available !== false && m.value !== null && m.value !== undefined);
  const unavailableKeyMetrics: SectorMetric[] = (sector?.key_metrics ?? []).filter((m) => m.available === false || m.value === null || m.value === undefined);

  // when the analysis was finished (saved with it), never the clock of the computer that opens or prints the report
  const madeAt = analysis.completed_at ?? analysis.started_at ?? analysis.created_at ?? null;
  const today = dayIST(madeAt, { day: "2-digit", month: "long", year: "numeric" }) ?? "Date not on file";
  // Section numbers follow the sections that are there: a company that is not a lender has no ROE section, and the numbers
  // used to jump from 07 to 09.
  const sections = ["summary", "business", "quarterly", "financials", "pl", "bs", "cf", ...(bankRoe?.available ? ["roe"] : []),
    ...(analysis.score_breakdown ? ["score"] : []), "valuation", "lenses", "peer", "ownership", "position", "risks", "concall", "market", "ai", "review"];
  const no = (id: string): string => String(sections.indexOf(id) + 1).padStart(2, "0");
  const basis = basisWords(pli?.filed_basis ?? pli?.statement_type, pli?.single_statement_source);

  const ringShare = Math.min(100, Math.max(0, analysis.overall_score ?? 0));

  return (
    <div className="er-root">
      <style>{EDITORIAL_CSS}</style>
      <style>{pageFurniture(company?.company_name || analysis.stock_id)}</style>
      <div className="er-shell">
        <aside className="er-rail">
          <div className="er-mark"><span className="er-mark-icon">{(company?.company_name || "?").charAt(0)}</span> Fundamental research</div>
          <div className="er-rail-title">{company?.company_name || analysis.stock_id}</div>
          <small>{company?.exchange}:{company?.symbol} · editorial edition</small>
          <nav className="er-toc">
            <a href="#er-summary">{no("summary")} · Executive view</a>
            <a href="#er-business">{no("business")} · Business &amp; operations</a>
            <a href="#er-quarterly">{no("quarterly")} · Quarterly momentum</a>
            <a href="#er-financials">{no("financials")} · Financial trajectory</a>
            <a href="#er-pl">{no("pl")} · P&amp;L quality &amp; structure</a>
            <a href="#er-bs">{no("bs")} · Balance sheet architecture</a>
            <a href="#er-cf">{no("cf")} · Cash flow quality</a>
            {bankRoe?.available && <a href="#er-roe">{no("roe")} · ROE-driven valuation</a>}
            {analysis.score_breakdown && <a href="#er-score">{no("score")} · How the score is made</a>}
            <a href="#er-valuation">{no("valuation")} · Scoring &amp; multiples</a>
            <a href="#er-lenses">{no("lenses")} · Valuation lenses</a>
            <a href="#er-peer">{no("peer")} · Peer benchmark</a>
            <a href="#er-ownership">{no("ownership")} · Business, deals &amp; management</a>
            <a href="#er-position">{no("position")} · Industry, market &amp; technical position</a>
            <a href="#er-risks">{no("risks")} · Risks &amp; scenarios</a>
            <a href="#er-concall">{no("concall")} · Concalls &amp; guidance</a>
            <a href="#er-market">{no("market")} · News &amp; analyst view</a>
            <a href="#er-ai">{no("ai")} · AI analysis</a>
            <a href="#er-review">{no("review")} · Methodology &amp; sources</a>
          </nav>
          <div className="er-rail-foot">Generated from analysis {analysis.id}.<br />Snapshot: {today}</div>
        </aside>

        <main className="er-main">
          <div className="er-topbar">
            <span>Editorial research · {company?.sector || "—"}</span>
            <div className="er-topbar-actions">
              <span>{analysis.id}</span>
              <button className="er-button" onClick={() => window.print()}>Print / save PDF</button>
            </div>
          </div>

          {/* The first page (user's design, 26 Dec 2026): the band, the headline, the rating, six figures, the summary. Each figure stands here once. */}
          <section className="er-cover" id="er-summary" aria-label="Cover page">
            <div className="er-band">
              <div className="er-band-top">
                <span>Institutional research · editorial edition</span>
                <span>{today}</span>
              </div>
              <div className="er-band-main">
                <div>
                  <h1 className={nameClass(company?.company_name)}>{company?.company_name || analysis.stock_id}</h1>
                  <p className="er-band-sector">{[company?.sector || "—", company?.industry, company?.basic_industry].filter((x, i, all) => x && !same(x, all.slice(0, i).filter(Boolean).at(-1))).join(" · ")}</p>
                  <p className="er-band-facts">
                    {[`${company?.exchange} · ${company?.symbol}`, company?.sector, company?.market_cap_category?.replace(/_/g, " "),
                      `Data quality ${analysis.data_quality_score != null ? `${Math.round(analysis.data_quality_score)} of 100` : "—"}`].filter(Boolean).map((x) => <span key={x}>{x}</span>)}
                  </p>
                </div>
                <div className="er-band-score">
                  <div className="er-score-ring" style={{ background: `conic-gradient(${P.goldOnGreen} 0 ${ringShare}%, rgba(255,255,255,.13) ${ringShare}% 100%)` }}>
                    <div><strong>{analysis.overall_score != null ? fixed(analysis.overall_score, 1) : "—"}</strong><span>out of 100</span></div>
                  </div>
                  <div className="er-score-label">{band}</div>
                  <div className="er-score-note">Confidence {analysis.confidence_score != null ? `${Math.round(analysis.confidence_score)} of 100` : "—"}</div>
                </div>
              </div>
            </div>
            <div className="er-cover-body">
              <div className="er-eyebrow">{no("summary")} · Executive view</div>
              <h2 className="er-headline">{headline}</h2>
              {strongest && weakest && strongest.key !== weakest.key && (
                <p className="er-headline-sub">
                  {strongest.label.charAt(0).toUpperCase() + strongest.label.slice(1)} ({strongest.value}/100) is the strongest measured dimension;
                  {" "}{weakest.label} ({weakest.value}/100) is the weakest. <Tag kind="calculated" />
                </p>
              )}
              <div className="er-cover-pair">
                <div><span>Score rating · <Tag kind="calculated" /></span><strong>{band}</strong></div>
                <div><span>Deterministic score · <Tag kind="calculated" /></span><strong>{fixed(analysis.overall_score, 1) ?? "—"} / 100</strong></div>
              </div>
              <div className="er-metrics">
              <MetricCard label="Price" value={company?.current_price?.price != null ? `₹${fixed(company.current_price.price, 2)}` : NA}
                          foot={coverPrice(company?.current_price)} kind="reported" down={(company?.current_price?.change_pct ?? 0) < 0} />
              <MetricCard label="Market cap" value={company?.market_cap != null ? `₹${(company.market_cap / 1e7).toLocaleString("en-IN", { maximumFractionDigits: 0 })} Cr` : NA}
                          foot={[company?.market_cap_category?.replace(/_/g, " "), company?.current_price?.price_kind && company.current_price.price_kind !== "UNOFFICIAL" ? "at that close" : null].filter(Boolean).join(" · ")} kind="reported" />
              <MetricCard label="P/E" value={fmtNum(metrics?.pe_ratio ?? null, "x")} foot={peName(metrics).replace(", page read ", ", ")} kind="reported" />
              <MetricCard label="52-week range" value={company?.week52_low != null && company?.week52_high != null ? `₹${company.week52_low.toLocaleString("en-IN")} – ₹${company.week52_high.toLocaleString("en-IN")}` : NA}
                          foot={company?.current_price?.nse_quote ? "NSE" : "Yahoo Finance"} kind="reported" />
              <MetricCard label={`${lastSales ? fyLabel(lastSales.period) : latestYear || "Latest"} revenue`} value={revenueLatest != null ? fmtNum(revenueLatest, "cr") : NA}
                          foot={sector?.key_metrics?.find((m) => m.name === "revenue_cagr_3y")?.value != null ? `3-year CAGR: ${sector!.key_metrics!.find((m) => m.name === "revenue_cagr_3y")!.value}%` : growthOnRecordText(metrics?.growth_on_record)} kind="reported" />
              <MetricCard label="Sector framework" value={sector?.sector_name || NA} foot={sector?.sector_matched ? "Sector-specific scoring applied" : "Generic framework — sector not matched"} kind="calculated" />
              </div>
              <div className="er-cover-thesis">
                <div>
                  <h3>Executive summary {ai?.executive_summary ? <Tag kind={wroteIt(ai, "executive_summary")} /> : null}</h3>
                  <p>{ai?.executive_summary || `No written summary with this report: the figures and rules below stand on their own. The parts of the score are in section ${no("valuation")}.`}</p>
                </div>
                <div className="er-cover-stamp"><strong>Not investment advice</strong>The rating describes the score, nothing more</div>
              </div>
            </div>
            <div className="er-cover-bottom">
              <span>{company?.exchange} · {company?.symbol}</span>
              <span>{latestYear ? `Latest full year ${latestYear}` : "Annual period n/a"} · price as of {dayIST(company?.current_price?.as_of, { day: "numeric", month: "numeric", year: "numeric" }) ?? "—"}</span>
              <span>{company?.current_price?.price_kind && company.current_price.price_kind !== "UNOFFICIAL" ? "Source: NSE daily file" : `Source: ${company?.current_price?.source || "—"}`}</span>
            </div>
          </section>

          {audit?.status === "DIFFERENT" && (
            <div className="er-card er-alert" role="alert" style={{ margin: "16px 0" }}>
              <h3 style={{ margin: 0 }}>One figure, two values</h3>
              <p className="er-muted" style={{ fontSize: 12, margin: "6px 0 0" }}>{audit.different.join(", ")}: this report prints two values for the same measure of the same period. Read them with care.</p>
              <ul style={{ fontSize: 12, margin: "6px 0 0" }}>
                {audit.rows.filter((r) => r.status === "DIFFERENT").map((r) => <li key={r.figure}><strong>{r.figure}</strong> ({r.unit}): {r.places.map((x) => `${x.place} ${x.shown ?? x.value.toLocaleString("en-IN", { maximumFractionDigits: 2 })}`).join(" · ")}</li>)}
              </ul>
            </div>
          )}
          {audit?.status !== "DIFFERENT" && metrics?._report_check?.status === "MISMATCH" && (
            <div className="er-card er-alert" role="alert" style={{ margin: "16px 0" }}>
              <h3 style={{ margin: 0 }}>Report check: some figures disagree</h3>
              <p className="er-muted" style={{ fontSize: 12, margin: "6px 0 0" }}>
                These figures appear in more than one place and the values differ; read them with care.
              </p>
              <ul style={{ fontSize: 12, margin: "6px 0 0" }}>
                {metrics._report_check.checks.filter((c) => c.status === "MISMATCH").map((c) => (
                  <li key={c.figure}><strong>{c.figure}</strong>: {Object.entries(c.values).map(([k, v]) => `${k} ${Number(v).toLocaleString("en-IN", { maximumFractionDigits: 2 })}`).join(" · ")}</li>
                ))}
              </ul>
            </div>
          )}

          {(priceChart1y.length > 0 || pnlBridge.length > 0) && (
            <section className="er-section">
              {/* Full-width, stacked — not side-by-side — real gap found
                  live (user's own report, 2026-09-23: "I want the chart to
                  be big", "I don't want 2 line charts in single line"):
                  every chart in this report used to get squeezed to half
                  width whenever it was paired with another card in a
                  2-column grid, leaving both noticeably smaller and harder
                  to read than they need to be. Applied consistently to
                  every chart-pair in this file, not just this one. */}
              <div className="er-stack">
                {priceChart1y.length > 1 && (
                  <div className="er-card er-chart-card">
                    <div className="er-chart-title"><div><h3>{priceSpan(priceChart1y)}</h3><p>NSE daily close, earlier prices restated for later splits and bonuses <Tag kind="reported" /></p></div></div>
                    <EditorialPriceChart points={priceChart1y} height={230} />
                  </div>
                )}
                {pnlBridge.length > 0 && (
                  <div className="er-card er-chart-card">
                    <div className="er-chart-title"><div><h3>P&amp;L bridge — {bridgeYear || latestYear || "latest year"}</h3><p>₹ Cr · Revenue → EBITDA (operating profit) → PAT{bridgeYear ? ` · Screener, ${basis}` : ""} <Tag kind={bridgeYear ? "reported" : "calculated"} /></p></div></div>
                    <div className="er-bridge"><WaterfallChart steps={pnlBridge} formatter={(v) => inrAxis(v / 1e7)} height={225} paper={PAPER_BRIDGE} /></div>
                    <ChartLegend items={[
                      { color: CHART.total, label: "Revenue / EBITDA / PAT (totals)", shape: "square" },
                      { color: CHART.up, edge: CHART.upEdge, label: "Increase to next total", shape: "square" },
                      { color: CHART.down, edge: CHART.downEdge, label: "Decrease to next total", shape: "square" },
                    ]} />
                  </div>
                )}
              </div>
            </section>
          )}

          <section className="er-section">
            <div className="er-verdict er-card">
              <div className="er-accent-line" />
              <h3>Bottom line</h3>
              <p>{ai?.financial_health_summary || ai?.executive_summary || `Overall score ${fixed(analysis.overall_score, 1) ?? "—"}/100 (${band}). See section ${no("valuation")} for the full score breakdown.`} <Tag kind={ai?.financial_health_summary ? wroteIt(ai, "financial_health_summary") : ai?.executive_summary ? wroteIt(ai, "executive_summary") : "calculated"} /></p>
            </div>
          </section>

          {/* 02 Business & operations */}
          <section className="er-section" id="er-business">
            <SectionHead n={no("business")} name={<>Business &amp; operations</>} title={<>Sector-specific operating metrics.</>}>
              {sector?.description || `${sector?.sector_name || "This sector's"} framework applied to this company's disclosed operating metrics.`}
            </SectionHead>

            {kpiLoaded && sectorKpis?.available && sectorKpis.metrics && sectorKpis.metrics.length > 0 ? (
              <div className="er-card" style={{ marginBottom: 16 }}>
                <div className="er-chart-title">
                  <div><div className="er-eyebrow">Quarterly operating KPIs</div><h3>Latest disclosed quarter: {sectorKpis.latest_quarter || "—"}</h3></div>
                  <span className="er-tag er-tag-info">{basisWords(sectorKpis.statement_type)}</span>
                </div>
                <div className="er-grid er-grid-3">
                  {sectorKpis.metrics.map((m) => (
                    <div key={m.metric_key} className="er-hospital">
                      <h4>{m.label}</h4>
                      <p><b>{m.latest_value != null ? fmtNum(m.latest_value, m.unit) : NA}</b>{keep(m.latest_period ? ` · ${m.latest_period}` : "")}</p>
                      <p style={{ fontSize: 10, marginTop: 2 }}>{m.source_label || "Source not recorded"} <Tag kind={m.confidence === "HIGH" ? "reported" : "calculated"} /></p>
                    </div>
                  ))}
                </div>
              </div>
            ) : kpiLoaded ? (
              <div className="er-callout er-callout-blue"><div className="er-icon">i</div><div><strong>Quarterly operating KPIs</strong>{NA} for this sector/company — see the Methodology section for how this gap is tracked.</div></div>
            ) : null}

            {availableKeyMetrics.length > 0 && (
              // er-card-flowing, not a plain er-card — real gap found live
              // on TANLA (2026-09-23, user's own report — "3rd page looks
              // so blank"): an IT-sector company's key-metrics table has
              // enough rows (CAGRs, margins, ROCE, leverage, multiples...)
              // that the whole card often doesn't fit in whatever space is
              // left on the page after the short "Quarterly operating
              // KPIs" callout above it — the blanket break-inside:avoid
              // rule then pushed the ENTIRE table to the next page rather
              // than letting it split at a row boundary (already safe:
              // tr{break-inside:avoid} plus thead{display:table-header-group}
              // repeat the header), leaving the previous page mostly blank.
              // Same fix already applied to the concall highlights card.
              <div className="er-card er-card-flowing" style={{ marginTop: 16, overflow: "auto" }}>
                <div className="er-chart-title"><div><h3>Sector key metrics</h3><p>{sector?.sector_name || "Sector"} framework. Compared with {peers?.peer_count ?? "—"} listed peers: the middle value, and for P/E all peers together (their market value ÷ their profit)</p></div></div>
                <table>
                  <thead><tr><th>Metric</th><th className="er-right">Value</th><th className="er-right">{availableKeyMetrics.some((m) => m.sector_aggregate != null) ? "Peers (P/E: all together)" : "Peers, middle value"}</th><th className="er-right">Place among peers</th><th className="er-right">Status</th></tr></thead>
                  <tbody>
                    {availableKeyMetrics.map((m) => (
                      <tr key={m.name} className={statusWord(m) === "POOR" ? "er-row-poor" : undefined}>
                        <td>{m.label || m.name}{m.source_note && <div style={{ fontSize: 10, fontWeight: 400, color: "var(--er-faint)" }}>{m.source_note}</div>}</td>
                        <td className="er-right">{fmtNum(typeof m.value === "number" ? m.value : null, m.unit)}<Mark kind="reported" /></td>
                        <td className="er-right">{m.sector_aggregate != null ? peBenchmarkCell(m.sector_aggregate, m.sector_median) ?? "—" : m.sector_median != null ? fmtNum(m.sector_median, m.unit) : "—"}{(m.sector_aggregate != null || m.sector_median != null) && <Mark kind="benchmark" />}</td>
                        <td className="er-right">{rankText(m)}</td>
                        <td className="er-right"><StatusTag status={statusWord(m)} neutral={isNeutralWord(m)} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <TableKey kinds={["reported", "benchmark"]} />
                <p className="er-peer-note">{RANK_NOTE}</p>
              </div>
            )}

            {unavailableKeyMetrics.length > 0 && (
              <div className="er-callout er-callout-blue" style={{ marginTop: 16 }}>
                <div className="er-icon">i</div>
                <div><strong>Not measured for this company</strong>{unavailableKeyMetrics.map((m) => m.label || m.name).join(", ")}. This app did not find these in what it has read of the company's results, presentation, calls and annual report; the company may still state them there.</div>
              </div>
            )}

            {companySummary?.key_points && (
              <div className="er-card er-card-flowing" style={{ marginTop: 16 }}>
                <div className="er-chart-title">
                  <div><div className="er-eyebrow">Company overview</div><h3>As described by {thirdParty}</h3></div>
                  <Tag kind="third_party" />
                </div>
                <p className={`er-muted${companySummary.key_points.length > 700 ? " er-overview-long" : ""}`} style={{ whiteSpace: "pre-line", fontSize: 12.5, lineHeight: 1.7 }}><Amounts text={joinLines(companySummary.key_points)} /></p>
                {/wholly[- ]owned/i.test(companySummary.key_points) && promoterNow != null && promoterNow < 99 && (
                  <p style={{ fontSize: 12, color: "var(--er-deep)", marginTop: 8 }}><strong>Read with care:</strong> the text says "wholly owned", but promoters hold {fixed(promoterNow, 2)}% by the latest shareholding filing; the rest is with funds and the public.</p>
                )}
                <p className="er-caveat" style={{ fontSize: 10, color: "var(--er-faint)", marginTop: 10 }}>
                  This is {thirdParty}'s own AI-assisted company summary (numbered citations, where present, are theirs) —
                  not independently re-verified against primary filings by this platform. Any facility, capacity or expansion detail here may describe a
                  planned or in-progress item, not necessarily a currently operating one; cross-check against the Reported figures above before relying on it.
                </p>
              </div>
            )}
          </section>

          {/* 03 Quarterly momentum */}
          <section className="er-section" id="er-quarterly">
            <SectionHead n={no("quarterly")} name={<>Quarterly momentum</>} title={<>How the most recently reported quarter compares.</>}>
              {kpiLoaded && qi?.period ? `${qi.quarters_available} quarter(s) on record · latest ${qi.period} (${basisWords(qi.statement_type, qi.single_statement_source)}).` : NA} <Tag kind="reported" />
            </SectionHead>
            {kpiLoaded && qi?.period ? (() => {
              const period = qi.period;
              const periods = Object.keys(qi.series.sales || {}).sort();
              const netMarginSeries: Record<string, number> = {};
              for (const period of periods) {
                const sales = qi.series.sales?.[period];
                const netProfit = qi.series.net_profit?.[period];
                if (sales && netProfit !== undefined && netProfit !== null) netMarginSeries[period] = (netProfit / sales) * 100;
              }
              const opmStats = marginSeriesStats(qi.series.opm || {});
              const npmStats = marginSeriesStats(netMarginSeries);
              const flagsByPeriod = new Map<string, string[]>();
              for (const f of qi.flags) flagsByPeriod.set(f.period, [...(flagsByPeriod.get(f.period) || []), readable(f.flag)]);
              const periodsDesc = [...periods].reverse();

              // Previous-period → present, so the reader sees the actual
              // rupee figures a QoQ/YoY % was built from, not just the
              // percentage on its own — real gap found live (user's own
              // report, 2026-09-23: "I want the values, not just
              // percentage. Previous quarter values - Present, then
              // percentage"). QoQ's "previous" is simply the immediately
              // preceding period on record; YoY's is the same calendar
              // quarter one year back (matches the backend's own
              // yoy_growth() pairing, not a fixed index offset, since a
              // quarter can be missing from the ledger).
              // the quarter right before, or none: with December missing, March was compared with September and called one quarter
              const before = periods[periods.indexOf(period) - 1];
              const gap = before ? (new Date(period).getTime() - new Date(before).getTime()) / 86_400_000 : 0;
              const qoqPrevPeriod = gap >= 80 && gap <= 100 ? before : undefined;
              const qoqMissing = before && !qoqPrevPeriod ? `the quarter before is not on file (the last one is ${before})` : undefined;
              const yoyPrevPeriod = (() => {
                const d = new Date(period);
                if (Number.isNaN(d.getTime())) return undefined;
                d.setUTCFullYear(d.getUTCFullYear() - 1);
                return d.toISOString().slice(0, 10);
              })();
              const trend = (series: Record<string, number> | undefined, prevPeriod: string | undefined, pct: number | null | undefined) => {
                const prevVal = prevPeriod ? series?.[prevPeriod] : undefined;
                const currVal = series?.[period];
                const values = prevVal != null && currVal != null ? `${fmtNum(prevVal, "cr")} → ${fmtNum(currVal, "cr")}` : (currVal != null ? fmtNum(currVal, "cr") : NA);
                return { value: values, foot: pct != null ? fmtNum(pct, "%") : prevVal != null && currVal != null ? NOT_MEANINGFUL : NA };
              };
              const salesQoQ = trend(qi.series.sales, qoqPrevPeriod, qi.qoq.sales[period]);
              const salesYoY = trend(qi.series.sales, yoyPrevPeriod, qi.yoy.sales[period]);
              const npQoQ = trend(qi.series.net_profit, qoqPrevPeriod, qi.qoq.net_profit[period]);
              const npYoY = trend(qi.series.net_profit, yoyPrevPeriod, qi.yoy.net_profit[period]);

              return (
                <>
                  <div className="er-strip">
                    <MetricCard label="Sales QoQ" value={salesQoQ.value} foot={qoqMissing ?? salesQoQ.foot} kind="calculated" />
                    <MetricCard label="Sales YoY" value={salesYoY.value} foot={salesYoY.foot} kind="calculated" />
                    <MetricCard label="Net profit QoQ" value={npQoQ.value} foot={qoqMissing ?? npQoQ.foot} kind="calculated" />
                    <MetricCard label="Net profit YoY" value={npYoY.value} foot={npYoY.foot} kind="calculated" />
                  </div>
                  {periods.length > 1 && (
                    <div className="er-card er-chart-card" style={{ marginTop: 16 }}>
                      <div className="er-chart-title"><div><h3>Trailing quarters — {isLender ? "income and net margin" : <>sales, operating &amp; net margin</>}</h3><p>Bars = {isLender ? "income" : "sales"} (₹ Cr); {isLender ? "line" : "lines"} = margin % <Tag kind="calculated" /></p></div></div>
                      <ComboTrendChart
                        barData={qi.series.sales || {}} lineData={isLender ? netMarginSeries : qi.series.opm || {}} lineData2={isLender ? undefined : netMarginSeries}
                        barLabel={isLender ? "Income" : "Sales"} lineLabel={isLender ? "Net Margin %" : "OPM %"} line2Label="Net Margin %"
                        paper={PAPER_COMBO} barColor={CHART.bar} lineColor={isLender ? CHART.line2 : CHART.line} line2Color={CHART.line2}
                        barFormatter={inrAxis} lineFormatter={(v) => `${fixed(v, 1)}%`}
                        height={220}
                      />
                      <ChartLegend items={[
                        { color: CHART.bar, edge: CHART.barEdge, label: isLender ? "Income" : "Sales", shape: "square" },
                        ...(isLender ? [] : [{ color: CHART.line, label: "OPM %", shape: "circle" as const }]),
                        { color: CHART.line2, label: "Net Margin %", shape: "broken" },
                      ]} />
                    </div>
                  )}
                  <div className={qi.flags.length > 5 ? "er-stack er-wide" : "er-grid er-grid-2"} style={{ marginTop: 16 }}>
                    <div className="er-card">
                      <div className="er-chart-title"><div><h3>Margin trend</h3><p>Trailing {Math.min(8, qi.quarters_available)} quarters, operating &amp; net margin <Tag kind="calculated" /></p></div></div>
                      <div className={qi.flags.length > 5 && !isLender ? "er-facts" : undefined}>
                      {!isLender && (<>
                        <div className="er-mini-stat"><span>Operating margin direction</span><strong>{readable(qi.margin_trend.opm_direction)}</strong></div>
                        <div className="er-mini-stat"><span>Operating margin — latest</span><strong>{fmtNum(opmStats.latest, "%")}</strong></div>
                        <div className="er-mini-stat"><span>Operating margin — range (low–high)</span><strong>{opmStats.min != null && opmStats.max != null ? `${fixed(opmStats.min, 1)}% – ${fixed(opmStats.max, 1)}%` : "—"}</strong></div>
                      </>)}
                      <div className="er-mini-stat" style={qi.flags.length > 5 ? undefined : { marginTop: 10 }}><span>Net margin direction</span><strong>{readable(qi.margin_trend.net_margin_direction)}</strong></div>
                      <div className="er-mini-stat"><span>Net margin — latest</span><strong>{fmtNum(npmStats.latest, "%")}</strong></div>
                      <div className="er-mini-stat"><span>Net margin — range (low–high)</span><strong>{npmStats.min != null && npmStats.max != null ? `${fixed(npmStats.min, 1)}% – ${fixed(npmStats.max, 1)}%` : "—"}</strong></div>
                      </div>
                      <p className="er-muted" style={{ fontSize: 11, marginTop: 10 }}>
                        The direction compares the average of the last four quarters with that of the four before; a change of one point or less is stable. It needs eight quarters.
                      </p>
                    </div>
                    <div className="er-card er-card-flowing">
                      <div className="er-chart-title"><div><h3>What changed, trailing quarters</h3><p>Deterministic diagnostics over the last {Math.min(8, qi.quarters_available)} quarters on record, grouped by quarter — not AI commentary</p></div></div>
                      <div className={qi.flags.length > 5 ? "er-periods" : undefined}><GroupedFlagList
                        emptyMessage="No sequential-deceleration, margin-inflection, other-income-dependency or tax-rate flags raised in the trailing quarters on record."
                        flags={qi.flags}
                      /></div>
                    </div>
                  </div>
                  {periodsDesc.length > 0 && (
                    <div className="er-card er-card-flowing" style={{ marginTop: 16, overflow: "auto" }}>
                      <div className="er-chart-title"><div><h3>Every trailing quarter, not just the flagged ones</h3><p>The full series the diagnostics above were computed from — so a flag landing on the same calendar quarter across years is checkable, not asserted. Most recent quarter first.</p></div></div>
                      <table className="er-tight">
                        <thead><tr><th>Period</th><th className="er-right">Sales</th><th className="er-right">Sales QoQ</th>{!isLender && <th className="er-right">OPM</th>}<th className="er-right">Net margin</th><th className="er-right">PAT</th><th className="er-right">PAT QoQ</th><th>Flags raised this quarter</th></tr></thead>
                        <tbody>
                          {periodsDesc.map((p) => {
                            const flags = flagsByPeriod.get(p) || [];
                            return (
                              <tr key={p}>
                                <td>{p}</td>
                                <td className="er-right">{fmtNum(qi.series.sales?.[p] ?? null, "cr")}</td>
                                <td className="er-right"><ValueTag value={fmtDense(qi.qoq.sales?.[p] ?? null, "%")} kind={qi.qoq.sales?.[p] != null ? "calculated" : null} /></td>
                                {!isLender && <td className="er-right">{fmtNum(qi.series.opm?.[p] ?? null, "%")}</td>}
                                <td className="er-right">{fmtNum(netMarginSeries[p] ?? null, "%")}</td>
                                <td className="er-right">{fmtNum(qi.series.net_profit?.[p] ?? null, "cr")}</td>
                                <td className="er-right"><ValueTag value={qi.qoq.net_profit?.[p] != null ? fmtNum(qi.qoq.net_profit[p], "%") : qi.qoq.sales?.[p] != null && qi.series.net_profit?.[p] != null ? "n.m." : "—"} kind={qi.qoq.net_profit?.[p] != null ? "calculated" : null} /></td>
                                <td>{flags.length > 0 ? flags.join(", ") : <span className="er-muted">none</span>}</td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                      <TableKey kinds={["calculated"]} />
                    </div>
                  )}
                </>
              );
            })() : (
              <div className="er-callout er-callout-blue"><div className="er-icon">i</div><div><strong>Quarterly analysis</strong>{NA} for this company yet.</div></div>
            )}
          </section>

          {/* 04 Financial trajectory */}
          <section className="er-section" id="er-financials">
            <SectionHead n={no("financials")} name={<>Financial trajectory</>} title={<>Reported financials over the available history.</>}>
              {salesMargins.length > 0 ? `${salesMargins.length} fiscal years on record (${fyLabel(salesMargins[0].period)}–${fyLabel(salesMargins[salesMargins.length - 1].period)}).`
                : years.length > 0 ? `${years.length} fiscal years on record (${years[0]}–${years.at(-1)}).` : NA} <Tag kind="reported" />
            </SectionHead>
            <div className="er-stack">
              {salesMargins.length > 0 ? (
                <div className={`er-card er-chart-card${salesMargins.length <= FEW ? " er-chart-few" : ""}`}>
                  {/* Screener's table, not Yahoo's: a recently listed company has only one or two years on Yahoo (GROWW) */}
                  <div className="er-chart-title"><div><h3>{isLender ? "Income and net margin" : <>Sales &amp; margins</>}, {salesMargins.length}-year history</h3><p>Bars = {isLender ? "income" : "sales"} (₹ Cr); {isLender ? "line = net margin" : "lines = operating and net margin"} <Tag kind="reported" /></p></div></div>
                  <ComboTrendChart
                    barData={toSeries(salesMargins, "sales")} lineData={toSeries(salesMargins, isLender ? "npm" : "opm")} lineData2={isLender ? undefined : toSeries(salesMargins, "npm")}
                    barLabel={isLender ? "Income" : "Sales"} lineLabel={isLender ? "NPM %" : "OPM %"} line2Label="NPM %"
                    paper={PAPER_COMBO} barColor={CHART.bar} lineColor={isLender ? CHART.line2 : CHART.line} line2Color={CHART.line2}
                    barFormatter={inrAxis} lineFormatter={(v) => `${fixed(v, 0)}%`}
                    height={salesMargins.length <= FEW ? 190 : 250}
                  />
                  <ChartLegend items={[
                    { color: CHART.bar, edge: CHART.barEdge, label: isLender ? "Income" : "Sales", shape: "square" },
                    ...(isLender ? [] : [{ color: CHART.line, label: "OPM %", shape: "circle" as const }]),
                    { color: CHART.line2, label: "NPM %", shape: "broken" },
                  ]} />
                </div>
              ) : <div className="er-card"><p className="er-muted">{NA}</p></div>}
              {/* a lender has Screener's headline ROCE (below) but no yearly row */}
              {Object.values(mergedRoceSeries).some((v) => v != null) && <div className="er-card er-chart-card">
                {(() => {
                  const coveredYears = Object.values(mergedRoceSeries).filter((v) => v != null).length;
                  return (
                    <>
                      <div className="er-chart-title"><div><h3>ROCE, year by year</h3><p>Percent, as Screener prints it, by fiscal year <Tag kind={roceUsesScreener ? "reported" : "calculated"} /></p></div></div>
                      <div className="er-chart-table">
                      {coveredYears === 1 ? null : years.length > 1 && coveredYears > 0 ? (
                        <div><TrendChart data={mergedRoceSeries} color={P.green2} formatter={(v) => `${fixed(v, 1)}%`} height={210} curve="linear" flat /></div>
                      ) : <p className="er-muted">{NA}</p>}
                      {years.length > 1 && (
                        <table>
                          <thead><tr><th>Year</th><th className="er-right">ROCE</th>{!isLender && <th className="er-right">EBITDA margin</th>}</tr></thead>
                          <tbody>
                            {years.map((y) => (
                              <tr key={y}>
                                <td>{y}</td>
                                <td className="er-right"><ValueTag value={mergedRoceSeries[y] != null ? `${fixed(mergedRoceSeries[y]!, 1)}%` : "—"} kind={screenerRoceSeries[y] != null ? "reported" : mergedRoceSeries[y] != null ? "calculated" : null} /></td>
                                {!isLender && <td className="er-right">{marginFor(y) != null ? `${fixed(marginFor(y)!, 1)}%` : "—"}</td>}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      )}
                      </div>
                      <TableKey kinds={years.some((y) => screenerRoceSeries[y] == null && mergedRoceSeries[y] != null) ? ["reported", "calculated"] : ["reported"]} />
                      {coveredYears > 0 && coveredYears < years.length && (
                        <p className="er-muted" style={{ fontSize: 10.5, marginTop: 10 }}>{coveredYears} of {years.length} years shown: Screener gives no ROCE for the others.</p>
                      )}
                    </>
                  );
                })()}
              </div>}
            </div>
            <div className={`er-strip${isLender && roceLatest == null ? " er-strip-3" : ""}`}>
              {isLender ? (<>
                <MetricCard label="Net margin (latest)" value={fmtNum(metrics?.pat_margin ?? null, "%")} kind="calculated" />
                <MetricCard label="ROE (latest)" value={fmtNum(metrics?.roe ?? null, "%")} foot="Screener" kind="reported" />
                <MetricCard label="Return on assets" value={fmtNum(metrics?.roa ?? null, "%")} kind="calculated" />
                {roceLatest != null && <MetricCard label="ROCE (latest)" value={fmtNum(roceLatest, "%")} foot="Screener" kind="reported" />}
              </>) : (<>
                <MetricCard label="EBITDA margin (latest)" value={fmtNum(ebitdaMarginLatest, "%")} kind="reported" />
                <MetricCard label="ROCE (latest)" value={fmtNum(roceLatest, "%")} foot="Screener" kind="reported" />
                <MetricCard label="FCF / PAT" value={fmtNum(metrics?.fcf_to_pat ?? null, "%")} kind="calculated" />
                <MetricCard label="CFO / PAT" value={fmtNum(metrics?.cfo_to_pat ?? null, "%")} kind="calculated" />
              </>)}
            </div>
            {valuationHistory.length >= 2 && (
              <div className={`er-card er-chart-card${valuationHistory.length <= FEW ? " er-chart-few" : ""}`} style={{ marginTop: 16 }}>
                <div className="er-chart-title"><div><h3>EPS{hasPe && <> &amp; P/E</>}, {valuationHistory.length}-year history</h3><p>{hasPe ? "Bars = EPS; line = P/E" : "Earnings per share. No P/E: the shares were not listed when these years ended, or the years made a loss"} <Tag kind="reported" /></p></div></div>
                <ComboTrendChart
                  barData={toSeries(valuationHistory, "eps")} lineData={toSeries(valuationHistory, "pe")}
                  barLabel="EPS" lineLabel="P/E"
                  paper={PAPER_COMBO} barColor={CHART.bar} lineColor={CHART.line2}
                  barFormatter={(v) => `₹${fixed(v, 1)}`} lineFormatter={(v) => `${fixed(v, 1)}x`}
                  height={valuationHistory.length <= FEW ? 180 : 220}
                />
                <ChartLegend items={[
                  { color: CHART.bar, edge: CHART.barEdge, label: "EPS", shape: "square" },
                  ...(hasPe ? [{ color: CHART.line2, label: "P/E", shape: "broken" as const }] : []),
                ]} />
              </div>
            )}
          </section>

          {/* 05 P&L quality & structure */}
          <section className="er-section" id="er-pl">
            <SectionHead n={no("pl")} name={<>P&amp;L quality &amp; structure</>} title={<>Margin durability, growth velocity and earnings quality.</>}>
              {pli?.period ? `${pli.period} · ${basis}.` : NA} <Tag kind="calculated" />
            </SectionHead>
            {pli?.period ? (
              <>
                {(() => {
                  const latest = pli.cascade[pli.period];
                  const cascadeSteps: WaterfallStep[] = latest
                    ? ([
                        { label: isLender ? "Income" : "Revenue", value: latest.revenue },
                        ...(isLender ? [] : [{ label: "EBITDA", value: latest.ebitda }, { label: "EBIT", value: latest.ebit }]),
                        { label: "PBT", value: latest.pbt },
                        { label: "PAT", value: latest.pat },
                      ] as { label: string; value: number | null }[]).filter((s): s is WaterfallStep => s.value !== null)
                    : [];
                  if (cascadeSteps.length === 0) return null;
                  return (
                    <div className="er-card er-chart-card" style={{ marginBottom: 16 }}>
                      <div className="er-chart-title"><div><h3>Income cascade</h3><p>₹ Cr · {pli.period} · {basis} <Tag kind="reported" /></p></div></div>
                      <div className="er-bridge"><WaterfallChart steps={cascadeSteps} formatter={inrAxis} height={235} paper={PAPER_BRIDGE} /></div>
                      <ChartLegend items={[
                        { color: CHART.total, label: isLender ? "Income / PBT / PAT (totals)" : "Revenue / EBITDA / EBIT / PBT / PAT (totals)", shape: "square" },
                        { color: CHART.up, edge: CHART.upEdge, label: "Increase to next total", shape: "square" },
                        { color: CHART.down, edge: CHART.downEdge, label: "Decrease to next total", shape: "square" },
                      ]} />
                      {metrics?.gross_margin != null && <p className="er-muted" style={{ fontSize: 11, marginTop: 8 }}>Gross margin, sales less the cost of materials in Screener's breakdown: {fixed(metrics.gross_margin, 1)}% in the latest year.</p>}
                    </div>
                  );
                })()}
                {pli.not_applicable && <div className="er-callout er-callout-blue" style={{ marginBottom: 16 }}><div className="er-icon">i</div><div><strong>Read as a financial company</strong>{pli.not_applicable}</div></div>}
                <div className="er-cols">
                  {!pli.not_applicable && <div className="er-card er-span er-master">
                    <div className="er-chart-title"><div><h3>P&amp;L master score</h3><p>Method {versionWords(pli.score.algorithm_version)}</p></div></div>
                    <div className="er-mini-stat"><span>Master P&amp;L score</span><strong>{fixed(pli.score.master_pl_score, 1) ?? "—"}/100</strong></div>
                    <div className="er-mini-stat"><span>Classification</span><strong>{readable(pli.score.classification)}</strong></div>
                    <table style={{ marginTop: 10 }}>
                      <thead><tr><th>Component</th><th className="er-right">Weight</th><th className="er-right">Score</th></tr></thead>
                      <tbody>
                        {([
                          ["M1 · Sector margin", "25%", pli.score.components.M1],
                          ["M2 · Margin headroom", "20%", pli.score.components.M2],
                          ["M3 · Doubling velocity", "20%", pli.score.components.M3],
                          ["M4 · Earnings quality", "20%", pli.score.components.M4],
                          ["M5 · Structural ratio", "15%", pli.score.components.M5],
                        ] as [string, string, number | null][]).map(([label, weight, v]) => (
                          <tr key={label}><td>{label}</td><td className="er-right">{weight}</td><td className="er-right">{v ?? "—"}</td></tr>
                        ))}
                      </tbody>
                    </table>
                    <p className="er-muted er-said" style={{ fontSize: 10.5, marginTop: 10, lineHeight: 1.5 }}>
                      <span><strong>M1</strong> where PAT margin ranks vs. sector peers (percentile)<Sep> · </Sep></span>
                      <span><strong>M2</strong> room for margins to expand, combined with the growth trend<Sep> · </Sep></span>
                      <span><strong>M3</strong> how fast revenue is compounding (years to double)<Sep> · </Sep></span>
                      <span><strong>M4</strong> how much of profit before tax comes from the business itself, not from other income or one-off items<Sep> · </Sep></span>
                      <span><strong>M5</strong> how much of consolidated revenue is the parent vs. subsidiaries (a missing component's weight is redistributed across the rest, never scored as zero). <Tag kind="calculated" /></span>
                    </p>
                  </div>}
                  <div className="er-card">
                    <div className="er-chart-title"><div><h3>Margin quality</h3><p>Direction &amp; stability</p></div></div>
                    {!pli.not_applicable && <div className="er-mini-stat"><span>EBITDA margin</span><strong>{fmtNum(pli.margins.ebitda_margin, "%")} · {directionWords(pli.margins.ebitda_margin_direction, pli.margins.ebitda_margin_window)}</strong></div>}
                    <div className="er-mini-stat"><span>PAT margin</span><strong>{fmtNum(pli.margins.pat_margin, "%")} · {directionWords(pli.margins.margin_direction, pli.margins.margin_window)}</strong></div>
                    <div className="er-mini-stat"><span>{averageLabel(pli.margins.stability.avg_years)} avg PAT margin</span><strong>{fmtNum(pli.margins.stability.avg_5y, "%")}</strong></div>
                    <div className="er-mini-stat"><span>Stability</span><strong>{readable(pli.margins.stability.classification)}</strong></div>
                    {!pli.not_applicable && <div className="er-mini-stat"><span>Margin headroom to the best peers</span><strong>{pairText(fmtNum(pli.margin_headroom.headroom_pct, "%"), readable(pli.margin_headroom.classification))}</strong></div>}
                  </div>
                

                  <div className="er-card">
                    <div className="er-chart-title"><div><h3>Growth velocity — doubling time</h3><p>Empirical where possible, CAGR-estimated otherwise</p></div></div>
                    <div className="er-mini-stat">
                      <span>Revenue doubling</span>
                      <strong>{pairText(doublingLabel(pli.doubling.revenue), readable(pli.doubling.revenue.speed))}</strong>
                    </div>
                    <div className="er-mini-stat">
                      <span>PAT doubling</span>
                      <strong>{pairText(doublingLabel(pli.doubling.pat), readable(pli.doubling.pat.speed))}</strong>
                    </div>
                    <p className="er-muted" style={{ fontSize: 12, marginTop: 10 }}>
                      {pli.doubling.velocity_comparison === "PAT_FASTER" ? "PAT is compounding faster than revenue — consistent with margin expansion / operating leverage."
                        : pli.doubling.velocity_comparison === "PAT_SLOWER" ? "PAT is compounding slower than revenue — consistent with margin compression or cost pressure."
                        : pli.doubling.velocity_comparison === "ROUGHLY_SAME" ? "PAT and revenue are doubling at a similar pace — stable underlying economics."
                        : "Insufficient data to compare revenue and PAT growth velocity."} <Tag kind="calculated" />
                    </p>
                  </div>
                  {!pli.not_applicable && <div className="er-card er-span">
                    <div className="er-chart-title"><div><h3>Core profit share</h3><p>Where the profit before tax comes from <Tag kind="calculated" /></p></div></div>
                    <div className="er-core"><CoreProfitShare eq={pli.earnings_quality} l={REPORT_LOOK} /></div>
                  </div>}
                

                  <div className="er-card">
                    <div className="er-chart-title"><div><h3>Corporate structure</h3><p>Standalone vs. consolidated</p></div></div>
                    <div className="er-mini-stat"><span>Standalone revenue</span><strong>{fmtNum(pli.structure.standalone_revenue, "cr")}</strong></div>
                    <div className="er-mini-stat">
                      <span>Consolidated revenue</span>
                      <strong>
                        {pli.structure.consolidated_revenue != null
                          ? fmtNum(pli.structure.consolidated_revenue, "cr")
                          : pli.structure.consolidated_ever_reported
                            ? NA
                            : "No consolidated filing (standalone-only)"}
                      </strong>
                    </div>
                    <div className="er-mini-stat">
                      <span>The parent company's own share of group sales</span>
                      <strong>
                        {pli.structure.csr != null
                          ? pairText(`${fixed(pli.structure.csr * 100, 0)}%`, CSR_WORDS[pli.structure.csr_band ?? ""] ?? readable(pli.structure.csr_band))
                          : pli.structure.consolidated_ever_reported ? NA : "N/A — standalone-only"}
                      </strong>
                    </div>
                    <div className="er-mini-stat"><span>Structure</span><strong>{pli.structure.sotp_required ? "Sum-of-the-parts required" : "Single business"}{pli.structure.segment_count > 0 ? ` · ${pli.structure.segment_count} material segment(s)` : ""}</strong></div>
                    {pli.structure.segment_names.length > 0 && (
                      <p className="er-muted" style={{ fontSize: 12, marginTop: 8 }}>Segments: {pli.structure.segment_names.join(", ")}.</p>
                    )}
                    {!pli.structure.consolidated_ever_reported && (
                      <p className="er-muted" style={{ fontSize: 12, marginTop: 8 }}>
                        Screener shows no consolidated accounts for this company: it files standalone ones only, which is not a gap in the data.
                      </p>
                    )}
                  </div>
                  {pli.diagnostics.operating_leverage && <div className="er-card">
                    <div className="er-chart-title"><div><h3>Operating leverage</h3><p>How EBITDA and PAT move relative to revenue</p></div></div>
                    <div className="er-mini-stat"><span>EBITDA vs. revenue</span><strong>{readable(pli.diagnostics.operating_leverage.ebitda_vs_revenue)}</strong></div>
                    <div className="er-mini-stat"><span>Operating leverage</span><strong>{readable(pli.diagnostics.operating_leverage.operating_leverage)}</strong></div>
                    <div className="er-mini-stat"><span>PAT vs. EBITDA</span><strong>{readable(pli.diagnostics.operating_leverage.pat_vs_ebitda)}</strong></div>
                    {pli.diagnostics.margin_cascade_break && (
                      <p className="er-muted" style={{ fontSize: 12, marginTop: 8 }}>
                        Margin cascade break detected ({pli.diagnostics.margin_cascade_break.severity}, {readable(pli.diagnostics.margin_cascade_break.type)}):{" "}
                        {pli.diagnostics.margin_cascade_break.likely_drivers.join(", ")}.
                      </p>
                    )}
                  </div>}
                </div>

                <div className="er-card" style={{ marginTop: 16 }}>
                  <div className="er-chart-title"><div><h3>Diagnostic flags</h3><p>Deterministic signals raised from the P&amp;L cascade</p></div></div>
                  <FlagList items={pli.diagnostic_flags.map((f) => ({
                    label: readable(f),
                    tone: (f === "margin_expansion_candidate" || f === "near_sector_peak") ? "good" as const : "watch" as const,
                  }))} />
                </div>
              </>
            ) : (
              <div className="er-callout er-callout-blue"><div className="er-icon">i</div><div><strong>P&amp;L Intelligence</strong>{NA} for this company/statement type.</div></div>
            )}
          </section>

          {/* 06 Balance sheet architecture */}
          <section className="er-section" id="er-bs">
            <SectionHead n={no("bs")} name={<>Balance sheet architecture</>} title={<>How the business is funded and how it deploys capital.</>}>
              {bsi?.period ? `${bsi.period} · ${basisWords(bsi.filed_basis ?? bsi.statement_type, bsi.single_statement_source)}.` : NA} <Tag kind="reported" />
            </SectionHead>
            {credit && credit.letters > 0 && <CreditRatingCard credit={credit} />}
            {bsi?.period && bsi.balance_sheet_integrity.status !== "BALANCE_SHEET_INTEGRITY_ERROR" ? (
              <>
                <div className="er-verdict er-card" style={{ marginBottom: 16 }}>
                  <div className="er-accent-line" />
                  <h3>{bsi.archetype.classification === "NOT_APPLICABLE" ? "Read as a financial company" : readable(bsi.archetype.classification)} <Tag kind="calculated" /></h3>
                  {bsi.archetype.evidence.length > 0 && (
                    <ul style={{ padding: 0, listStyle: "none" }}>
                      {bsi.archetype.evidence.map((e, i) => <li key={i}>{e}</li>)}
                    </ul>
                  )}
                </div>

                {bsi.archetype.classification === "NOT_APPLICABLE" && bsi.financial_institution_summary ? (
                  <div className="er-strip">
                    {bsi.financial_institution_summary.deposits != null && <MetricCard label="Deposits" value={fmtNum(bsi.financial_institution_summary.deposits, "cr")} kind="reported" />}
                    <MetricCard label="Borrowings" value={fmtNum(bsi.financial_institution_summary.borrowings, "cr")} kind="reported" />
                    <MetricCard label="Investments" value={fmtNum(bsi.financial_institution_summary.investments, "cr")} kind="reported" />
                    <MetricCard label="Total assets" value={fmtNum(bsi.financial_institution_summary.total_assets, "cr")} kind="reported" />
                  </div>
                ) : (
                  <div className="er-stack er-wide">
                    <div className="er-card er-card-flowing">
                      <div className="er-chart-title"><div><h3>Leverage &amp; capital efficiency</h3></div></div>
                      <div className="er-facts">
                      <div className="er-mini-stat er-key-fig"><span>Debt / equity</span><strong>{fmtNum(bsi.derived_metrics.debt_to_equity, "x")}</strong></div>
                      {bsi.derived_metrics.borrowings_split && <div className="er-mini-stat"><span>Borrowings, short-term and long-term (Screener)</span><strong>{fmtNum(bsi.derived_metrics.borrowings_split.short, "cr")} and {fmtNum(bsi.derived_metrics.borrowings_split.long, "cr")}</strong></div>}
                      {bsi.derived_metrics.net_debt != null ? (<>
                        <div className="er-mini-stat er-key-fig"><span>{bsi.derived_metrics.net_cash_position ? "Net cash" : "Net debt"}</span><strong>{fmtNum(Math.abs(bsi.derived_metrics.net_debt), "cr")}</strong></div>
                        {bsi.derived_metrics.net_debt_parts && <p className="er-muted" style={{ fontSize: 11, margin: "2px 0 4px" }}>{netDebtText(bsi.derived_metrics.net_debt_parts)}</p>}
                        <div className="er-mini-stat"><span>Net debt / EBITDA</span><strong>{fmtNum(bsi.derived_metrics.net_debt_to_ebitda, "x")}</strong></div>
                      </>) : (<>
                        {/* no cash figure for this period: borrowings are not net debt, so the latest annual figure is shown, with its year */}
                        <div className="er-mini-stat"><span>Borrowings ({bsi.period})</span><strong>{fmtNum(bsi.liabilities?.borrowings ?? null, "cr")}</strong></div>
                        <div className="er-mini-stat"><span>Net debt{latestYear ? ` (${latestYear}, annual)` : ""}: borrowings − cash &amp; equivalents</span><strong>{fmtNum(metrics?.net_debt != null ? metrics.net_debt / 1e7 : null, "cr")}</strong></div>
                        <div className="er-mini-stat"><span>Net debt / EBITDA{latestYear ? ` (${latestYear})` : ""}</span><strong>{fmtNum(metrics?.net_debt_to_ebitda ?? null, "x")}</strong></div>
                      </>)}
                      <div className="er-mini-stat er-key-fig"><span>ROCE (Screener)</span><strong>{fmtNum(roceLatest, "%")}</strong></div>
                      {bsi.finance_arm && <p className="er-muted" style={{ fontSize: 11.5, marginTop: 8 }}>{keep(bsi.finance_arm.sentence)}</p>}
                      <div className="er-mini-stat"><span>What drives it: EBIT margin × capital turnover</span><strong>{pairText(fmtNum(bsi.derived_metrics.ebit_margin, "%"), fmtNum(bsi.derived_metrics.capital_employed_turnover, "x"), " × ")}</strong></div>
                      </div>
                      <div className="er-compare er-compare-run"><RoceNote b={bsi.derived_metrics.roce_bridge} l={REPORT_LOOK} /></div>
                    </div>
                    <div className="er-card er-card-flowing">
                      <div className="er-chart-title"><div><h3>Working capital</h3><p>Receivable days against sales; inventory and payable days against the cost of materials</p></div></div>
                      {(() => {
                        const lp = bsi.working_capital.latest_period || "";
                        return (
                          <>
                            <div className="er-facts">
                            <div className="er-mini-stat"><span>Days sales outstanding</span><strong>{fmtNum(bsi.working_capital.dso_series?.[lp], "days")}</strong></div>
                            <div className="er-mini-stat"><span>Inventory days</span><strong>{fmtNum(bsi.working_capital.dio_series?.[lp], "days")}</strong></div>
                            <div className="er-mini-stat"><span>Days payable outstanding{bsi.working_capital.dpo_source_latest ? ` (${bsi.working_capital.dpo_source_latest})` : ""}</span><strong>{fmtNum(bsi.working_capital.dpo_series?.[lp], "days")}</strong></div>
                            <div className="er-mini-stat"><span>Cash conversion cycle{bsi.working_capital.ccc_payables_basis === "excludes_payables" ? " (Screener, payables not netted)" : bsi.working_capital.ccc_payables_basis === "filed_payables" ? " (receivable + inventory days − payable days)" : ""}</span><strong>{fmtNum(bsi.working_capital.ccc_latest, "days")}</strong></div>
                            <div className="er-mini-stat"><span>Current ratio</span><strong>{fmtNum(bsi.working_capital.current_ratio_latest, "x")}</strong></div>
                            </div>
                            <div className="er-compare"><WorkingCapitalMeasures m={bsi.working_capital.measures} muted="var(--er-muted)" text="var(--er-deep)" /></div>
                          </>
                        );
                      })()}
                    </div>
                  </div>
                )}

                <div className="er-stack" style={{ marginTop: 16 }}>
                  <div className="er-card">
                    {(() => {
                      return <div className="er-chart-title"><div><h3>Risk flags</h3><p>{flagCount(bsi.risk_flags)}</p></div></div>;
                    })()}
                    <FlagList emptyMessage="None of the rules that could be checked was met." items={bsi.risk_flags.filter((f) => f.status === "TRIGGERED").map((f) => ({
                      label: readable(f.flag_id), detail: f.evidence.join("; ") || undefined, tone: f.severity === "RED" ? "risk" as const : "watch" as const,
                    }))} />
                    <NotRaised flags={bsi.risk_flags.map((f) => ({ name: f.flag_id, status: f.status, why: f.evidence[0] }))} />
                  </div>
                  <div className="er-card er-with-last">
                    <div className="er-chart-title"><div><h3>Data coverage</h3><p>How many of this section's figures are on file</p></div></div>
                    <CoverageNote c={bsi.coverage} l={REPORT_LOOK} />
                  </div>
                </div>
              </>
            ) : bsi?.balance_sheet_integrity.status === "BALANCE_SHEET_INTEGRITY_ERROR" ? (
              <div className="er-callout er-callout-risk">
                <div className="er-icon">!</div>
                <div><strong>Balance sheet failed the accounting-identity check</strong>Analysis withheld for {bsi.period} rather than shown on unreliable data.</div>
              </div>
            ) : (
              <div className="er-callout er-callout-blue"><div className="er-icon">i</div><div><strong>Balance Sheet Intelligence</strong>{NA} for this company/statement type.</div></div>
            )}
          </section>

          {/* 07 Cash flow quality */}
          <section className="er-section" id="er-cf">
            <SectionHead n={no("cf")} name={<>Cash flow quality</>} title={<>Where cash actually came from and where it went.</>}>
              {cfi?.period ? `${cfi.period} · ${basisWords(cfi.filed_basis ?? cfi.statement_type, cfi.single_statement_source)}.` : NA} <Tag kind="reported" />
            </SectionHead>
            {cfi?.period && cfi.not_applicable ? (
              <>
                <div className="er-callout er-callout-blue" style={{ marginBottom: 16 }}><div className="er-icon">i</div><div><strong>Not read as an operating business</strong>{cfi.not_applicable}</div></div>
                <div className="er-strip er-strip-3">
                  <MetricCard label="Cash from operations" value={fmtNum(cfi.reconciliation.cash_bridge.cfo, "cr")} foot="falls when more is lent" kind="reported" />
                  <MetricCard label="Cash from investing" value={fmtNum(cfi.reconciliation.cash_bridge.cfi, "cr")} kind="reported" />
                  <MetricCard label="Cash from financing" value={fmtNum(cfi.reconciliation.cash_bridge.cff, "cr")} kind="reported" />
                </div>
              </>
            ) : cfi?.period ? (
              <>
                <div className="er-verdict er-card" style={{ marginBottom: 16 }}>
                  <div className="er-accent-line" />
                  <h3>{readable(cfi.archetype.classification)} <Tag kind="calculated" /></h3>
                  {cfi.archetype.evidence.length > 0 && (
                    <ul style={{ padding: 0, listStyle: "none" }}>
                      {cfi.archetype.evidence.map((e, i) => <li key={i}>{e}</li>)}
                    </ul>
                  )}
                </div>

                <div className="er-card er-pairs">
                  <div className="er-chart-title"><div><h3>Investing &amp; financing</h3></div></div>
                  <div className="er-mini-stat"><span>Loans in the year</span><strong>{readable(cfi.financing.debt_financing.classification)}</strong></div>
                  <div className="er-mini-stat"><span>Dividends paid</span><strong>{fmtNum(cfi.financing.dividend_analysis.dividends_paid == null ? null : Math.abs(cfi.financing.dividend_analysis.dividends_paid), "cr")}{cfi.financing.dividend_analysis.dividend_to_cfo_pct != null ? ` (${fmtNum(cfi.financing.dividend_analysis.dividend_to_cfo_pct, "%")} of CFO)` : ""}</strong></div>
                  {cfi.investing.asset_sale_dependency?.triggered && (
                    <p className="er-muted" style={{ fontSize: 12, marginTop: 6 }}>Investing cash flow relies materially on asset/investment sales this period.</p>
                  )}
                </div>
                <div className="er-cols">
                  <div className="er-card">
                    <div className="er-chart-title"><div><h3>Cash from operations, checked</h3><p>Profit before working-capital changes, less tax, plus or minus working capital</p></div></div>
                    <div className="er-mini-stat"><span>Cash from operations, as Screener reports it</span><strong>{fmtNum(cfi.reconciliation.cash_bridge.cfo, "cr")}</strong></div>
                    <div className="er-mini-stat"><span>Added up from its lines</span><strong>{fmtNum(cfi.reconciliation.cfo_bridge.computed_cfo, "cr")}</strong></div>
                    <div className="er-mini-stat"><span>Do the two agree?</span><strong>{({ VALID: "Yes", DIVERGENT: "No" } as Record<string, string>)[cfi.reconciliation.cfo_bridge_check.status] ?? readable(cfi.reconciliation.cfo_bridge_check.status)}</strong></div>
                    {cfi.reconciliation.cfo_bridge_check.status === "DIVERGENT" && (
                      <p className="er-muted" style={{ fontSize: 12, marginTop: 6 }}>Diverges from reported CFO by {fmtNum(cfi.reconciliation.cfo_bridge_check.difference_pct, "%")} — likely an exceptional/one-off item.</p>
                    )}
                  </div>
                  <div className="er-card">
                    <div className="er-chart-title"><div><h3>Cash conversion</h3><p>{CASH_RATIO_NAME}</p></div></div>
                    <div className="er-mini-stat"><span>{cashRatioYear(cfi.period)}{cashRatioSum(cfi) ? `: ${cashRatioSum(cfi)}` : ""}</span><strong>{fmtNum(cfi.conversion.latest.ratio_pct, "%")} · {cfi.conversion.latest.band || "—"}</strong></div>
                    <div className="er-mini-stat"><span>The year before</span><strong>{fmtNum(cfi.conversion.prior_ratio_pct ?? null, "%")}</strong></div>
                    <div className="er-mini-stat"><span>Against the year before</span><strong>{readable(cfi.conversion.trend)}</strong></div>
                    <div className="er-mini-stat"><span>{cumulativeLabel(cfi.conversion.cumulative_3y?.periods_used)}</span><strong>{fmtNum(cfi.conversion.cumulative_3y?.cumulative_cfo_to_operating_profit_pct, "%")}</strong></div>
                    <OtherDuesNote d={cfi.conversion.other_dues} l={REPORT_LOOK} />
                  </div>
                

                  <div className="er-card er-span">
                    <div className="er-chart-title"><div><h3>Free cash flow</h3><p>Two definitions, both named <Tag kind="reported" /></p></div></div>
                    <div className={cfi.free_cash_flow.reconciliation ? "er-core er-fcf" : undefined}><FreeCashFlowNote fcf={cfi.free_cash_flow} l={REPORT_LOOK} /></div>
                  </div>
                </div>

                <div className="er-grid er-grid-2" style={{ marginTop: 16 }}>
                  <div className="er-card">
                    {(() => {
                      return <div className="er-chart-title"><div><h3>Risk flags</h3><p>{flagCount(cfi.risk_flags)}</p></div></div>;
                    })()}
                    <FlagList emptyMessage="None of the rules that could be checked was met." items={cfi.risk_flags.filter((f) => f.status === "TRIGGERED").map((f) => ({
                      label: readable(f.flag_id), detail: f.evidence.join("; ") || undefined, tone: f.severity === "RED" ? "risk" as const : "watch" as const,
                    }))} />
                    <NotRaised flags={cfi.risk_flags.map((f) => ({ name: f.flag_id, status: f.status, why: f.evidence[0] }))} />
                  </div>
                  <div className="er-card">
                    <div className="er-chart-title"><div><h3>Forensic patterns</h3><p>{cfi.forensic_patterns.filter((p) => p.status === "TRIGGERED" || p.status === "OBSERVED").length} active of {cfi.forensic_patterns.length} evaluated — a smaller, more specific set of cash-vs-earnings warning signs (e.g. profit growing while cash doesn't, receivables/inventory quietly eating cash) than the Risk Flags list to the left; "observation" means the pattern is present but isn't itself a red flag on its own.</p></div></div>
                    <FlagList emptyMessage="None of the patterns that could be checked was found." items={cfi.forensic_patterns.filter((p) => p.status === "TRIGGERED" || p.status === "OBSERVED").map((p) => ({
                      label: readable(p.pattern_id) + (p.status === "OBSERVED" ? " (observation, not a risk)" : ""), detail: p.evidence.join("; ") || undefined, tone: "watch" as const,
                    }))} />
                    <NotRaised flags={cfi.forensic_patterns.map((p) => ({ name: p.pattern_id, status: p.status, why: p.evidence[0] }))} />
                  </div>
                </div>

                <div className="er-card er-with-last" style={{ marginTop: 16 }}>
                  <div className="er-chart-title"><div><h3>Data coverage</h3><p>How many of this section's figures are on file</p></div></div>
                  <CoverageNote c={cfi.coverage} l={REPORT_LOOK} />
                </div>
              </>
            ) : (
              <div className="er-callout er-callout-blue"><div className="er-icon">i</div><div><strong>Cash Flow Intelligence</strong>{NA} for this company/statement type.</div></div>
            )}
          </section>

          {/* 08 ROE-driven valuation — lenders only */}
          {bankRoe?.available && bankRoe.start && (
            <section className="er-section" id="er-roe">
              <SectionHead n={no("roe")} name={<>ROE-driven valuation</>} title={<>A lender's return comes from ROE compounding book value, not the P/E multiple.</>}>
              Static snapshot of the default scenario — the ROE &amp; Valuation tab has the full interactive 10-year simulator. <Tag kind="calculated" />
            </SectionHead>
              <div className="er-strip">
                <MetricCard label="Run-rate ROE" value={fmtNum(bankRoe.start.run_rate_roe, "%")} foot={bankRoe.start.run_rate_source} kind="reported" />
                <MetricCard label="Price / book" value={`${fixed(bankRoe.start.pb, 2)}x`} foot={`₹${fixed(bankRoe.start.price, 2)} on BV ₹${fixed(bankRoe.start.bvps, 1)}`} kind="reported" />
                <MetricCard label="Market-implied ROE" value={fmtNum(bankRoe.valuation_check?.market_implied_roe ?? null, "%")} foot={bankRoe.valuation_check ? `at COE ${bankRoe.valuation_check.coe}% / growth ${bankRoe.valuation_check.long_run_growth}%` : undefined} kind="calculated" />
                <MetricCard label="Payout ratio" value={fmtNum(bankRoe.start.payout_pct, "%")} kind="reported" />
              </div>
              <div className="er-grid er-grid-2" style={{ marginTop: 16 }}>
                <div className="er-card">
                  <div className="er-chart-title"><div><h3>Self-funded growth</h3><p>Self-funded growth = ROE × (1 − payout)</p></div></div>
                  <p style={{ fontSize: 13, color: "var(--er-muted)" }}>
                    At <b>{fmtNum(bankRoe.start.run_rate_roe, "%")}</b> ROE and a <b>{fmtNum(bankRoe.start.payout_pct, "%")}</b> payout, this lender funds about{" "}
                    <b>{bankRoe.sustainability ? fmtNum(bankRoe.sustainability.self_funded_growth, "%") : NA}</b> growth from retained profit alone
                    {bankRoe.start.balance_sheet_growth_pct != null ? <> against a balance sheet that grew <b>{fmtNum(bankRoe.start.balance_sheet_growth_pct, "%")}</b> last year</> : ""}.
                    {bankRoe.sustainability?.crossover_roe != null ? (bankRoe.start.balance_sheet_growth_pct ?? 0) > (bankRoe.sustainability.self_funded_growth ?? 0)
                      ? <> Closing that gap without new shares would need an ROE of about <b>{fmtNum(bankRoe.sustainability.crossover_roe, "%")}</b>.</>
                      : <> An ROE of about <b>{fmtNum(bankRoe.sustainability.crossover_roe, "%")}</b> would have been enough for that growth, so no new shares were needed for it.</> : ""} <Tag kind="calculated" />
                  </p>
                </div>
                <div className="er-card">
                  <div className="er-chart-title"><div><h3>DuPont — latest FY</h3><p>ROE = ROA × leverage</p></div></div>
                  {(() => {
                    const d = bankRoe.dupont?.at(-1);
                    return d ? (
                      <>
                        <div className="er-mini-stat"><span>ROE</span><strong>{fmtNum(d.roe, "%")}</strong></div>
                        <div className="er-mini-stat"><span>ROA</span><strong>{fixed(d.roa, 2)}%</strong></div>
                        <div className="er-mini-stat"><span>Leverage</span><strong>{fixed(d.leverage, 1)}x</strong></div>
                        <div className="er-mini-stat"><span>Equity growth</span><strong>{fmtNum(d.equity_growth, "%")}</strong></div>
                      </>
                    ) : <p className="er-muted">{NA}</p>;
                  })()}
                </div>
              </div>
              {bankRoe.checklist && bankRoe.checklist.length > 0 && (
                <div className="er-card" style={{ marginTop: 16 }}>
                  <div className="er-chart-title"><div><h3>What to check each quarter</h3><p>Not the share price — these, in this order</p></div></div>
                  <div className="er-grid er-grid-2">
                    {bankRoe.checklist.map((c, i) => (
                      <div key={c.key} className="er-mini-stat" style={{ display: "block" }}>
                        <span style={{ fontWeight: 700, color: "var(--er-deep)" }}>{i + 1}. {c.title}</span>
                        {c.value != null && <strong style={{ marginLeft: 8 }}>{fixed(c.value, 1)} {c.unit}</strong>}
                        <p className="er-muted" style={{ fontSize: 11.5, marginTop: 2 }}>{c.why}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
              {bankRoe.insights && bankRoe.insights.length > 0 && (
                <div className="er-callout er-callout-blue" style={{ marginTop: 16 }}>
                  <div className="er-icon">i</div>
                  <div><strong>Reading this simulator</strong>{bankRoe.insights.join(" ")}</div>
                </div>
              )}
              {bankRoe.disclaimer && <p className="er-peer-note" style={{ marginTop: 12 }}>{bankRoe.disclaimer}</p>}
            </section>
          )}

          {/* How the score is made: its own section (user, 26 Dec 2026) */}
          {analysis.score_breakdown && (
            <section className="er-section" id="er-score">
              <div className="er-score">
                <ScoreExplained data={analysis.score_breakdown} look={{ ...SCORE_LOOK, keep }} head={
                  <SectionHead n={no("score")} name={<>How the score is made</>} title={<>Every part of the {fixed(analysis.score_breakdown.overall, 1)}, with its own measures.</>}>
                    Each measure gets a score from 0 to 100 by a fixed rule, printed under its name. <Tag kind="calculated" />
                  </SectionHead>} />
              </div>
            </section>
          )}

          {/* 09 Scoring & multiples */}
          <section className="er-section" id="er-valuation">
            <div className="er-open">
            <SectionHead n={no("valuation")} name={<>Scoring &amp; multiples</>} title={<>Score composition and multiples in context.</>}>
              Every sub-score below feeds the overall {fixed(analysis.overall_score, 1) ?? "—"}/100 at its stated weight. <Tag kind="calculated" />
            </SectionHead>
            {dimEntries.length > 0 && (
              <div className="er-pair">
                <div className="er-card er-chart-card">
                  <div className="er-chart-title"><div><h3>Score breakdown</h3><p>Category scores, 0–100 <Tag kind="calculated" /></p></div></div>
                  <div className="er-radar"><RadarScoreChart scores={scores ?? null} height={300} upright /></div>
                </div>
                {weightSlices.length > 0 && (
                  <div className="er-card er-chart-card">
                    <div className="er-chart-title"><div><h3>What each part counts for</h3><p>Share of the overall score, over the parts that could be measured <Tag kind="calculated" /></p></div></div>
                    <DonutChart data={weightSlices} formatter={(v) => `${fixed(v * 100, 1)}%`} height={170} edge={P.green} />
                  </div>
                )}
              </div>
            )}
            </div>
            <div className="er-grid er-grid-2 er-under-charts" style={{ marginTop: 18 }}>
              <div className="er-card">
                <div className="er-chart-title"><div><h3>Score composition</h3><p>Shares over the measured parts; section {no("score")} shows how each score is made</p></div></div>
                {dimEntries.map((d) => (
                  <div key={d.key}>
                    <div className="er-mini-stat">
                      <span>{d.label.charAt(0).toUpperCase() + d.label.slice(1)} ({fixed((shareOf(d.key) ?? 0) * 100, 1)}% of the total)</span>
                      <strong>{d.value != null ? fixed(d.value, 1) : "—"}</strong>
                    </div>
                    {d.note && <p className="er-muted" style={{ fontSize: 11, margin: "4px 0 6px" }}>{d.note}</p>}
                    {d.key === "growth" && scores?.growth_annual != null && (
                      <div className="er-mini-stat" style={{ paddingLeft: 12, fontSize: 11.5, color: "var(--er-muted)" }}>
                        <span>Annual (FY CAGR) {scores.growth_quarterly != null ? "· 35% of blend" : ""}</span>
                        <span>{scores.growth_annual}</span>
                      </div>
                    )}
                    {d.key === "growth" && scores?.growth_quarterly != null && (
                      <div className="er-mini-stat" style={{ paddingLeft: 12, fontSize: 11.5, color: "var(--er-muted)" }}>
                        <span>Quarterly (last 4Q vs prior 4Q) · 65% of blend</span>
                        <span>{scores.growth_quarterly}</span>
                      </div>
                    )}
                  </div>
                ))}
                {/* the deduction was in the score but never on the page (Airtel, IndiGo: 6 points) */}
                {governance && (
                  <div style={{ marginTop: 6 }}>
                    <div className="er-mini-stat">
                      <span>Promoter pledge and holding, taken off the overall score</span>
                      <strong>{governance.penalty > 0 ? `−${fixed(governance.penalty, 1)} points` : "nothing"}</strong>
                    </div>
                    {governance.flags.map((f, i) => (
                      <p key={i} className="er-muted" style={{ fontSize: 11, margin: "4px 0 0" }}>{f.description} ({f.points == null ? "" : `−${fixed(f.points, 1)}, `}{f.event_date})</p>
                    ))}
                  </div>
                )}
              </div>
              <div className="er-card">
                <div className="er-chart-title"><div><h3>Multiples vs peers</h3><p>Company vs peer universe: P/E against the peer aggregate, the others against the peer median</p></div></div>
                <table>
                  <thead><tr><th>Multiple</th><th className="er-right">Company</th><th className="er-right">Peer benchmark</th></tr></thead>
                  <tbody>
                    {(["pe_ratio", "ev_to_ebitda", "pb_ratio", "peg_ratio"] as const).map((k) => {
                      const bench = k === "pe_ratio" && peers?.pe_benchmark
                        ? peBenchmarkCell(peers.pe_benchmark.aggregate, sectorMedians[k])
                        : sectorMedians[k] != null ? fmtNum(sectorMedians[k], "x") : null;
                      return (
                        <tr key={k}>
                          <td>{k === "pe_ratio" ? "P/E" : k === "ev_to_ebitda" ? "EV / EBITDA" : k === "pb_ratio" ? "P/B" : "PEG"}</td>
                          <td className="er-right"><ValueTag value={fmtDense((metrics as unknown as Record<string, number | null>)?.[k] ?? null, "x")} kind={(metrics as unknown as Record<string, number | null>)?.[k] == null ? null : k === "peg_ratio" ? "calculated" : "reported"} /></td>
                          <td className="er-right"><ValueTag value={bench ?? "—"} kind={bench != null ? "benchmark" : null} /></td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
                <TableKey kinds={metrics?.peg_ratio != null ? ["reported", "calculated", "benchmark"] : ["reported", "benchmark"]} />
                {peers?.pe_benchmark && <p className="er-muted" style={{ fontSize: 10.5, marginTop: 8 }}>{peBenchmarkNote(peers.pe_benchmark)}</p>}
                {multiplesNote(company?.multiples_at) && <p className="er-muted" style={{ fontSize: 10.5, marginTop: 8 }}>{multiplesNote(company?.multiples_at)}</p>}
                <p className="er-muted" style={{ fontSize: 10.5, marginTop: 8 }}>{peSources(metrics, peers)} EV / EBITDA is on the last full year's operating profit, for every company. PEG = P/E ÷ 3-year EPS CAGR, shown only when both are positive.</p>
              </div>
            </div>
            <p className="er-muted er-close" style={{ fontSize: 11.5, marginTop: 10 }}>Balance sheet leverage, working capital and coverage are covered in full in Section {no("bs")} · Balance sheet architecture above.</p>
          </section>

          {/* 10 Peer benchmark */}
          <ValuationLensesSection ctx={researchCtx} symbol={company?.symbol || ""} n={no("lenses")} />

          <section className="er-section" id="er-peer">
            <SectionHead n={no("peer")} name={<>Peer benchmark</>} title={<>Listed companies in the closest line of business.</>}>
              {peers?.peer_count ? `${peers.peer_count} peers, from the same NSE industry where it has enough companies.` : NA} <Tag kind="reported" />
            </SectionHead>
            {namedPeers.length > 0 && (() => {
              const subjectPoint = company ? {
                company_name: company.company_name, market_cap: company.market_cap,
                revenue_cagr_3y: (sector?.key_metrics?.find((m) => m.name === "revenue_cagr_3y")?.value as number | undefined) ?? metrics?.revenue_cagr_3y ?? null,
                roce: roceLatest, pe_ratio: metrics?.pe_ratio ?? null,
              } : null;
              return (
                <>
                  <div className="er-stack er-peers">
                    {peerRoce && <div className="er-card er-chart-card">
                      <div className="er-chart-title"><div><h3>Peer positioning — ROCE</h3><p>Revenue CAGR (3Y) vs. ROCE %, sized by market cap <Tag kind="reported" /></p></div></div>
                      <div><PeerScatterChart peers={namedPeers} subject={subjectPoint} fixedMetric="roce" height={scatterHeight} bubbles={[55, 330]} outlined /></div>
                    </div>}
                    <div className="er-card er-chart-card">
                      <div className="er-chart-title"><div><h3>Peer positioning — P/E</h3><p>Revenue CAGR (3Y) vs. P/E, sized by market cap <Tag kind="reported" /></p></div></div>
                      <div><PeerScatterChart peers={namedPeers} subject={subjectPoint} fixedMetric="pe_ratio" height={scatterHeight} bubbles={[55, 330]} outlined /></div>
                    </div>
                  </div>
                  {(() => {
                    const without = namedPeers.filter((p) => p.revenue_cagr_3y == null).map((p) => p.company_name);
                    const self = subjectPoint && subjectPoint.revenue_cagr_3y == null;
                    return (without.length > 0 || self) && <p className="er-peer-note" >Not on the chart{peerRoce ? "s" : ""}, because three years of comparable sales growth are not on file: {[...(self ? [`${company?.company_name} itself`] : []), ...without].join(", ").replace(/\.$/, "")}. All of them are in the table below.</p>;
                  })()}
                  {perfSeries.length >= 2 && (
                    <div className="er-card er-chart-card" style={{ margin: "16px 0" }}>
                      <div className="er-chart-title"><div><h3>Relative price performance</h3><p>{perfSpan}, each starting at 100 <Tag kind="reported" /></p></div></div>
                      <RebasedPerformanceChart series={perfSeries} colors={PEER_COLORS} dashes={PEER_DASHES} curve="linear" height={250} />
                    </div>
                  )}
                </>
              );
            })()}
            {namedPeers.length > 0 ? (
              <div className="er-card er-card-flowing" style={{ overflow: "auto" }}>
                <table className="er-peer-table">
                  <thead><tr><th>Company</th><th className="er-right">Market cap</th><th className="er-right">Revenue CAGR (3Y)</th><th className="er-right">{peerMarginLabel}</th>{peerRoce && <th className="er-right">ROCE</th>}<th className="er-right">P/E</th></tr></thead>
                  <tbody>
                    <tr className="er-row-subject">
                      <td>{company?.company_name} (this company)</td>
                      <td className="er-right">{company?.market_cap != null ? `₹${(company.market_cap / 1e7).toLocaleString("en-IN", { maximumFractionDigits: 0 })} Cr` : "—"}</td>
                      <td className="er-right">{fmtDense((sector?.key_metrics?.find((m) => m.name === "revenue_cagr_3y")?.value as number | undefined) ?? metrics?.revenue_cagr_3y ?? null, "%")}</td>
                      <td className="er-right">{fmtNum(isLender ? metrics?.pat_margin ?? null : ebitdaMarginLatest, "%")}</td>
                      {peerRoce && <td className="er-right">{fmtDense(roceLatest ?? null, "%")}</td>}
                      <td className="er-right">{fmtNum(metrics?.pe_ratio ?? null, "x")}</td>
                    </tr>
                    {namedPeers.map((p) => (
                      <tr key={p.stock_id || p.symbol}>
                        <td>{p.company_name}</td>
                        <td className="er-right">{p.market_cap != null ? `₹${(p.market_cap / 1e7).toLocaleString("en-IN", { maximumFractionDigits: 0 })} Cr` : "—"}</td>
                        <td className="er-right">{fmtDense(p.revenue_cagr_3y ?? null, "%")}</td>
                        <td className="er-right">{fmtDense((isLender ? p.pat_margin : p.ebitda_margin) ?? null, "%")}</td>
                        {peerRoce && <td className="er-right">{fmtDense(p.roce ?? null, "%")}</td>}
                        <td className="er-right">{fmtDense(p.pe_ratio ?? null, "x")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <p className="er-peer-note">{peSources(metrics, peers)}{peerRoce ? " ROCE is Screener\u2019s for every company." : ""} All figures are of the day of this analysis. "—": the company makes a loss, has negative equity, or has too few years of group accounts on file.</p>
                {peers?.pe_benchmark && <p className="er-peer-note">{peBenchmarkNote(peers.pe_benchmark)}</p>}
              </div>
            ) : (
              <div className="er-callout er-callout-blue"><div className="er-icon">i</div><div><strong>No peer set</strong>{NA}.</div></div>
            )}
            {sectorMetricRows.length > 0 && (
              <div className="er-card er-card-flowing" style={{ marginTop: 16, overflow: "auto" }}>
                <div className="er-chart-title"><div><h3>{sector?.sector_name || "Sector"}-specific metrics vs. peers</h3><p>Operating KPIs unique to this sector — not generic financial ratios</p></div></div>
                {hasAnySectorMetricValue ? (
                  <>
                    {/* one table where the companies' codes fit side by side; else two of the same rows, each with the measures' names */}
                    {columnGroups([company?.symbol || "This company", ...namedPeers.map((p) => p.symbol), "Median"]).map(([from, to], part) => (
                      <table key={from} className="er-table-wide" data-more={part ? "" : undefined}>
                        <thead>
                          <tr>
                            <th data-again={part ? "" : undefined}>Metric</th>
                            {[company?.symbol || "This company", ...namedPeers.map((p) => p.symbol), "Median"].slice(from, to).map((code, i) => <th key={from + i} data-col={from + i + 1} className="er-right">{code}</th>)}
                          </tr>
                        </thead>
                        <tbody>
                          {sectorMetricRows.filter(hasValue).map((m) => {
                            const own = peers?.company_metrics?.[m.name] as number ?? null;
                            const median = sectorMedians[m.name] as number ?? null;
                            const cells = [
                              <ValueTag value={fmtDense(own, m.unit)} kind={own != null ? "reported" : null} />,
                              ...namedPeers.map((p) => fmtDense(p.sector_metrics?.[m.name] ?? null, m.unit)),
                              <ValueTag value={fmtDense(median, m.unit)} kind={median != null ? "benchmark" : null} />,
                            ];
                            return (
                              <tr key={m.name}>
                                <td data-again={part ? "" : undefined}>{m.label || m.name}</td>
                                {cells.slice(from, to).map((c, i) => <td key={from + i} data-col={from + i + 1} className="er-right">{c}</td>)}
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    ))}
                    <TableKey kinds={["reported", "benchmark"]} />
                    <p className="er-peer-note">"—": not on file for that company, or this app has not analysed it yet.{sectorMetricRows.some((m) => !hasValue(m)) ? ` On file for none of them: ${sectorMetricRows.filter((m) => !hasValue(m)).map((m) => m.label || m.name).join(", ")}.` : ""}</p>
                  </>
                ) : (
                  <p className="er-muted">{sectorMetricRows.map((m) => m.label || m.name).join(", ")}: not on file yet for this company or any of its peers.</p>
                )}
              </div>
            )}
          </section>

          {/* 11 Risks & scenarios */}
          <OwnershipSection ctx={researchCtx} salesMargins={salesMargins} n={no("ownership")} lender={isLender} />
          <MarketPositionSection ctx={researchCtx} n={no("position")} />

          <section className="er-section" id="er-risks">
            <SectionHead n={no("risks")} name={<>Risks &amp; scenarios</>} title={<>Deterministic red flags and catalysts.</>}>
              {analysis.risks.length} risk flag(s) and {analysis.catalysts.length} catalyst(s) computed from the sector framework and financial-intelligence engines. <Tag kind="calculated" />
            </SectionHead>
            {analysis.risks.length === 0 && analysis.catalysts.length === 0 && (
              <div className="er-card"><p className="er-muted">No rule raised a flag and no catalyst rule was met for this company. The deep report's own risks are below.</p></div>
            )}
            {analysis.risks.length > 0 && (
              <div style={{ marginBottom: analysis.catalysts.length > 0 ? 20 : 0 }}>
                <div className="er-chart-title"><div><h3>Risk flags</h3><p>{analysis.risks.length} raised by the sector framework and financial-intelligence engines</p></div></div>
                <div className="er-register">
                  {analysis.risks.map((r, i) => (
                    <div key={`risk-${i}`} className="er-risk">
                      <div><span className={`er-tag ${r.severity === "HIGH" ? "er-tag-risk" : "er-tag-watch"}`}>{readable(r.severity)} · {readable(r.category)}</span>
                      <h3>{r.title || r.category}</h3></div>
                      <p>{keep(r.description)}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
            {analysis.catalysts.length > 0 && (
              <div className={analysis.catalysts.length < 6 ? "er-few" : undefined}>
                <div className="er-chart-title"><div><h3>Catalysts</h3><p>{analysis.catalysts.length} positive signal(s) computed the same way, from the same engines</p></div></div>
                <div className="er-register er-register-good">
                  {analysis.catalysts.map((c, i) => (
                    <div key={`cat-${i}`} className="er-risk">
                      <div><span className="er-tag er-tag-good">{readable(c.type || c.category || "CATALYST")}</span>
                      <h3>{c.title || "Catalyst"}</h3></div>
                      <p>{c.description}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
            <DeepRiskRegister ctx={researchCtx} />
            <p className="er-muted er-end" style={{ fontSize: 11.5, marginTop: 16 }}>The AI commentary's own bull and bear case is in Section {no("ai")} · AI analysis below.</p>
          </section>

          {/* 12 Concalls & guidance */}
          <section className="er-section" id="er-concall">
            <SectionHead n={no("concall")} name={<>Concalls &amp; guidance</>} title={<>Management commentary, extracted from earnings-call transcripts.</>}>
              {concall?.latest_transcript ? `Latest call: ${concall.latest_transcript.quarter || concall.latest_transcript.call_date || concall.latest_transcript.filing_date || "—"}.` : NA} <Tag kind="reported" />
            </SectionHead>
            {concall?.latest_transcript ? (
              <>
                {concall.latest_transcript.management_participants.length > 0 && (
                  <p className="er-muted er-keep" style={{ fontSize: 12.5, marginBottom: 16 }}>
                    Management on the call: {concall.latest_transcript.management_participants.slice(0, 6).map((p) => p.name).join(", ")}.
                  </p>
                )}
                {concall.highlights && concall.highlights.sections.length > 0 && (
                  <div className="er-card er-card-flowing" style={{ marginBottom: 16 }}>
                    <div className="er-chart-title">
                      <div><h3>Results &amp; concall highlights</h3></div>
                      <Tag kind={concall.highlights.source === "ARTHNEETI" ? "third_party" : "ai"} />
                    </div>
                    <div className="er-cols er-topics">
                      {concall.highlights.sections.map((s) => (
                        <div key={s.heading} className="er-highlight-topic">
                          <p style={{ fontSize: 12.5, fontWeight: 700, color: "var(--er-deep)", marginBottom: 6 }}>{s.heading}</p>
                          <ul style={{ paddingLeft: 16, fontSize: 12, color: "var(--er-muted)" }}>
                            {s.bullets.slice(0, BULLETS).map((b, i) => <li key={i} style={{ marginBottom: 4 }}>{b}</li>)}
                            {s.bullets.length > BULLETS && <li style={{ color: "var(--er-faint)" }}>{s.bullets.length - BULLETS} more, on the app's Concall tab</li>}
                          </ul>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
                <div className={concall.what_changed.length > 0 ? "er-grid er-grid-2" : "er-stack"}>
                  {concall.topic_sentiment.length > 0 && (
                    <div className="er-card">
                      <div className="er-chart-title"><div><h3>Management tone by topic</h3></div><Tag kind="ai" /></div>
                      {/* beside the changes since the last call, one table; with nothing to stand beside, two halves across the page */}
                      <div className="er-halves">
                        {(concall.what_changed.length > 0 ? [concall.topic_sentiment] : halves(concall.topic_sentiment)).map((part, i) => (
                          <table key={i}>
                            <thead><tr><th>Topic</th><th className="er-right">Sentiment</th></tr></thead>
                            <tbody>
                              {part.map((t) => (
                                <tr key={t.topic}><td>{t.topic}</td><td className="er-right">{t.arrow} {t.sentiment.charAt(0) + t.sentiment.slice(1).toLowerCase()}</td></tr>
                              ))}
                            </tbody>
                          </table>
                        ))}
                      </div>
                    </div>
                  )}
                  <div className="er-card">
                    <div className="er-chart-title"><div><h3>What changed since last call</h3></div>{concall.what_changed.length > 0 && <Tag kind="ai" />}</div>
                    {concall.what_changed.length > 0 ? (
                      <ul className="er-points" style={{ paddingLeft: 16, fontSize: 12.5, color: "var(--er-muted)" }}>
                        {concall.what_changed.map((c, i) => <li key={i} style={{ marginBottom: 4 }}>{c}</li>)}
                      </ul>
                    ) : <p className="er-muted">{concall.has_previous_call ? "No material change flagged versus the prior call." : "No earlier call is on file to compare with."}</p>}
                  </div>
                </div>
                {concall.guidance_consistency && (
                  <div className="er-card" style={{ marginTop: 16 }}>
                    <div className="er-chart-title">
                      <div><h3>Guidance consistency</h3><p>{concall.guidance_consistency.metrics_tracked} metrics tracked, {concall.guidance_consistency.total_updates} quarter-over-quarter updates on record</p></div>
                      <span className="er-tag er-tag-info">{Math.round(concall.guidance_consistency.score)}/100 <Tag kind="calculated" /></span>
                    </div>
                  </div>
                )}
                {concall.guidance.length > 0 && (
                  <div className="er-card er-card-flowing" style={{ marginTop: 16, overflow: "auto" }}>
                    <div className="er-chart-title"><div><h3>What management said about the business ahead</h3><p>Read from the call by a language model; each label, figure and kind is then checked against the words around it. Only what the company itself calls guidance is guidance: an expectation, a target of its own, what capacity could support, orders in hand and inquiries are each named as such, and none is a forecast of this report. One target said more than once is one row.</p></div><Tag kind="reported" /></div>
                    <table>
                      <thead><tr><th style={{ width: "16%" }}>Measure</th><th style={{ width: "8%" }}>Period</th><th style={{ width: "13%" }}>Kind of statement</th><th>What was said</th><th style={{ width: "9%" }}>Tone</th><th style={{ width: "10%" }}>Since last call</th></tr></thead>
                      <tbody>
                        {concall.guidance.slice(0, 12).map((g, i) => {
                          const target = targetText(g);
                          const said = g.excerpt || (g.statement && g.statement.length > 220 ? `${g.statement.slice(0, 220).trim()}…` : g.statement);
                          return (
                            <tr key={i}>
                              <td>{readable(g.metric)}{g.entity ? ` of ${g.entity.name}` : ""}{g.category ? ` (${g.category})` : ""}{g.scope && <div style={{ fontSize: 10, color: "var(--er-faint)" }}>{g.scope}</div>}</td>
                              <td>{g.period || "not said"}</td>
                              <td>{g.kind_label || "not clear"}</td>
                              <td>{target && <strong>{target} </strong>}{said ? <span className="er-quote">"{said}"</span> : !target ? "no quote on file" : ""}
                                {(g.speaker || g.refers_to || g.figure_note || (g.times_said ?? 1) > 1) && <div style={{ fontSize: 10, color: "var(--er-faint)", marginTop: 2 }}>
                                  {[g.figure_note, g.speaker ? `${g.speaker}${g.speaker_role ? `, ${g.speaker_role}` : ""}` : null, g.refers_to ? `about: ${g.refers_to}` : null, (g.times_said ?? 1) > 1 ? `said ${g.times_said} times` : null].filter(Boolean).join(" · ")}</div>}
                              </td>
                              <td>{g.tone || "—"}</td>
                              <td>{g.comparison_label ?? <StatusTag status={g.status} />}{g.compared_with && <div style={{ fontSize: 10, color: "var(--er-faint)" }}>{g.compared_with} before</div>}</td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                    {concall.guidance.length > 12 && <p className="er-muted" style={{ fontSize: 11 }}>{concall.guidance.length - 12} more remarks are on the app's Concall tab.</p>}
                  </div>
                )}
              </>
            ) : (
              <div className="er-callout er-callout-blue"><div className="er-icon">i</div><div><strong>Concall intelligence</strong>No earnings-call transcript has been analyzed for this company yet.</div></div>
            )}
          </section>

          {/* 13 News & analyst view */}
          <section className="er-section" id="er-market">
            <SectionHead n={no("market")} name={<>News &amp; analyst view</>} title={<>External coverage — not this platform's own view.</>}>
              Every figure in this section is a third party's opinion or a market-data snapshot. <Tag kind="third_party" />
            </SectionHead>
            <div className="er-grid er-grid-2">
              <div className="er-card">
                <div className="er-chart-title"><div><h3>Calendar</h3></div></div>
                <div className="er-mini-stat"><span>Next earnings date</span><strong>{calendar?.next_earnings_date || NA}</strong></div>
                <div className="er-mini-stat"><span>Ex-dividend date</span><strong>{calendar?.ex_dividend_date || NA}</strong></div>
                {calendar?.expected_eps_avg != null && (
                  <div className="er-mini-stat"><span>Analysts' estimate of the next quarter's EPS (Yahoo)</span><strong>₹{fixed(calendar.expected_eps_avg, 2)}</strong></div>
                )}
              </div>
              <div className="er-card">
                <div className="er-chart-title"><div><h3>Analyst consensus</h3></div></div>
                {Object.keys(analystConsensus).length > 0 ? Object.entries(analystConsensus).map(([source, e]) => {
                  const split = [e.buy_pct != null ? `Buy ${fmtNum(e.buy_pct, "%")}` : null, e.hold_pct != null ? `Hold ${fmtNum(e.hold_pct, "%")}` : null, e.sell_pct != null ? `Sell ${fmtNum(e.sell_pct, "%")}` : null].filter(Boolean).join(" · ");
                  const target = e.target_price_mean != null
                    ? `Target ₹${fixed(e.target_price_mean, 0)}${e.implied_upside_pct != null ? ` (${e.implied_upside_pct >= 0 ? "+" : ""}${fixed(e.implied_upside_pct, 1)}% implied)` : ""}`
                    : null;
                  const line = [split, target].filter(Boolean).join(" · ");
                  return (
                    <div key={source} style={{ marginBottom: 10 }}>
                      <div className="er-mini-stat">
                        <span>{ANALYST_SOURCE[source] ?? readable(source)} ({e.num_analysts ?? "—"} {e.num_analysts === 1 ? "analyst" : "analysts"})</span>
                        <strong>{!e.sentiment || /^(none|n\/a)$/i.test(e.sentiment) ? "No rating given" : readable(e.sentiment)}</strong>
                      </div>
                      <p className="er-muted" style={{ fontSize: 11.5, marginTop: 5 }}>{line || NA}</p>
                    </div>
                  );
                }) : <p className="er-muted">{NA}</p>}
              </div>
            </div>
            {news.length > 0 && (
              <div className={`er-card${news.slice(0, 6).reduce((n, x) => n + (x.summary?.length ?? 0), 0) > 900 ? " er-news-long" : ""}`} style={{ marginTop: 16 }}>
                <div className="er-chart-title"><div><h3>Recent news</h3></div></div>
                <ul className="er-news">
                  {news.slice(0, 6).map((n, i) => (
                    <li key={i}>
                      <div style={{ fontSize: 12.5, fontWeight: 700, color: "var(--er-deep)" }}>{n.headline}</div>
                      {n.summary && <div style={{ fontSize: 11.5, color: "var(--er-muted)", marginTop: 2 }}>{n.summary}</div>}
                      <div style={{ fontSize: 10.5, color: "var(--er-faint)", marginTop: 2 }}>{n.provider || "—"}{n.published_at ? ` · ${dayIST(n.published_at, { day: "numeric", month: "numeric", year: "numeric" })}` : ""}</div>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </section>

          {/* 14 AI analysis */}
          <section className="er-section er-ai" id="er-ai">
            <SectionHead n={no("ai")} name={<>AI analysis</>} title={<>What the figures above say, in words.</>}>
              {aiMethod(ai)}
            </SectionHead>
            {ai && !ai.unavailable && (ai.executive_summary || ai.financial_health_summary) ? (
              <div className="er-ai-body">
                {!!ai.left_out && <div className="er-checks">
                  <p className="er-muted" style={{ fontSize: 11.5, margin: 0 }}>
                    {ai.left_out} {ai.left_out === 1 ? "line" : "lines"} the model gave could not be confirmed by this report's figures and {ai.left_out === 1 ? "is" : "are"} not shown. <Tag kind="calculated" />
                  </p>
                </div>}
                <div className="er-verdict er-card" style={{ marginBottom: 16 }}>
                  <div className="er-accent-line" />
                  <h3>In short <Tag kind={wroteIt(ai, "executive_summary")} /></h3>
                  <p><Amounts text={ai.executive_summary || "No fact of this report sums it up in a sentence."} /><Reading ai={ai} part="executive_summary" /></p>
                </div>
                <div className="er-cols">
                  {ai.business_quality_assessment && (
                    <div className="er-card"><div className="er-chart-title"><div><h3>Business quality <Tag kind={wroteIt(ai, "business_quality_assessment")} /></h3></div></div><p className="er-prose"><Amounts text={ai.business_quality_assessment ?? ""} /><Reading ai={ai} part="business_quality_assessment" /></p></div>
                  )}
                  {ai.financial_health_summary && (
                    <div className="er-card"><div className="er-chart-title"><div><h3>Financial health <Tag kind={wroteIt(ai, "financial_health_summary")} /></h3></div></div><p className="er-prose"><Amounts text={ai.financial_health_summary ?? ""} /><Reading ai={ai} part="financial_health_summary" /></p></div>
                  )}
                  {ai.growth_outlook && (
                    <div className="er-card"><div className="er-chart-title"><div><h3>Growth outlook <Tag kind={wroteIt(ai, "growth_outlook")} /></h3></div></div><p className="er-prose"><Amounts text={ai.growth_outlook ?? ""} /><Reading ai={ai} part="growth_outlook" /></p></div>
                  )}
                  {ai.valuation_commentary && (
                    <div className="er-card"><div className="er-chart-title"><div><h3>Valuation commentary <Tag kind={wroteIt(ai, "valuation_commentary")} /></h3></div></div><p className="er-prose"><Amounts text={ai.valuation_commentary ?? ""} /><Reading ai={ai} part="valuation_commentary" /></p></div>
                  )}
                  {([["Cash flow", "cash_flow_assessment"], ["Balance sheet", "balance_sheet_assessment"], ["What management said", "management_execution"]] as const).map(([title, part]) => ai[part] ? (
                    <div key={title} className="er-card"><div className="er-chart-title"><div><h3>{title} <Tag kind={wroteIt(ai, part)} /></h3></div></div><p className="er-prose"><Amounts text={ai[part] ?? ""} /><Reading ai={ai} part={part} /></p></div>
                  ) : null)}
                  {ai.competitive_position && (
                    <div className="er-card"><div className="er-chart-title"><div><h3>Competitive position</h3></div></div><p className="er-prose">{ai.competitive_position}</p></div>
                  )}
                  {ai.industry_attractiveness && (
                    <div className="er-card"><div className="er-chart-title"><div><h3>Industry attractiveness</h3></div></div><p className="er-prose">{ai.industry_attractiveness}</p></div>
                  )}
                </div>
                {(ai.bull_case || ai.bear_case) && (
                  <div className="er-grid er-grid-2" style={{ marginTop: 16 }}>
                    <div className="er-case">
                      <h3>Bull case <Tag kind={wroteIt(ai, "bull_case")} /></h3>
                      {lineList(ai.bull_case).length > 0 ? <AiLines lines={lineList(ai.bull_case)} kinds={ai.kinds?.bull_case} /> : <p className="er-muted">Nothing the figures support.</p>}
                    </div>
                    <div className="er-case er-case-bear">
                      <h3>Bear case <Tag kind={wroteIt(ai, "bear_case")} /></h3>
                      {lineList(ai.bear_case).length > 0 ? <AiLines lines={lineList(ai.bear_case)} kinds={ai.kinds?.bear_case} /> : <p className="er-muted">Nothing the figures support.</p>}
                    </div>
                  </div>
                )}
                {ai.investment_thesis && ai.investment_thesis.length > 0 && (
                  <div className="er-card" style={{ marginTop: 16 }}>
                    <h3>Investment thesis <Tag kind={wroteIt(ai, "investment_thesis")} /></h3>
                    <AiLines lines={ai.investment_thesis} kinds={ai.kinds?.investment_thesis} />
                  </div>
                )}
                {((ai.key_uncertainties?.length ?? 0) > 0 || (ai.thesis_breakers?.length ?? 0) > 0) && (
                  <div className="er-grid er-grid-2" style={{ marginTop: 16 }}>
                    {(ai.key_uncertainties?.length ?? 0) > 0 && <div className="er-card"><h3>What is not known <Tag kind={wroteIt(ai, "key_uncertainties")} /></h3><AiLines lines={ai.key_uncertainties!} /></div>}
                    {(ai.thesis_breakers?.length ?? 0) > 0 && <div className="er-card"><h3>What would prove the thesis wrong <Tag kind={wroteIt(ai, "thesis_breakers")} /></h3><AiLines lines={ai.thesis_breakers!} /></div>}
                  </div>
                )}
                {((ai.key_risks?.length ?? 0) > 0 || (ai.key_catalysts?.length ?? ai.catalysts?.length ?? 0) > 0) && (
                  <div className="er-grid er-grid-2" style={{ marginTop: 16 }}>
                    {ai.key_risks && ai.key_risks.length > 0 && (
                      <div className="er-card">
                        <h3>Key risks <Tag kind={wroteIt(ai, "key_risks")} /></h3>
                        <div style={{ display: "flex", flexWrap: "wrap", gap: "5px 18px", marginTop: 10 }}>
                          {ai.key_risks.map((r, i) => <span key={i} className="er-tag er-tag-risk"><Amounts text={r} /></span>)}
                        </div>
                      </div>
                    )}
                    {(ai.key_catalysts?.length ? ai.key_catalysts : ai.catalysts)?.length ? (
                      <div className="er-card">
                        <h3>Key catalysts <Tag kind={wroteIt(ai, "key_catalysts")} /></h3>
                        <div style={{ display: "flex", flexWrap: "wrap", gap: "5px 18px", marginTop: 10 }}>
                          {(ai.key_catalysts?.length ? ai.key_catalysts : ai.catalysts)!.map((c, i) => <span key={i} className="er-tag er-tag-good"><Amounts text={c} /></span>)}
                        </div>
                      </div>
                    ) : null}
                  </div>
                )}
                {ai.monitoring_points && ai.monitoring_points.length > 0 && (
                  <div className="er-callout er-callout-blue" style={{ marginTop: 16 }}>
                    <div className="er-icon">✓</div>
                    <div><strong>What to monitor next <Tag kind={wroteIt(ai, "monitoring_points")} /></strong><Amounts text={`${ai.monitoring_points.map((x) => x.trim().replace(/[.;]+$/, "")).join("; ")}.`} /></div>
                  </div>
                )}
                <p className="er-peer-note" style={{ marginTop: 16 }}>
{ai.origin ? "Every figure, direction and comparison in this section was checked against the report's own facts. " : ""}It is not a forecast or a recommendation, and every score and rating is worked out by the app's own rules.
                </p>
              </div>
            ) : (
              <div className="er-none"><div className="er-icon">i</div><div><strong>No AI commentary</strong>{ai?.unavailable || "The language model did not answer in this run. Every figure, score and flag in this report is worked out without it."}{ai?.status?.code ? ` Reason code ${ai.status.code}${ai.status.tries?.length ? `, after ${ai.status.tries.length} ${ai.status.tries.length === 1 ? "try" : "tries"}` : ""}.` : ""}</div></div>
            )}
          </section>


          {/* 16 Methodology & sources */}
          <section className="er-section er-appendix" id="er-review">
            <SectionHead n={no("review")} name={<>Methodology &amp; sources</>} title={<>How to read this report.</>}>
              Every figure above is tagged with where it came from. Nothing displayed as a number is invented.
            </SectionHead>
            <div className="er-grid er-grid-2">
              <div className="er-card">
                <div className="er-eyebrow">Provenance legend</div>
                <h3>What each tag means.</h3>
                <ul className="er-source-list" style={{ marginTop: 14 }}>
                  <li><Tag kind="reported" /> ({LETTER.reported} in tables) — taken directly from a company filing, exchange disclosure, or live market-data feed.</li>
                  <li><Tag kind="calculated" /> ({LETTER.calculated} in tables) — derived from reported values (e.g. CAGR, margins, composite scores).</li>
                  <li><Tag kind="benchmark" /> ({LETTER.benchmark} in tables) — computed across the matched sector/peer universe (median, percentile).</li>
                  <li><Tag kind="ai" /> — written by a language model; an interpretation, not a verified fact.</li>
                  <li><Tag kind="third_party" /> — from an external provider's own content (e.g. Screener.in's company summary); not independently re-verified by this platform.</li>
                  <li><Tag kind="unavailable" /> — not present in any source this platform ingests for this company/period.</li>
                </ul>
              </div>
              <div className="er-card">
                <div className="er-eyebrow">Source register</div>
                <h3>Primary inputs used by this platform.</h3>
                <ul className="er-source-list" style={{ marginTop: 14 }}>
                  <li>NSE — investor presentations, results press releases, earnings-call transcripts, annual reports.</li>
                  <li>BSE — fallback annual-report source when NSE has no filing on file.</li>
                  <li>Screener.in — multi-year P&amp;L, balance sheet and cash-flow history; P/E, ROCE, ROE and promoter holding as Screener shows them.</li>
                  <li>NSE market data — prices (daily bhavcopy, split and bonus adjusted), market cap (NSE close × issued shares), 52-week range, index values and valuations.</li>
                  <li>Yahoo Finance — fallback for statement line items Screener lacks, and for prices only where NSE has none (BSE-only stocks).</li>
                  <li>Sector-specific industry regulator reports (TRAI/CEA/PPAC/PNGRB) where applicable to this sector.</li>
                </ul>
              </div>
            </div>
            <div className="er-together">
            <div className="er-card" style={{ marginTop: 16 }}>
              <div className="er-eyebrow">This analysis</div>
              <h3>How far the figures can be relied on</h3>
              <p className="er-muted" style={{ marginTop: 8 }}>Sector match: {sector?.sector_matched ? "matched to a dedicated sector framework" : "no dedicated sector framework matched — generic scoring applied"}.{lastTrade(company?.current_price) ? ` The price is NSE's official close. ${lastTrade(company?.current_price)}.` : ""} Analysis ID <span className="er-whole">{analysis.id}</span>, {`${analysis.completed_at ? "finished" : "started"} ${timeIST(madeAt) ?? "at a time that is not on file"}.`}{analysis.exported_at ? ` This file was made on ${timeIST(analysis.exported_at)}.` : ""}</p>
              {analysis.data_quality && <div style={{ marginTop: 10 }}><DataQualityParts d={analysis.data_quality} l={REPORT_LOOK} /></div>}
            </div>
            {audit && (
              <div className="er-card" style={{ marginTop: 16 }}>
                <div className="er-eyebrow">Cross-check</div>
                <h3>Figures printed in more than one place</h3>
                <div className="er-cross" style={{ marginTop: 10 }}><ConsistencyNote c={audit} l={{ ...REPORT_LOOK, keep }} /></div>
              </div>
            )}
            <div className="er-callout" style={{ marginTop: 16 }}>
              <div className="er-icon">i</div>
              <div><strong>Not investment advice</strong>This is a generated presentation of the platform's own computed analysis. It is not a recommendation to buy or sell securities. Verify the latest filings, price, share count and company disclosures before making an investment decision.</div>
            </div>
            </div>
          </section>

          <footer className="er-footer"><span>{company?.company_name || analysis.stock_id} · Editorial report</span><span>Generated {today} · {analysis.id}</span></footer>
        </main>
      </div>
    </div>
  );
}

// A table cell's numeric value plus its provenance tag, always stacked
// value-then-tag rather than left to wrap inline — real bug found live:
// `{value} <Tag/>` wrapped onto one line for a short value ("3.0%") and
// two lines for a longer one, so the numbers themselves landed at
// different heights row to row and no longer read as a straight right-
// aligned column. Forcing the same flex-column layout every time, tag
// omitted entirely (not just hidden) when there's no value, fixes that
// regardless of how wide the cell or how long the formatted number is.
function ValueTag({ value, kind }: { value: string; kind: Provenance | null }) {
  return <>{value}{kind && <Mark kind={kind} />}</>;
}

const ANALYST_SOURCE: Record<string, string> = { YAHOO_FINANCE: "Yahoo Finance", TRENDLYNE: "Trendlyne", MONEYCONTROL: "Moneycontrol", SCREENER: "Screener" };

const STATUS_CLASS: Record<string, string> = { EXCELLENT: "er-status-good", GOOD: "er-status-good", FAIR: "er-status-watch", POOR: "er-status-risk", "N/A": "er-status-none" };
/** Two names that say the same thing ("Aerospace & Defense" as sector and industry). */
const same = (a?: string | null, b?: string | null): boolean => !!a && !!b && a.trim().toLowerCase() === b.trim().toLowerCase();
/** PL_ENGINE_V1.0 → "P&L engine, version 1.0" */
const versionWords = (v?: string | null): string => { const m = /^PL_ENGINE_V([\d.]+)$/.exec(v ?? ""); return m ? `P&L engine, version ${m[1]}` : (v ?? "—").replace(/_/g, " ").toLowerCase(); };
function StatusTag({ status, neutral }: { status?: string; neutral?: boolean }) {
  return status ? <span className={`er-status ${((!neutral || status === "N/A") && STATUS_CLASS[status]) || "er-status-info"}`}>● {status}</span> : <>—</>;
}

/** Screener's text is cut into lines in the middle of a sentence: a line that goes on in small letters or a figure belongs to the one before. */
const joinLines = (t: string): string => t.replace(/([\w,~])[ \t]*\n[ \t]*(?=[a-z0-9])(?![a-z]\))/g, "$1 ");

/** Who wrote a part: the model's own words, or the app's sentence from its facts. A report opened from before `origin` holds the model's words. */
function wroteIt(ai: AIAnalysis, part: string): "ai" | "calculated" {
  return !ai.origin || ai.origin[part] === "MODEL" ? "ai" : "calculated";
}

/** The model's own sentence beside the app's, marked as the model's. */
function Reading({ ai, part }: { ai: AIAnalysis; part: string }) {
  const said = ai.readings?.[part];
  return said ? <> {said} <Tag kind="ai" /></> : null;
}

/** A sentence list of the AI part, each line marked as a fact, a reading or an uncertainty. */
function AiLines({ lines, kinds }: { lines: string[]; kinds?: ("FACT" | "INFERENCE" | "UNCERTAINTY")[] }) {
  const word = { FACT: "fact", INFERENCE: "reading", UNCERTAINTY: "not certain" } as const;
  return (
    <ul style={{ marginTop: 10, paddingLeft: 18, color: "var(--er-muted)", fontSize: 12 }}>
      {lines.map((t, i) => <li key={i} style={{ marginBottom: 4 }}><Amounts text={t} />{kinds?.[i] && <span style={{ fontSize: 10, color: "var(--er-faint)" }}> · {word[kinds[i]]}</span>}</li>)}
    </ul>
  );
}
/** A long list in two halves, for two tables side by side. */
const halves = <T,>(rows: T[]): T[][] => (rows.length < 4 ? [rows] : [rows.slice(0, Math.ceil(rows.length / 2)), rows.slice(Math.ceil(rows.length / 2))]);

/** Which columns of the peer table stand in one table: all of them where their codes fit side by side on paper (in points: 440 beside the
 *  measures' names; 5.8 a capital letter, and no column narrower than its figures), else two halves. */
const columnGroups = (codes: string[]): [number, number][] => {
  const half = Math.ceil(codes.length / 2);
  return codes.reduce((n, c) => n + Math.max(41, c.length * 5.8 + 5), 0) <= 440 ? [[0, codes.length]] : [[0, half], [half, codes.length]];
};

const lineList = (v: string[] | string | undefined): string[] => (Array.isArray(v) ? v : v ? [v] : []);

/** "over 1 year", or since when the share has been trading. */
function priceSpan(points: { date: string }[]): string {
  const first = new Date(points[0].date), last = new Date(points[points.length - 1].date);
  return (last.getTime() - first.getTime()) / 86_400_000 >= 330 ? "Price, last 1 year" : `Price since ${dayIST(points[0].date)}, the first day on file`;
}

// ── Summary cards from engines elsewhere in the app (plan: docs/specs/editorial_report_audit_and_plan.md,
// Part C). Each reads what another part already computed; nothing here is a new calculation except the
// cyclicality read of the 10–12 year series this report already charts. ─────────────────────────────────────

function ValuationLensesSection({ ctx, symbol, n }: { ctx: ResearchContext | null; symbol: string; n: string }) {
  return (
    <section className="er-section" id="er-lenses">
      <SectionHead n={n} name={<>Valuation lenses</>} title={<>What each valuation method says the shares are worth.</>}>
              The deep report's model and the app's own fair-value methods, priced on NSE's last close. Fair values are model outputs built on stated assumptions, not reported facts. <Tag kind="calculated" />
            </SectionHead>
      <VariantProvider variant="editorial">
        <div className="er-cols"><LensesCards ctx={ctx} symbol={symbol} /></div>
        <Grid><FairValuesCard ctx={ctx} /></Grid>
      </VariantProvider>
    </section>
  );
}

function OwnershipSection({ ctx, salesMargins, n, lender }: { ctx: ResearchContext | null; salesMargins: SalesMarginPoint[]; n: string; lender: boolean }) {
  const full = salesMargins.filter((p) => p.sales != null).length >= 6;
  // a value chain goes across the page: what follows it then has two columns of its own
  const chain = !!ctx?.value_chain && ctx.value_chain.described !== false;
  const manySegments = (ctx?.deep?.segments?.length ?? 0) > 1;
  const cycle = <CyclicalityCard ctx={ctx} salesMargins={salesMargins} lender={lender} />;
  return (
    <section className="er-section" id="er-ownership">
      <SectionHead n={n} name={<>Business, deals &amp; management</>} title={<>What the company buys, makes and sells, where profit is made, what it bought, how cyclical it is, and who runs and owns it.</>}>
              Business responsibility reports, segment results, goodwill, deals and governance from NSE filings, where the company files them; ownership from the quarterly shareholding filings. <Tag kind="reported" />
            </SectionHead>
      {!ctx && <p className="er-muted er-keep" style={{ fontSize: 12.5 }}>The business, deals and ownership readings were not saved with this report. Only what its yearly accounts give is shown.</p>}
      <VariantProvider variant="editorial">
        {/* with a full history the cycle and the acquisitions are of a height and stand side by side; a company listed lately has one line
            in the first, so the short cards are packed down two columns and the acquisitions go across the page, their figures in two
            halves: alone in one column they left the other empty on the next page. The dated list goes across the page in both */}
        <div className="er-cols">
          <StatedFiguresCard ctx={ctx} />
          <ValueChainCard ctx={ctx} />
          {(!chain || full || manySegments) && <SegmentsCard ctx={ctx} />}
          {!full && !chain && cycle}
        </div>
        {!full && chain && <div className="er-cols">{!manySegments && <SegmentsCard ctx={ctx} />}{cycle}</div>}
        {!full && <><AcquisitionsCard ctx={ctx} part="across" /><AcquisitionsCard ctx={ctx} part="deals" /></>}
        {full && <><div className="er-grid er-grid-2 er-gap">{cycle}<AcquisitionsCard ctx={ctx} part="figures" /></div><AcquisitionsCard ctx={ctx} part="deals" /></>}
        <div className="er-cols er-gap">
          <ManagementCard ctx={ctx} />
          <OwnershipCard ctx={ctx} wide />
        </div>
      </VariantProvider>
    </section>
  );
}

function MarketPositionSection({ ctx, n }: { ctx: ResearchContext | null; n: string }) {
  return (
    <section className="er-section" id="er-position">
      <SectionHead n={n} name={<>Industry, market &amp; technical position</>} title={<>What drives the industry, and how the stock and its sector are trading.</>}>
              Industry figures from official releases and the company's own filings; prices from NSE (split and bonus adjusted, dividends excluded); readings are the stored outputs of the app's screens. Context, not a trading signal. <Tag kind="calculated" />
            </SectionHead>
      {!ctx && <p className="er-muted er-keep" style={{ fontSize: 12.5 }}>The industry, market and technical readings were not saved with this report, and are not read today for a report of an earlier day.</p>}
      <VariantProvider variant="editorial">
        <div className="er-cols">
          <IndustryCard ctx={ctx} />
          <MacroCard ctx={ctx} />
        </div>
        <div className="er-grid er-grid-2 er-gap er-tech"><ReturnsCard ctx={ctx} /><TechnicalPositionCard ctx={ctx} /></div>
        <div className="er-cols er-gap">
          <TrendTableCard ctx={ctx} wide />
        </div>
      </VariantProvider>
    </section>
  );
}

function DeepRiskRegister({ ctx }: { ctx: ResearchContext | null }) {
  const risks = ctx?.deep?.risks ?? [];
  const tr = ctx?.deep?.triggers;
  const res = ctx?.results;
  if (!risks.length && !tr && !res) return null;
  const points = (["watch", "bullish", "bearish"] as const).reduce((n, k) => n + Math.min(4, tr?.[k]?.length ?? 0), 0);
  const long = risks.length > 3 || points > 5;       // across the page, one under the other, so that they can go on over a page
  return (
    <div className={long ? "er-stack er-wide" : "er-grid er-grid-2"} style={{ marginTop: 16 }}>
      {risks.length > 0 && (
        <div className="er-card er-card-flowing">
          <div className="er-chart-title"><div><h3>Risk register</h3><p>The deep report's rule-based risks, from this company's own figures <Tag kind="calculated" /></p></div></div>
          <ul className="er-lines" style={{ fontSize: 12, color: "var(--er-muted)" }}>
            {risks.map((r, i) => <li key={i}><strong style={{ color: "var(--er-deep)" }}>{r.kind} ({r.severity.toLowerCase()})</strong>: {r.text}</li>)}
          </ul>
        </div>
      )}
      {(tr || res) && (
        <div className="er-card">
          <div className="er-chart-title"><div><h3>What to monitor</h3><p>The next results, and levels that would change the model's view <Tag kind="calculated" /></p></div></div>
          <div className={long ? "er-monitor" : undefined}>{res && (
            <div style={{ marginBottom: 8 }}>
              <div style={{ fontSize: 11, fontWeight: 700, textTransform: "uppercase", color: "var(--er-gold-ink)" }}>Next results</div>
              <p style={{ fontSize: 12, margin: "2px 0 0", color: "var(--er-muted)" }}>
                {keep(res.next ? `Board meeting on ${res.next.date} (${res.next.purpose}), per NSE's event calendar.`
                  : `Not announced yet. The quarter ending ${res.next_quarter_end} must be reported by ${res.due_by} (SEBI LODR Reg. 33).`)}
                {keep(res.last ? ` Last results meeting: ${res.last.date}.` : "")}
              </p>
            </div>
          )}
          {tr && (["watch", "bullish", "bearish"] as const).map((k) => (tr[k]?.length ? (
            <div key={k} style={{ marginBottom: 8 }}>
              <div style={{ fontSize: 11, fontWeight: 700, textTransform: "uppercase", color: k === "bearish" ? P.risk : k === "bullish" ? P.good : "var(--er-gold-ink)" }}>{k === "watch" ? "Watch" : k === "bullish" ? "Better than modelled if" : "Worse than modelled if"}</div>
              <ul className="er-points" style={{ margin: 0, paddingLeft: 16, fontSize: 12, color: "var(--er-muted)" }}>{tr[k]!.slice(0, 4).map((x, i) => <li key={i}>{x}</li>)}</ul>
            </div>) : null))}</div>
        </div>
      )}
    </div>
  );
}
