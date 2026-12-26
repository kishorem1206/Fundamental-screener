import type { FullAnalysis } from "./analysis";

// P&L Analysis Engine ("P&L Intelligence") — matches
// backend/app/fundamental/calculations/pl_intelligence/__init__.py::compute_pl_intelligence()'s
// output, served by GET /api/pl-intelligence/{company_id}. A separate live
// fetch (like history-charts/premium), not part of FullAnalysis.
export interface PlCascadePeriod {
  revenue: number | null;
  cogs: null;
  gross_profit: null;
  gross_margin: null;
  gross_margin_confidence: "LOW";
  opex: number | null;
  ebitda: number | null;
  ebitda_margin: number | null;
  depreciation: number | null;
  ebit: number | null;
  ebit_margin: number | null;
  finance_cost: number | null;
  other_income: number | null;
  exceptional_items: null;
  pbt: number | null;
  tax: number | null;
  pat: number | null;
  pat_margin: number | null;
}

export interface PlPeerMetricStats {
  company_value: number | null;
  peer_median: number | null;
  peer_mean: number | null;
  peer_min: number | null;
  peer_max: number | null;
  percentile: number | null;
}

export interface PlDoublingResult {
  doubling_years: number | null;
  start_year?: number;
  end_year?: number;
  method: "EMPIRICAL" | "CAGR_THEORETICAL" | "TOO_FEW_YEARS" | null;
  speed: string | null;
}

export interface MarginWindow { from: string; to: string; from_value: number; to_value: number }

export interface PlIntelligence {
  period: string | null;
  statement_type: string;
  // True only when this company has NO data under the other statement
  // type at all (confirmed live on Netweb/Bandhan Bank — not an ingestion
  // gap, Screener.in genuinely has nothing there) — the toggle should be
  // hidden in that case, not offer a choice that doesn't really exist.
  single_statement_source: boolean;
  // What the accounts shown are, where `statement_type` is only the toggle's label
  filed_basis?: string;
  // Lenders and insurers: why operating-margin and core-income tests are left out. The fields of those tests are then empty.
  not_applicable?: string;
  cascade: Record<string, PlCascadePeriod>;
  margins: {
    ebitda_margin: number | null;
    ebit_margin: number | null;
    pat_margin: number | null;
    margin_direction: string | null;
    ebitda_margin_direction: string | null;
    // the years each direction describes, with the margin at both ends
    margin_window?: MarginWindow | null;
    ebitda_margin_window?: MarginWindow | null;
    stability: {
      current: number | null; avg_5y: number | null; avg_years?: number; avg_10y: number | null;
      stdev: number | null; max: number | null; min: number | null; classification: string;
    };
  };
  peer_percentiles: {
    peer_count: number;
    period: string | null;
    statement_type: string;
    // Where each margin's peer set came from: the P&L ledger, or the Yahoo
    // figures behind the Peers tab when no peer has ledger data yet.
    peer_source?: Record<string, "LEDGER" | "YAHOO_PEER_TAB">;
    ebitda_margin?: PlPeerMetricStats;    // not for a lender or an insurer
    pat_margin: PlPeerMetricStats;
  };
  // Fintech companies only (sector === "Fintech") — null for everyone else.
  // Same shape/degrade-gracefully contract as peer_percentiles above, but
  // sourced from earnings-call-transcript extraction (metric_store ledger),
  // not the pnl_* cascade, so peer coverage depends on whether each peer
  // has itself been analyzed with fintech extraction turned on.
  fintech_peer_percentiles: {
    peer_count: number;
    gtv_growth: PlPeerMetricStats;
    take_rate: PlPeerMetricStats;
  } | null;
  margin_headroom: {
    headroom?: number | null;
    headroom_pct?: number | null;
    classification?: string | null;
    interpretation?: string | null;
  };
  doubling: {
    revenue: PlDoublingResult;
    pat: PlDoublingResult;
    velocity_comparison: "PAT_FASTER" | "PAT_SLOWER" | "ROUGHLY_SAME" | "INSUFFICIENT_DATA";
  };
  earnings_quality: {
    /** the core profit share, 0–1: (operating profit − depreciation − interest) ÷ profit before tax */
    eqi?: number | null;
    label?: string; formula?: string; reason?: string | null;
    confidence?: string;
    core_profit?: number | null; pbt?: number | null; other_income?: number | null;
    sales_share_of_income?: number | null; exceptional_after_tax?: number | null;
    classification?: string | null;
  };
  non_core_income: {
    decomposition?: "not_available";
    reason?: string;
    aggregate_ratios?: { other_income_to_pat_pct: number | null; other_income_to_ebitda_pct: number | null };
  };
  structure: {
    csr: number | null;
    csr_band: string | null;
    standalone_revenue: number | null;
    consolidated_revenue: number | null;
    consolidated_ever_reported: boolean;
    pat_structural_ratio: number | null;
    standalone_pat: number | null;
    consolidated_pat: number | null;
    subsidiary_revenue: number | null;
    subsidiary_revenue_share: number | null;
    segment_names: string[];
    segment_count: number;
    is_conglomerate: boolean;
    sotp_required: boolean;
  };
  diagnostics: {
    operating_leverage?: {
      ebitda_vs_revenue: string; operating_leverage: string;
      pat_vs_ebitda: string; below_ebitda_effect: string;
    };
    margin_cascade_break?: { type: string; severity: string; ebitda_margin: number; pat_margin: number; likely_drivers: string[] } | null;
  };
  diagnostic_flags: string[];
  score: {
    master_pl_score: number | null;
    classification: string | null;
    components: { M1: number | null; M2: number | null; M3: number | null; M4: number | null; M5: number | null };
    weights: { M1: number; M2: number; M3: number; M4: number; M5: number };
    algorithm_version: string;
  };
}

