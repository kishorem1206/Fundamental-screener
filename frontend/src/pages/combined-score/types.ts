// Types of the framework scores and the stock detail, used by Combined Score, the API calls and the Editorial report.
import type { TrendlineBrief } from "../../shared/lib/trendlineStatus";
import type { MarketBrief } from "../../shared/lib/marketStatus";
import type { Convergence } from "./ConvergencePanel";

export interface FrameworkScoreRow {
  stock_id: string;
  symbol: string;
  company_name: string;
  sector: string | null;
  market_cap: number | null;
  as_of: string;
  basis: "QUICK" | "FULL";
  latest_fy: string | null;
  trend: string | null;
  classification: string | null;
  action: string | null;
  quality: number | null;
  business_quality: number | null;
  fundamental: number | null;
  quantitative: number | null;
  relative_strength: number | null;
  technical: number | null;
  valuation: number | null;
  valuation_view: string | null;
  quality_change_6m: number | null;
  quality_change_12m: number | null;
  quality_direction: string | null;
  sector_rank?: { rank: number; of: number; top_pct: number; label: string; group: string; level: string } | null;
  combined?: number | null;
  research_class?: string | null;
  confidence_label?: string | null;
  risk_reward?: number | null;
  stage?: number | null;
  sub_stage?: string | null;
  cmp?: number | null;
  rs_improving?: boolean | null;
  trendline?: TrendlineBrief | null;
  market?: MarketBrief | null;
}

export type Part = { score: number | null; weight?: number; reason?: string; note?: string; source?: string; basis?: string; [k: string]: unknown };

export type Alt = { symbol: string; company_name: string; classification: string; action: string; quality: number | null;
  fundamental: number | null; relative_strength: number | null; technical: number | null; valuation: number | null; valuation_view: string | null };

export interface SebiOrderItem { date: string; title: string; kind: string; outcome: string | null; penalty_rs: number | null; role: string;
  company_named: boolean | null; grade: string; points: number; url: string; pdf_url: string | null }
export interface RatingItem { date: string; agency: string | null; instrument: string | null; rating: string | null; short_term: string | null;
  outlook: string | null; action: string | null; previous_rating: string | null; previous_outlook: string | null; parsed: boolean;
  filing_url: string; rationale_url: string | null; excerpt?: string | null }
export interface RiskRecord {
  regulatory: { measured: boolean; reason?: string; window?: string; orders: SebiOrderItem[]; deduction: number; red_flag: string | null };
}
export interface CreditRatings { letters: number; read: number; current: RatingItem | null; by_agency: Record<string, RatingItem>; history: RatingItem[]; source: string }
export interface FrameworkStockDetail extends FrameworkScoreRow {
  best_alternative?: Alt | null;
  convergence?: Convergence;
  risk?: RiskRecord | null;
  sector_flow?: import("../markets/macro/MacroPage").SectorFlow | null;
  estimates?: { eps_now: number; estimate_for: string; revision_pct: number | null; over: string; raised_30d: number | null; cut_30d: number | null;
    analysts: number | null; as_of: string; source: string } | null;
  replacement?: { existing: string; candidate: string; differences: Record<string, number | null>; why_better: string[];
    valuation: { existing: string | null; candidate: string | null };
    risk: { existing: Record<string, number | null>; candidate: Record<string, number | null> } } | null;
  detail: {
    quality?: { score: number | null; band: string | null; formula?: string; capped?: string; governance_red_flag?: string };
    business_quality?: { score: number | null; coverage: number; components: Record<string, Part>; not_measured: string[]; source: string | null; years_on_record: number };
    fundamental?: { score: number | null; coverage: number; components: Record<string, Part>; double_in: Record<string, unknown>; long_run_growth: Part | null };
    trend?: { trend: string; reason?: string; signals: { signal: string; reading: string; vote: number }[] };
    decision?: { classification: string | null; action: string | null; size: string | null; matrix: string | null; why: string[];
      gates: { core: boolean; preferred: boolean; recovery: boolean; tactical: boolean; red_flags: string[] };
      interpretation: { strong: string[]; weak: string[]; improving: string[]; deteriorating: string[]; performance: string | null; why: string[] | null } };
    momentum?: { direction: string; current?: number;
      "6m"?: { quality: number | null; change: number | null; method: string; as_of?: string; reason?: string };
      "12m"?: { quality: number | null; change: number | null; method: string; as_of?: string; reason?: string } };
    technical?: { score: number | null; reason?: string; components: Record<string, Part>; as_of?: string };
    valuation?: { score: number | null; view: string | null; reason?: string; interpretation?: string; components: Record<string, Part>;
      pe: number | null; market_cap_cr: number; market_cap_source: string; ttm_profit_cr: number | null; ttm_note?: string | null; as_of?: string };
    quantitative?: { score: number | null; coverage: number; components: Record<string, Part>; not_measured: string[]; as_of: string | null };
    relative_strength?: { score: number | null; reason?: string; components: Record<string, Part>; as_of?: string;
      why_holding_up?: { sector_weak_over: string[]; stock_ahead_of_sector_over: string[]; reasons: string[] } };
  };
}

export interface FrameworkScoresResponse {
  total: number;
  scores: FrameworkScoreRow[];
  sectors: string[];
  class_counts?: Record<string, number>;
  market?: { score: number | null; text: string; view?: string; as_of?: string } | null;
}
