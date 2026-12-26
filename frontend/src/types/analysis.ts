import type { ReportBlueprint } from "./company";

// backend app/prices/official_close.py: the price an end-of-day report goes by
export interface ReportPrice {
  price: number;
  price_kind?: "OFFICIAL_CLOSE" | "PRIOR_CLOSE" | "UNOFFICIAL";
  session?: string;                // the trading day of the close
  wanted_session?: string;         // PRIOR_CLOSE: the later day whose close is not on file
  previous_close: number | null;
  change_pct: number | null;
  change_note?: string | null;
  nse_quote?: Record<string, unknown> | null;
  last_trade?: { price: number; at: string | null; source: string | null } | null;
  currency: string;
  as_of: string;
  source: string;
}

// Growth a year between the years on file, for a company with too few of them for a 3-year rate
export interface GrowthOnRecord { from: string; to: string; years: number; revenue: number | null; pat: number | null }

export interface Metrics {
  pe_note?: string | null;      // why there is no P/E (a loss over the last four quarters)
  pe_as_of?: string | null;
  _metric_sources?: Record<string, string>;
  roce_basis?: string | null;
  // backend app/reporting/report_check.py: figures printed in more than one place, compared after every build
  _report_check?: { status: "OK" | "MISMATCH"; checks: { figure: string; status: "OK" | "MISMATCH" | "SKIPPED"; values: Record<string, number> }[]; consistency?: ConsistencyAudit | null };
  years_available: string[];
  data_years: number;
  latest_fy: string | null;
  missing_fields: string[];
  data_is_stale: boolean;
  fetched_at: string | null;
  revenue_cagr_3y: number | null;
  revenue_cagr_5y: number | null;
  revenue_cagr_10y: number | null;
  ebitda_cagr_3y: number | null;
  pat_cagr_3y: number | null;
  pat_cagr_5y: number | null;
  pat_cagr_10y: number | null;
  eps_cagr_3y: number | null;
  eps_cagr_5y: number | null;
  eps_cagr_10y: number | null;
  fcf_cagr_3y: number | null;
  gross_margin: number | null;
  ebitda_margin: number | null;
  ebit_margin: number | null;
  pat_margin: number | null;
  roe: number | null;
  roa?: number | null;
  roce: number | null;
  roic: number | null;
  normalized_eps: number | null;
  cfo_latest: number | null;
  fcf_latest: number | null;
  fcf_yield: number | null;
  cfo_to_pat: number | null;
  fcf_to_pat: number | null;
  fcf_margin: number | null;
  debt_to_equity: number | null;
  net_debt: number | null;
  net_debt_to_ebitda: number | null;
  growth_on_record?: GrowthOnRecord | null;
  interest_coverage: number | null;
  current_ratio: number | null;
  quick_ratio: number | null;
  cash_conversion_cycle: number | null;
  inventory_days: number | null;
  receivable_days: number | null;
  payable_days: number | null;
  asset_turnover: number | null;
  capex_to_revenue: number | null;
  pe_ratio: number | null;
  forward_pe: number | null;
  pb_ratio: number | null;
  ev_to_ebitda: number | null;
  ev_to_sales: number | null;
  ev_to_fcf: number | null;
  peg_ratio: number | null;
  earnings_yield: number | null;
  dividend_yield: number | null;
  p_fcf: number | null;
  implied_pe_3y_avg: number | null;
  implied_pe_5y_avg: number | null;
  market_cap: number | null;
  enterprise_value: number | null;
  // Cyclicality
  is_cyclical: boolean | null;
  ebitda_margin_cv: number | null;
  ebitda_margin_peak: number | null;
  ebitda_margin_trough: number | null;
  cycle_position: number | null;
  roce_peak: number | null;
  roce_trough: number | null;
  roce_cycle_position: number | null;
  // Working capital cycle trends
  inventory_days_trend: string | null;
  receivable_days_trend: string | null;
  payable_days_trend: string | null;
  ccc_trend: string | null;
  wc_to_revenue_trend: string | null;
  working_capital_latest: number | null;
  wc_to_revenue_latest: number | null;
  // ROIC decomposition
  nopat_margin_latest: number | null;
  capital_turnover_latest: number | null;
  nopat_margin_3y_avg: number | null;
  capital_turnover_3y_avg: number | null;
  // Historical averages (from engine.py _series_avg)
  ebitda_margin_3y_avg: number | null;
  ebitda_margin_5y_avg: number | null;
  pat_margin_3y_avg: number | null;
  pat_margin_5y_avg: number | null;
  roce_3y_avg: number | null;
  roce_5y_avg: number | null;
  roe_3y_avg: number | null;
  roe_5y_avg: number | null;
  roa_3y_avg: number | null;
  roa_5y_avg: number | null;
  debt_to_equity_3y_avg: number | null;
  debt_to_equity_5y_avg: number | null;
  fcf_to_pat_3y_avg: number | null;
  fcf_to_pat_5y_avg: number | null;
  net_debt_to_ebitda_3y_avg: number | null;
  net_debt_to_ebitda_5y_avg: number | null;
  interest_coverage_3y_avg: number | null;
  asset_turnover_3y_avg: number | null;
  inventory_days_3y_avg: number | null;
  receivable_days_3y_avg: number | null;
  gross_margin_3y_avg: number | null;
  gross_margin_5y_avg: number | null;
  // Trends
  roce_trend: string | null;
  roe_trend: string | null;
  ebitda_margin_trend: string | null;
  pat_margin_trend: string | null;
  debt_trend: string | null;
  fcf_trend: string | null;
  // Series: year → value
  revenue_series: Record<string, number | null>;
  ebitda_series: Record<string, number | null>;
  pat_series: Record<string, number | null>;
  eps_series: Record<string, number | null>;
  cfo_series: Record<string, number | null>;
  fcf_series: Record<string, number | null>;
  roce_series: Record<string, number | null>;
  roe_series: Record<string, number | null>;
  ebitda_margin_series: Record<string, number | null>;
  pat_margin_series: Record<string, number | null>;
  d_e_series: Record<string, number | null>;
  net_debt_series: Record<string, number | null>;
  piotroski: PiotroskiScore | null;
}