// Quarterly Report Extraction Engine, Tier 1 — separate fetch
// (`/api/quarterly-intelligence/{companyId}`), same compute-on-read pattern
// as PlIntelligence above. Mirrors
// `app/fundamental/calculations/quarterly_intelligence/__init__.py::compute_quarterly_intelligence()`'s
// output shape exactly.
export interface QuarterlyFlag {
  flag: string;
  period: string;
  detail: string;
}

export interface QuarterlyIntelligence {
  period: string | null;
  statement_type: string;
  single_statement_source: boolean;
  financial_company?: boolean;
  quarters_available: number;
  series: Record<string, Record<string, number>>;
  qoq: {
    sales: Record<string, number>;
    net_profit: Record<string, number>;
    operating_profit: Record<string, number>;
    opm_delta_pp: Record<string, number>;
  };
  yoy: {
    sales: Record<string, number>;
    net_profit: Record<string, number>;
    operating_profit: Record<string, number>;
  };
  margin_trend: {
    basis?: string;     // which quarters are compared
    opm_direction: "EXPANSION" | "STABLE" | "COMPRESSION" | "VOLATILE" | "INSUFFICIENT_DATA" | undefined;
    net_margin_direction: "EXPANSION" | "STABLE" | "COMPRESSION" | "VOLATILE" | "INSUFFICIENT_DATA" | undefined;
  };
  flags: QuarterlyFlag[];
  latest_quarter: Record<string, number | null>;
  sector_kpis: QuarterlySectorKpis;
}

// Quarterly Sector KPI Extraction Engine (2026-09-20) — sourced from NSE
// quarterly Investor Presentation filings, not annual reports. Only
// `available: true` for the 5 sectors with a configured quarterly area
// (Automobile, Cement, Metals/Mining, Forest Materials, Chemicals/
// Specialty Chemicals) AND when this company's presentation actually
// resolved to real extractable data — `available: false` is the normal,
// expected case for every other sector, not an error state.
export interface QuarterlySectorKpiMetric {
  metric_key: string;
  label: string;
  unit: string;
  series: Record<string, number>;
  latest_value: number;
  /** Provenance of the latest value (added 2026-09-20) — where it came from. */
  latest_period?: string;
  source?: string | null;
  source_label?: string | null;
  confidence?: "HIGH" | "MEDIUM" | "LOW" | null;
  data_type?: "REPORTED" | "CALCULATED" | null;
  source_document?: string | null;
  source_url?: string | null;
}

