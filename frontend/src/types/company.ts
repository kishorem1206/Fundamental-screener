export interface CompanySummaryResponse {
  company_id: string;
  summary: {
    about: string | null;
    key_points: string | null;
    source: string;
    retrieved_at: string;
  } | null;
}

export interface NewsItem {
  headline: string;
  summary: string | null;
  provider: string | null;
  url: string | null;
  published_at: string | null;
}
export interface CompanyNewsResponse {
  company_id: string;
  source: string;
  news: NewsItem[];
}

export interface EarningsCalendarResponse {
  company_id: string;
  source: string;
  calendar: {
    next_earnings_date: string | null;
    ex_dividend_date: string | null;
    expected_eps_avg: number | null;
    expected_eps_low: number | null;
    expected_eps_high: number | null;
    expected_revenue_avg: number | null;
    expected_revenue_low: number | null;
    expected_revenue_high: number | null;
  } | null;
}

export interface CorporateActionItem {
  date: string;
  type: string;
  value: number;
}
export interface CorporateActionsResponse {
  company_id: string;
  source: string;
  actions: CorporateActionItem[];
}

export interface ForwardEstimateItem {
  period_label: string;
  avg: number | null;
  low: number | null;
  high: number | null;
  num_analysts: number | null;
  growth_pct: number | null;
}
export interface ForwardEstimatesResponse {
  company_id: string;
  source: string;
  estimates: Record<string, ForwardEstimateItem[]>;
}

export interface InsiderActivityItem {
  date: string;
  insider_name: string | null;
  position: string | null;
  text: string | null;
  shares: number | null;
  value: number | null;
  ownership_type: string | null;
}
export interface InsiderActivityResponse {
  company_id: string;
  source: string;
  transactions: InsiderActivityItem[];
}

export interface BusinessSegmentItem {
  segment_name: string;
  fiscal_year: string;
  revenue: number;
  currency: string;
}
export interface BusinessSegmentsResponse {
  company_id: string;
  source: string;
  segments: BusinessSegmentItem[];
}

export interface BlueprintItem {
  title?: string;
  description?: string;
  question?: string;
  answer?: string;
  severity?: string;
}
export interface BlueprintSection {
  id: string;
  type: "text" | "business_model" | "insight_cards" | "risk_cards" | "qa_cards" | string;
  title: string;
  content?: string;
  key_points?: string[];
  items?: BlueprintItem[];
}
export interface ReportBlueprint {
  report: { company: string | null };
  sections: BlueprintSection[];
}

export interface AnalystConsensusEntry {
  num_analysts: number | null;
  sentiment: string | null;
  buy_pct: number | null;
  hold_pct: number | null;
  sell_pct: number | null;
  target_price_mean: number | null;
  target_price_low: number | null;
  target_price_high: number | null;
  price_at_capture: number | null;
  implied_upside_pct: number | null;
  source: string;
  retrieved_at: string;
  disclaimer: string;
}
export interface AnalystConsensusResponse {
  company_id: string;
  by_source: Record<string, AnalystConsensusEntry>;
}

export interface MoverStock {
  ticker_id?: string;
  ticker?: string;
  company_name?: string;
  company?: string;
  price?: string | number;
  percent_change?: string | number;
  net_change?: string | number;
  volume?: string | number;
  overall_rating?: string;
  [key: string]: unknown;
}
export interface MarketMoversResponse {
  trending: { trending_stocks?: { top_gainers?: MoverStock[]; top_losers?: MoverStock[] } } | null;
  nse_most_active: MoverStock[] | null;
  bse_most_active: MoverStock[] | null;
  price_shockers: Record<string, MoverStock[]> | null;
  week_52_high_low: Record<string, { high52Week?: MoverStock[]; low52Week?: MoverStock[] }> | null;
}

export interface SectorMemberStock {
  stock_id: string | null;
  symbol: string;
  company_name: string;
  basic_industry: string | null;
  market_cap_cr: number | null;
  market_cap_category: string | null;
}
export interface SectorCount {
  sector: string;
  count: number;
  stocks: SectorMemberStock[];
}
export interface SectorCountsResponse {
  sector_counts: SectorCount[];
  total: number;
}

export interface BrokerReportItem {
  report_date: string;
  broker_name: string;
  rating: string | null;
  target_price: number | null;
  ltp_at_capture: number | null;
  price_at_reco: number | null;
  change_since_reco_pct: number | null;
  upside_pct: number | null;
  reco_changed: boolean;
  target_changed: boolean;
}
export interface BrokerReportsResponse {
  company_id: string;
  source: string;
  reports: BrokerReportItem[];
}

// ── Premium PDF System, Stage B1 — Brand Portfolio ──────────────────────
export interface BrandItem {
  brand_name: string;
  category: string | null;
  ownership: string | null;
  market_share_pct: number | null;
  market_share_context: string | null;
  license_expiry: string | null;
}
export interface BrandsResponse {
  company_id: string;
  brands: BrandItem[];
}