export interface PiotroskiComponent {
  key: string;
  label: string;
  passed: boolean | null;
  detail: string;
}
export interface PiotroskiScore {
  score: number | null;
  checks_available: number;
  fiscal_year?: string;
  prior_fiscal_year?: string;
  components: PiotroskiComponent[];
}

export interface Scores {
  overall: number | null;
  growth: number | null;
  // Components blended into `growth` above (see backend scoring.py's
  // `_growth_score()`): annual is FY-CAGR-based, quarterly is a recency-
  // weighted trailing-4Q-vs-prior-4Q score. `growth_quarterly` is null
  // when too few quarters are on record, in which case growth == growth_annual.
  growth_annual: number | null;
  growth_quarterly: number | null;
  profitability: number | null;
  cash_flow: number | null;
  balance_sheet: number | null;
  efficiency: number | null;
  valuation: number | null;
  overall_rating: string | null;
  valuation_view: string | null;
  sector_matched: boolean;
  // How the direction of returns and margins moved `profitability` (backend
  // scoring.py::profitability_direction): points, and the trend label per metric.
  profitability_direction?: { adjustment: number; signals: Record<string, string> };
  red_flags: string[];
  weights: Record<string, number>;
  // What a component holds where it is not what its name says (in reports before 26 Dec 2026 a lender's "cash flow" slot is its net margin; since then it is left out). `ranked`
  // false: a stand-in or fixed number, never called the strongest or weakest side of the business.
  component_notes?: Partial<Record<string, { label: string; note: string; ranked: boolean }>>;
  refinement?: {
    pre_refinement_overall?: number | null;
    governance?: { penalty: number; flags: { event_type: string; severity: string; event_date: string; description: string; points?: number /* not in analyses stored before it was added */ }[] } | null;
  } & Record<string, unknown>;
}

// How the overall score comes about (backend score_breakdown.py): each part's measures, shares, points and later steps.
export interface ScorePart { key: string; label: string; value: string | null; score: number; share: number; points: number; rule?: string | null; parts?: ScorePart[] }
export interface ScoreStep {
  key: "direction" | "second_look"; label: string; points: number; why: string; parts: ScorePart[];
  look_score?: number; flags?: string[]; flag_points?: number; parts_missing?: string; old_rule?: string;
}
export interface ScoreRow {
  key: string; label: string; note: string | null; weight: number; share: number; score: number | null; points: number;
  parts: ScorePart[]; average: number | null; steps: ScoreStep[]; left_out: { label: string; why: string }[]; capped?: boolean; adds_up: boolean; mismatch?: string;
}
export interface ScoreBreakdown {
  overall: number; rating: string | null; rows: ScoreRow[]; total: number; adds_up: boolean;
  deduction: { points: number; flags: { description: string; points?: number }[]; checked: boolean };
}

