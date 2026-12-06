export type ScoreKey = "overall" | "growth" | "profitability" | "cash_flow" | "balance_sheet" | "efficiency" | "valuation";
// Quick Screener only (fa_quick_scores columns) — the two components
// blended into `growth` (backend scoring.py's `_growth_score()`). Always
// present in the API response (null on a full-pipeline row, which has no
// equivalent columns yet — see company_scores.py's `_row_dict()`).
export type QuickGrowthKey = "growth_annual" | "growth_quarterly";
export interface CompanyScoreRow extends Record<ScoreKey, number | null>, Record<QuickGrowthKey, number | null> {
  stock_id: string;
  symbol: string;
  company_name: string;
  sector: string | null;
  macro_sector: string | null;
  market_cap: number | null;
  overall_rating: string | null;
  valuation_view: string | null;
  red_flags: string[];
  analysis_id: string | null;
  sector_framework?: string | null;
  latest_fy?: string | null;
  // Set only for a mainboard (EQ/BE) NSE listing promoted from the IPO
  // tracker (backend app/ingestion/nse_ipo_client.py) — null for every
  // stock added before that feature, or never an IPO issue at all.
  ipo_listing_date: string | null;
  scored_at: string | null;
  latest_quarter_end: string | null;
}
export interface CompanyScoresResponse {
  total: number;
  limit: number;
  offset: number;
  results: CompanyScoreRow[];
}