// ── Concall Intelligence System (Stage C5) + Premium PDF System Stages
// B2/B3/B5, plus Results & Concall Highlights (arthneeti.com primary /
// generated fallback) — this app's first frontend surface for any of it. ──
export interface ConcallGuidanceItem {
  metric: string;
  category: string | null;
  period: string | null;
  scope?: string | null;    // what the figure is for when it is not the whole company, or not a target
  kind?: string;            // FORMAL_GUIDANCE, MANAGEMENT_EXPECTATION, INQUIRY_PIPELINE ... (backend guidance_sense.py::KINDS)
  kind_label?: string;
  guidance_type: string;
  target_low: number | null;
  target_high: number | null;
  target_value: number | null;
  unit: string | null;
  tone: string | null;
  confidence: string | null;
  certainty: string | null;
  conditional: boolean;
  status: string;
  // The verbatim (lightly transcribed) management quote this row was
  // extracted from — real context for a generic/"other" row that has no
  // clean structured target.
  statement?: string | null;
  speaker?: string | null; speaker_role?: string | null;
  refers_to?: string | null;  // what "that" stands for, from the sentence before
  target?: string | null;     // the figure in the unit its own words give; null when they do not say one
  figure_note?: string | null;
  comparison?: string; comparison_label?: string; compared_with?: string | null;   // beside the call before (concall_report_data.COMPARISONS)
  entity?: { name: string; relation: string | null; basis: string | null } | null;  // another company of the group the figure is of
  times_said?: number;        // the same target given more than once on the call
  excerpt?: string | null;    // the sentence that carries the figure, or the first one that looks ahead
}
export interface ConcallCredibilityItem {
  metric: string;
  guidance_count: number;
  upgraded_count: number;
  downgraded_count: number;
  reiterated_count: number;
  last_status: string;
}
export interface ConcallPromiseItem {
  promise: string;
  category: string | null;
}
export interface ConcallTopicSentimentItem {
  topic: string;
  sentiment: "POSITIVE" | "NEGATIVE" | "NEUTRAL" | "MIXED";
  arrow: string;
}
export interface ConcallGuidanceConsistency {
  score: number;
  metrics_tracked: number;
  total_updates: number;
}
export interface ConcallHighlightSection {
  heading: string;
  bullets: string[];
}
export interface ConcallHighlights {
  source: "ARTHNEETI" | "GENERATED";
  source_url: string | null;
  sections: ConcallHighlightSection[];
}
export interface ConcallLatestTranscript {
  quarter: string | null;
  call_date: string | null;
  filing_date: string | null;
  management_participants: { name: string; title?: string }[];
}
export interface ConcallIntelligenceResponse {
  latest_transcript: ConcallLatestTranscript | null;
  topic_sentiment: ConcallTopicSentimentItem[];
  what_changed: string[];
  has_previous_call: boolean;
  guidance_consistency: ConcallGuidanceConsistency | null;
  guidance: ConcallGuidanceItem[];
  credibility: ConcallCredibilityItem[];
  promises: ConcallPromiseItem[];
  highlights: ConcallHighlights | null;
}

// ── Premium PDF System, Stages B4/B6/B7 ─────────────────────────────────
export interface PeerPerformancePoint {
  date: string;
  value: number;
}
export interface PeerPerformanceSeries {
  name: string;
  symbol: string;
  is_subject: boolean;
  points: PeerPerformancePoint[];
}
export interface PeerPerformanceData {
  period: string;
  series: PeerPerformanceSeries[];
}
export interface SourceLedgerEntry {
  source: string;
  type: string;
  used_for: string;
  tier: number;
  date_from: string | null;
  date_to: string | null;
  fact_count: number;
}
export interface ChangeLogData {
  previous_analysis_id: string;
  previous_completed_at: string | null;
  changes: string[];
  new_risks: string[];
  resolved_risks: string[];
  has_material_change: boolean;
}
export interface PricePoint {
  date: string;
  close: number;
}
export interface PriceChartData {
  "1y": PricePoint[];
  "5y": PricePoint[];
}
export interface SalesMarginPoint {
  period: string;
  sales: number | null;
  operating_profit?: number | null;
  opm: number | null;
  npm: number | null;
  net_profit: number | null;
}
export interface ValuationHistoryPoint {
  period: string;
  eps: number | null;
  pe: number | null;
  pb: number | null;
}
export interface RoceHistoryPoint {
  period: string;
  roce: number | null;
}
export interface HistoryChartsResponse {
  company_id: string;
  sales_and_margins: SalesMarginPoint[];
  valuation: ValuationHistoryPoint[];
  roce_history: RoceHistoryPoint[];
}

export interface PremiumExtrasResponse {
  company_id: string;
  peer_performance: PeerPerformanceData;
  source_ledger: SourceLedgerEntry[];
  change_log: ChangeLogData | null;
  price_chart: PriceChartData;
}
