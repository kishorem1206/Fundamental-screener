// Editorial report summary cards (backend app/reporting/research_context.py, GET /api/bie/{symbol}/research-context)
export interface ResearchContext {
  stock_id: string; symbol: string;
  deep: null | {
    deep_report: boolean; deep_report_generated?: string; valuation_skipped?: string;
    valuation?: { price: number; price_date: string; is_lender?: boolean; weights?: Record<string, number> | null;
      left_out?: Record<string, number>;    // methods that gave a value of nothing or less, kept out of the blend
      base: { dcf: number | null; sotp: number | null; relative: number | null; average: number | null; gap: number | null };
      range: Record<string, number | null>; assumptions: { key: string; for: string; value: number; unit: string | null; why: string | null }[];
      peer_multiple?: { multiple: number | null; used: { symbol: string; name: string; pe: number; segment?: string | null; source?: string | null }[]; left_out: { symbol: string; name: string; why: string }[]; chosen?: string | null; period?: string | null } | null };
    segments?: { name: string; revenue: number | null; result: number | null; margin: number | null; revenue_share: number | null; result_share: number | null;
      assets: number | null; growth?: number | null }[];
    segments_period?: string | null;
    deep_report_status?: string | null;
    risks?: { kind: string; severity: string; text: string }[];
    triggers?: { bullish?: string[]; bearish?: string[]; watch?: string[] } | null;
  };
  goodwill: { period: string; goodwill_cr: number; intangibles_cr: number; pct_of_equity: number | null; goodwill_pct_of_assets: number | null }[] | null;
  deals: { date: string; kind: string; text: string }[] | null;
  ownership: null | { quarters: { period: string; at_listing?: boolean; between_quarters?: boolean; promoter: number | null; fii: number | null; dii: number | null; public: number | null }[];
    one_year_change: Record<string, number | string> | null; pledge: { period: string; pct: number | null } | null };
  index_pe: null | { index: string; pe: number; as_of: string; percentile: number; window_from: string; median: number };
  macro?: null | { sector: string | null; why: string;
    series: { id: string; label: string; unit: string; source: string; value: number; date: string; year_ago: number | null; year_ago_date: string | null }[];
    fpi_flow: null | { sector: string; period_end: string; fortnights: number; latest_net_cr: number; net_cr: number; held_cr: number | null; net_pct_of_holding: number | null; rank: number; of: number } };
  results?: null | { last: { date: string; purpose: string } | null; next: { date: string; purpose: string } | null; next_quarter_end: string; due_by: string };
  technical: null | {
    withheld?: string;   // why no reading is given (the first day of a split or bonus)
    combined?: { combined: number | null; technical: number | null; relative_strength: number | null; research_class: string | null; risk_reward: number | null } | null;
    stages?: { reason?: string | null; stage: number | null; sub_stage: string | null; weeks_in_stage: number | null; confidence: number | null; near_breakout: boolean | null; high_distance_pct: number | null; as_of: string | null } | null;
    trendlines?: { timeframe: string; status: string; resistance: number | null; distance_pct: number | null; touches: number | null; quality: number | null }[];
    technical?: { as_of: string; close: number; rsi?: { value: number; signal: string }; macd?: { signal: string; histogram: number };
      bollinger?: { signal: string; percent_b: number }; volume_as_of?: string; volume_strength?: { signal: string; volume_ratio: number } } | null;
  };
  market: null | { index_name: string | null; quadrant: string | null; opportunity: string | null; price_state: string | null; rank: number | null };
  relative: null | { withheld?: string; as_of: string; close: number; sma50: number | null; sma200: number | null; benchmarks: string[];
    rows: ({ months: number; stock: number | null } & Record<string, number | null>)[];
    beta?: { beta: number; correlation: number; sessions: number; from: string; to: string; index: string } | null };
  lender?: boolean;
  governance?: null | {
    board: null | { period: string; feed: string; source_url: string; quarter?: string | null;
      directors: { name: string; positions: string[]; appointed: string | null; tenure_months: string | null; status: string | null; left?: string | null }[];
      unnamed_departures?: string[];
      secretary: { name: string | null; designation: string | null } | null };
    changes: { date: string; kind: string; text: string; url: string | null }[] | null;
    events: { date: string; kind: string; severity: string | null; text: string; source: string }[];
  };
  value_chain?: null | { period: string | null; source: string; described?: boolean;
    sells: { activities: { name: string; share: number }[]; products: { name: string; share: number }[] };
    customers: { text: string | null; states: number | null; countries: number | null; exports_pct: number | null };
    selling: { dealer_sales_pct: number | null; dealers: number | null; top10_dealers_pct: number | null; related_sales_pct: number | null };
    buying: { trading_house_pct: number | null; trading_houses: number | null; top10_trading_pct: number | null; related_purchases_pct: number | null };
    footprint: Record<string, number | null>;
    group: Record<string, { count: number; names: string[] }> };
  /** exports, customers, spares, the quarter's margin and contingent liabilities, as the company prints them (backend bie/stated_figures.py) */
  stated?: null | {
    rows: { key: string; label: string; unit: string | null; year: StatedValue | null; latest: StatedValue | null }[];
    no_large_customer: { words: string; source: string } | null;
    contingent: { as_of: string | null; group_accounts: boolean; page: number | null; rows: { label: string; now: number; before: number | null }[] } | null };
  industry?: null | {
    framework: { formula: string; for: string; drivers: { name: string; affects: string }[] };
    volumes: null | { sector: string; period: string; months: string[]; trend: { heading: string; unit: string | null; values: (number | null)[] }[];
      rows: { measure: string; label: string; value: number; unit: string | null; change: number | null; share: number | null; own: boolean }[] };
    output: null | { group: string | null; years: { label: string; index: number | null; growth: number | null }[];
      core: { name: string; annual: { label: string; growth: number } | null; ytd: { label: string; growth: number } | null }[] };
    company_measures: { label: string; unit: string | null; period: string; value: number | null; year_ago: number | null; source: string }[];
    management_says: { topic: string; text: string; source: string }[];
  };
  growth_mix?: null | { year: string; previous: string; revenue_cr: number; previous_cr: number; growth_pct: number; acquired_cr: number;
    acquired_pct: number; organic_pct: number; goodwill_change_cr: number | null; signal: string | null; unpriced_deals: number; method: string;
    deals: { date: string; what: string; turnover_cr: number | null; turnover_fy: number | null; quote: string | null }[] };
  cycle?: null | { years: number; from: number; to: number; slope: number | null; correlation: number | null; label: string; method: string };
  fair_values?: null | { price: number | null; methods: { method: string; value: number | null; basis: string; note: string | null;
    upside_pct?: number | null; margin_of_safety_pct?: number | null; price_above_value_pct?: number | null }[] };
  trend_table?: null | { rows: { timeframe: string; averages: string; state: string | null; close?: number; fast?: number; slow?: number; fast_rising?: boolean; bars?: number; needs?: number; why?: string | null }[];
    screens: { screen: string; reading: number | string; detail: string | null }[] };
}

export interface StatedValue {
  value: number; period: string | null; about: boolean; source: string; words: string | null; year_before?: number | null; company_alone?: boolean;
}