export interface Risk {
  severity: string;
  category: string;
  title?: string;
  description: string;
  mitigation?: string;
  evidence?: Record<string, unknown>;
  confidence?: number;
}

export interface Catalyst {
  type?: string;
  category?: string;
  title?: string;
  description: string;
  impact?: string;
  timeframe?: string;
  severity?: string;
  confidence?: number;
}

export interface AIAnalysis {
  rating: string;
  conviction?: string;
  confidence?: number;
  valuation_view?: string;
  model?: string;
  unavailable?: string;     // why there is no commentary (the free models were out of allowance)
  /** how the step went (backend app/llm/commentary.py): code OK, API_ERROR, TIMEOUT, INVALID_JSON, EMPTY_RESPONSE, ALL_CLAIMS_REJECTED ... */
  status?: { code: string; reason?: string | null; tries?: { model: string; code: string }[]; sentences_removed?: number };
  /** for each part, what kind of statement each sentence is */
  kinds?: Record<string, ("FACT" | "INFERENCE" | "UNCERTAINTY")[]>;
  cash_flow_assessment?: string;
  balance_sheet_assessment?: string;
  management_execution?: string;
  key_uncertainties?: string[];
  thesis_breakers?: string[];
  // Quantitative sub-scores
  business_quality?: number;
  growth_quality?: number;
  financial_quality?: number;
  // Narrative fields
  executive_summary?: string;
  business_quality_assessment?: string;
  financial_health_summary?: string;
  growth_outlook?: string;
  valuation_commentary?: string;
  investment_thesis?: string[];
  bull_case?: string[] | string;
  bear_case?: string[] | string;
  key_risks?: string[];
  key_catalysts?: string[];
  catalysts?: string[];
  monitoring_points?: string[];
  competitive_position?: string;
  industry_attractiveness?: string;
  /** who wrote each part (backend app/llm/narrative.py): RULE and CHOSEN are the app's sentences from the report's facts, chosen by rule or by the model; MODEL is the model's own */
  origin?: Record<string, "RULE" | "CHOSEN" | "MODEL">;
  /** the model's own sentence beside a part, let through by the checks */
  readings?: Record<string, string>;
  /** how many of the model's sentences did not agree with the figures; the sentences themselves are not sent */
  left_out?: number;
  /** why no model answered; the statements are then chosen by rule */
  note?: string;
}

export interface SectorMetric {
  name: string;
  label?: string;
  value?: number | string | null;
  unit?: string;
  status?: string;    // EXCELLENT | GOOD | FAIR | POOR | N/A
  score?: number | null;
  weight?: number;
  importance?: string;
  direction?: string;
  description?: string;
  available?: boolean;
  na_message?: string | null;
  source_note?: string | null;    // "September 2026, investor presentation" for a figure read from a filing
  applicable_to?: string[];
  sector_median?: number | null;
  sector_percentile?: number | null;
  sector_rank?: PeerRank | null;
  status_label?: string | null;    // the word printed: LOW, not EXCELLENT, for a low multiple
  sector_aggregate?: number | null;  // P/E row only: the peer aggregate P/E, shown as the headline before the median
}

export interface SectorRedFlag {
  name: string;
  triggered: boolean;
  severity?: string;
  message?: string;
}

export interface SectorAnalysis {
  sector_name?: string;
  framework?: string;
  framework_class?: string;
  description?: string;
  sector_matched: boolean;
  sector_score?: number | null;
  key_metrics?: SectorMetric[];
  available_metric_names?: string[];
  unavailable_metric_names?: string[];
  red_flags?: SectorRedFlag[];
  sector_metrics?: Record<string, number | null>;
  sector_risks?: Risk[];
  sector_weights?: Record<string, number>;
}

export interface PeerEntry {
  stock_id?: string;
  company_name: string;
  symbol: string;
  exchange?: string;
  market_cap?: number | null;
  market_cap_category?: string | null;
  // Key metrics fetched from yfinance per peer
  revenue_cagr_3y?: number | null;
  ebitda_margin?: number | null;
  pat_margin?: number | null;
  roce?: number | null;
  roe?: number | null;
  roa?: number | null;
  debt_to_equity?: number | null;
  net_debt_to_ebitda?: number | null;
  fcf_to_pat?: number | null;
  pe_source?: string | null;       // who printed it: SCREENER or NSE
  pe_ratio?: number | null;
  pb_ratio?: number | null;
  ev_to_ebitda?: number | null;
  peg_ratio?: number | null;
  // Sector-specific key metrics (e.g. hospitals' bed_occupancy_pct/arpob/
  // alos_days/arpp — see app/fundamental/sectors/*.py's key_metrics()), keyed by the
  // same metric `name` used in SectorAnalysis.key_metrics. Only populated
  // for metric ids this peer already has on file in metric_store — most
  // peers that haven't themselves been analyzed on this platform will show
  // null here, which is a real "not yet available" state, not a bug.
  sector_metrics?: Record<string, number | null>;
}