export interface QuarterlySectorKpis {
  available: boolean;
  sector_name?: string | null;
  statement_type?: string;
  single_statement_source?: boolean;
  latest_quarter?: string | null;
  metrics?: QuarterlySectorKpiMetric[];
}

// Balance Sheet Analysis Engine — separate fetch (`/api/balance-sheet-intelligence/{companyId}`),
// same pattern as PlIntelligence above. Mirrors
// `app/fundamental/calculations/balance_sheet_intelligence/__init__.py`'s output shape
// exactly (field-for-field, including which sub-objects are just `{}` when
// a company/period has no data, e.g. `working_capital` for a bank).
export interface BsRiskFlag {
  flag_id: string;
  severity: "RED" | "AMBER";
  status: "TRIGGERED" | "NOT_TRIGGERED" | "SOURCE_REQUIRED";
  metric: string;
  threshold: unknown;
  actual: unknown;
  comparison: unknown;
  period: string | null;
  evidence: string[];
  source: string[];
  confidence: "HIGH" | "MEDIUM" | "LOW" | "UNAVAILABLE";
}

export interface BsCoverageMetric {
  status: "AVAILABLE" | "CALCULABLE" | "PARTIAL" | "MISSING_INPUT" | "SOURCE_REQUIRED" | "NOT_APPLICABLE" | "INVALID";
  reason: string | null;
  dependencies: string[];
}

export interface BalanceSheetIntelligence {
  period: string | null;
  statement_type: string;
  single_statement_source: boolean;
  filed_basis?: string;
  // a group whose lending arm's borrowings sit in its accounts (TVS Motor, L&T)
  finance_arm?: { sentence: string } | null;
  balance_sheet_integrity: {
    status: "VALID" | "BALANCE_SHEET_INTEGRITY_ERROR" | "MISSING_DATA";
    total_assets?: number | null;
    total_liabilities_equity?: number | null;
    difference?: number | null;
    difference_pct?: number | null;
  };
  assets: Record<string, number | null>;
  liabilities: Record<string, number | null>;
  equity: { equity_capital: number | null; reserves: number | null; total_equity: number | null };
  derived_metrics: {
    roce_source?: string | null;       // set when ROCE is Screener's own published figure
    roce_own_method?: number | null;   // this engine's Total Assets − Current Liabilities figure, kept for the DuPont split
    total_equity?: number | null;
    external_liabilities?: number | null;
    debt_to_equity: number | null;
    liabilities_to_equity: number | null;
    debt_to_assets?: number | null;
    debt_to_capital?: number | null;
    net_debt: number | null;
    net_debt_source?: string;
    borrowings_split?: { short: number; long: number } | null;
    net_debt_parts?: { net_debt: number; borrowings: number; leases: number | null; cash: number; current_investments: number | null } | null;
    net_debt_to_ebitda: number | null;
    net_cash_position?: boolean;
    capital_employed?: number | null;
    capital_employed_methodology?: string;
    capital_employed_source?: string;
    roce: number | null;
    ebit_margin?: number | null;
    capital_employed_turnover?: number | null;
    roce_bridge?: RoceBridge | null;
  };
  house: {
    sources: { label: string; value: number; note?: string }[];
    applications: { label: string; value: number; source?: string }[];
    sources_total: number;
    applications_total: number;
    cash_source: string;
  };
  common_size: Record<string, number>;
  working_capital: {
    methodology?: string;
    latest_period?: string | null;
    dso_series?: Record<string, number | null>;
    dio_series?: Record<string, number | null>;
    dpo_series?: Record<string, number | null>;
    ccc_series?: Record<string, number | null>;
    current_ratio_series?: Record<string, number | null>;
    quick_ratio_series?: Record<string, number | null>;
    cash_ratio_series?: Record<string, number | null>;
    latest_cross_check?: Record<string, { yfinance: number | null; screener_latest: number | null; divergence_pct: number | null }>;
    single_period_fallback?: Record<string, boolean>;
    ccc_latest?: number | null;
    ccc_payables_basis?: "screener" | "filed_payables" | "excludes_payables" | null;
    dpo_source_latest?: string | null;
    current_ratio_latest?: number | null;
    quick_ratio_latest?: number | null;
    cash_ratio_latest?: number | null;
    measures?: WorkingCapitalMeasures | null;
    amounts?: { gross_working_capital: number | null; net_working_capital: number | null; working_capital_pct_revenue: number | null };
  };
  archetype: {
    classification: "STRONG" | "WEAK" | "MIDDLE" | "TRANSFORMING" | "NOT_APPLICABLE";
    evidence: string[];
    ruleset_version?: string;
    confidence: string;
  };
  risk_flags: BsRiskFlag[];
  historical_trends: Record<string, Record<string, {
    absolute_change: number | null; pct_change: number | null; cagr: number | null;
    average: number | null; median: number | null; peak: number | null; trough: number | null;
    periods_available: number;
  }>>;
  coverage: {
    metrics: Record<string, BsCoverageMetric>;
    summary: Record<string, number>;
    coverage_pct: number;
    total_metrics: number;
    available_metrics?: number;
    not_read_for_anyone?: string[];
  };
  financial_institution_summary: {
    deposits: number | null; borrowings: number | null; investments: number | null;
    total_assets: number | null; note: string;
  } | null;
}

// Cash Flow Analysis Engine — separate fetch (`/api/cash-flow-intelligence/{companyId}`),
// same pattern as BalanceSheetIntelligence above. Mirrors
// `app/fundamental/calculations/cash_flow_intelligence/__init__.py`'s output shape
// exactly. Primary-sourced from Screener.in's undocumented "schedules" API.
export interface CfRiskFlag {
  flag_id: string;
  severity: "RED" | "AMBER" | "WATCH";
  status: "TRIGGERED" | "NOT_TRIGGERED";
  metric: string;
  actual: unknown;
  threshold: unknown;
  period: string | null;
  persistence: number;
  evidence: string[];
  source: string[];
  confidence: "HIGH" | "MEDIUM" | "LOW" | "UNAVAILABLE";
}

export interface CfForensicPattern {
  pattern_id: string;
  status: "TRIGGERED" | "NOT_TRIGGERED" | "OBSERVED" | "NOT_OBSERVED";
  evidence: string[];
}

export interface CfCoverageMetric {
  status: "AVAILABLE" | "CALCULABLE" | "PARTIAL" | "MISSING_INPUT" | "SOURCE_REQUIRED" | "NOT_APPLICABLE" | "INVALID";
  reason: string | null;
  dependencies: string[];
}

export interface CashFlowIntelligence {
  period: string | null;
  statement_type: string;
  single_statement_source: boolean;
  filed_basis?: string;
  // Lenders and insurers: why the readings below are left out. Conversion, free cash flow, patterns and flags are then empty.
  not_applicable?: string;
  reconciliation: {
    cfo_bridge: {
      operating_profit: number | null; receivables_change: number | null; inventory_change: number | null;
      payables_change: number | null; loans_advances_change: number | null; other_wc_change: number | null;
      working_capital_change: number | null; taxes_paid: number | null; exceptional_items: number | null;
      computed_cfo: number | null;
    };
    cfo_bridge_check: { status: "VALID" | "DIVERGENT" | "MISSING_DATA"; difference: number | null; difference_pct: number | null };
    cash_bridge: {
      opening_cash: number | null; cfo: number | null; cfi: number | null; cff: number | null;
      other_adjustment: number | null; closing_cash: number | null;
      status: "VALID" | "OTHER_BANK_BALANCES" | "CASH_FLOW_RECONCILIATION_ERROR" | "MISSING_DATA"; difference_pct: number | null;
    };
  };
  working_capital_impact: {
    receivables?: number | null; inventory?: number | null; payables?: number | null;
    other_wc?: number | null; net_wc_impact?: number | null;
    receivables_cash_drag?: { status: string; triggered: boolean; flag_id: string | null };
    inventory_cash_drag?: { status: string; triggered: boolean; flag_id: string | null };
    payables_cash_support?: { status: string; interpretation: string | null };
  };
  investing: {
    breakdown: Record<string, number | null>;
    asset_sale_dependency?: { status: string; triggered: boolean; flag_id: string | null };
    unallocated_capital_drag?: { status: string; triggered: boolean; flag_id: string | null; ratio_pct?: number };
  };
  financing: {
    breakdown: Record<string, number | null>;
    debt_financing: { status: string; classification: "NET_BORROWING" | "NET_DELEVERAGING" | "NEUTRAL" | null; net_debt_cash_flow?: number | null };
    dividend_analysis: { status: string; dividends_paid?: number | null; dividend_to_cfo_pct?: number | null; dividend_to_fcf_pct?: number | null };
    buyback_analysis: { status: string; buyback_proxy_value?: number | null; confidence?: string };
  };
  free_cash_flow: {
    reconciliation?: FcfRecord;
    ratios?: Record<"fcf_to_pat" | "cfo_to_pat", CashRatio>;
    quality?: { classification: string; periods_available: number; positive_periods?: number; negative_periods?: number };
    yfinance_cross_check?: { screener: number | null; yfinance: number | null; divergence_pct: number | null };
  };
  conversion: {
    latest: { status: string; ratio_pct: number | null; band: string | null };
    prior_ratio_pct?: number | null;
    other_dues?: { amount: number; share_of_cfo_pct: number } | null;
    trend: string;
    cumulative_3y?: { status: string; periods_used?: number; cumulative_cfo_to_operating_profit_pct?: number | null; cumulative_cfo_to_pat_pct?: number | null };
  };
  volatility: {
    classification: "STABLE_CFO" | "DECLINING_CFO" | "VOLATILE_CFO" | "NEGATIVE_CFO_PATTERN" | "INSUFFICIENT_DATA" | "NOT_APPLICABLE";
    periods_available?: number;
    coefficient_of_variation?: number | null;
  };
  forensic_patterns: CfForensicPattern[];
  archetype: {
    classification: "CASH_COMPOUNDER" | "CASH_HARVEST" | "GROWTH_REINVESTMENT" | "ASSET_LIQUIDATION_SUPPORTED"
      | "WORKING_CAPITAL_TRAP" | "DEBT_FUNDED_BUSINESS" | "MIXED" | "NOT_APPLICABLE";
    evidence: string[];
    ruleset_version?: string;
    confidence: string;
  };
  risk_flags: CfRiskFlag[];
  historical_trends: Record<string, Record<string, {
    absolute_change: number | null; pct_change: number | null; cagr: number | null;
    average: number | null; median: number | null; peak: number | null; trough: number | null;
    periods_available: number;
  }>>;
  coverage: {
    metrics: Record<string, CfCoverageMetric>;
    summary: Record<string, number>;
    coverage_pct: number;
    total_metrics: number;
    available_metrics?: number;
    not_read_for_anyone?: string[];
  };
}