/** One company's place among its peers (backend calculations/peer_rank.py). percentile: share of the peers it stands ahead of. */
export interface PeerRank {
  percentile: number | null; place: number | null; of: number; peers: number; text: string | null;
  direction: "higher_is_better" | "lower_is_better" | "none"; status: "OK" | "NO_VALUE" | "TOO_FEW_PEERS";
}

export interface DataQualityDetail {
  parts: { key: string; label: string; said: string; level: "GOOD" | "PARTLY" | "LOW" }[];
  data_quality: number | null; confidence: number | null; data_quality_formula: string; confidence_formula: string;
}

/** Every figure the report prints more than once, compared (backend reporting/consistency.py). */
export interface ConsistencyAudit {
  version?: number;                // 2 since 27 Dec 2026: counted from what is printed; an earlier count is not shown
  status: "OK" | "DIFFERENT"; repeated: number; matches: number; discrepancies: number; different: string[]; incomparable: string[]; single: string[];
  rows: { figure: string; unit: string; status: "SAME" | "DIFFERENT" | "NOT_COMPARABLE" | "ONE_PLACE"; why: string | null;
    groups?: { period: string | null; basis: string | null; formula: string | null; places: number; agree: boolean | null }[];
    places: { block?: string; place: string; shown?: string | null; value: number; unit: string; period: string | null; basis: string | null; source: string | null; formula: string | null }[] }[];
}

export interface PeersData {
  sector?: string;
  industry?: string;
  peer_count?: number;
  peers: PeerEntry[];
  company_metrics?: Record<string, number | null>;
  sector_medians?: Record<string, number | null>;
  company_percentiles?: Record<string, number | null>;
  company_ranks?: Record<string, PeerRank>;
  // Which keys in company_metrics/sector_medians/company_percentiles above
  // are the sector-specific (non-yfinance) ones for this analysis's
  // framework — lets the UI split "universal financial ratios" from
  // "sector-specific operating KPIs" without hardcoding a per-sector list.
  sector_metric_ids?: string[];
  note?: string;
  // Peer P/E benchmark: aggregate (total market cap ÷ total earnings) is the headline, the median second
  // (backend fundamental/pipeline/orchestrator.py `pe_benchmark`). Absent on analyses made before 6 Dec 2026.
  pe_benchmark?: PeBenchmark | null;
}

export interface PeBenchmark {
  aggregate: number;
  median: number | null;
  n_used: number;
  low: number;
  high: number;
  not_meaningful: { name: string; symbol?: string; why: string }[];
  method: string;
}

export interface FullAnalysis {
  id: string;
  data_quality?: DataQualityDetail | null;
  consistency?: ConsistencyAudit | null;
  stock_id: string;
  status: string;
  overall_score: number | null;
  confidence_score: number | null;
  data_quality_score: number | null;
  ai_rating: string | null;
  valuation_rating: string | null;
  company_info: {
    stock_id?: string;
    symbol: string;
    exchange: string;
    company_name: string;
    sector: string | null;
    industry: string | null;
    basic_industry?: string | null;
    market_cap: number | null;
    market_cap_category: string | null;
    current_price?: ReportPrice | null;
    multiples_at?: { market_cap: number; price: number | null; at: string | null } | null;     // a report made while the market was open
    week52_high?: number | null;
    week52_low?: number | null;
  } | null;
  metrics: Metrics | null;
  scores: Scores | null;
  score_breakdown?: ScoreBreakdown | null;
  sector_analysis: SectorAnalysis | null;
  peers: PeersData | null;
  risks: Risk[];
  catalysts: Catalyst[];
  ai_analysis: AIAnalysis | null;
  metric_validations: Record<string, { status: string; value: number | null }> | null;
  report_blueprint: ReportBlueprint | null;
  report_available: boolean;
  created_at?: string | null;
  started_at?: string | null;
  completed_at: string | null;
  exported_at?: string | null;   // when a downloaded file was made; not there on the live page
}