// ── Bank ROE → P/B simulator (mentor's IDFC FIRST ROE simulator, ported) ──
export interface BankRoeSimParams { roe: number; yrs: number; g: number; pay: number; pb: number; disc: number }
export interface BankRoeYearRow {
  year: number; roe: number; pb: number; pat: number; raise: number; shares: number;
  bvps: number; eps: number; price: number; multiple: number; total_return_multiple: number; cagr: number;
}
export interface BankRoeSimulation {
  params: BankRoeSimParams; rows: BankRoeYearRow[]; raised: number; dilution: number; end_shares: number;
  verdict: string; self_funded_growth: number; growth_gap: number; crossover_roe: number | null;
  attribution: { book_value_compounding: number; multiple_rerating: number; total: number };
  key?: string; name?: string;
}
export interface BankRoeChecklistItem {
  key: string; title: string; why: string; value: number | null; unit: string | null;
  series?: { period: string; annualised_roe: number }[] | null;
}
export interface BankRoeAnalysis {
  available: boolean; reason?: string; sector_name?: string;
  start?: {
    price: number; bvps: number; shares_cr: number; equity_cr: number; pb: number; run_rate_roe: number;
    run_rate_source: string; ttm_pat_cr: number | null; ttm_pe: number | null; payout_pct: number;
    market_cap_cr: number; balance_sheet_growth_pct: number | null; eps_ttm: number | null;
  };
  sustainability?: { self_funded_growth: number; balance_sheet_growth: number | null; gap: number | null; crossover_roe: number | null };
  dupont?: { fy: string; roe: number; roa: number; leverage: number; equity_growth: number | null }[];
  valuation_check?: { coe: number; long_run_growth: number; justified_pb_at_run_rate: number | null; market_implied_roe: number | null; pb_anchor_for_run_rate_roe: number };
  share_history?: { fy: string; shares_cr: number; yoy_pct: number | null }[];
  pb_anchors?: { roe: number; pb: number }[];
  presets?: BankRoeSimulation[];
  default_preset?: string;
  checklist?: BankRoeChecklistItem[];
  insights?: string[];
  disclaimer?: string;
}

/** Free cash flow as Screener reports it, and the plain "less fixed assets bought", kept apart (backend cash_flow_intelligence/fcf.py). ₹ Cr. */
export interface FcfRecord {
  reported_fcf: number | null; computed_fcf: number | null; divergence_pct: number | null; divergent: boolean;
  definition?: string; simple_definition?: string; source?: string; cfo?: number | null; assets_bought?: number | null; assets_sold?: number | null;
  rebuilt_fcf?: number | null; difference?: number | null; rounding?: number | null;
  status?: "RECONCILED" | "DIFFERENT" | "NOT_CHECKED" | "NOT_REPORTED"; period?: string | null; basis?: string | null;
}
export interface CashRatio { name: string; value_pct: number | null; numerator: number | null; denominator: number | null; formula: string; period: string | null; reason: string | null }

/** Screener's ROCE beside "EBIT margin × capital turnover" (backend roce.py::roce_bridge). ₹ Cr and %. */
export interface RoceBridge {
  published: number; split: number; gap: number; status: "REPRODUCED" | "NOT_REPRODUCED" | "NOT_CHECKED"; rebuilt: number | null;
  period: string | null; split_sheet: string | null; profit: number | null; average_capital: number | null; split_profit: number; split_capital: number;
  published_formula: string; split_formula: string;
}

export interface CoverageCounts { coverage_pct: number; total_metrics: number; available_metrics?: number; not_read_for_anyone?: string[]; total_metrics_tracked?: number }

// Working capital days beside the cash conversion cycle, with what each counts (backend working_capital.py::compare_measures). ₹ Cr.
export interface WorkingCapitalMeasures {
  working_capital_days: number | null; cash_conversion_cycle: number | null;
  receivable_days: number | null; inventory_days: number | null; payable_days: number | null;
  adds_up: boolean; trade_amount: number | null; trade_days_of_sales?: number | null; whole_amount: number | null; other_amount: number | null; sales: number | null;
  other?: Record<string, number | null>; period?: string | null; payables_from?: string | null;
  reading?: { funded_by_others: boolean; gap_days: number; borrowed_from: string | null } | null;
}
