export interface Stock {
  id: string;
  symbol: string;
  exchange: string;
  company_name: string;
  sector: string | null;
  industry: string | null;
  market_cap: number | null;
  market_cap_category: string | null;
  isin: string | null;
}

export interface TaxonomyCombination {
  macro_sector: string;
  sector: string;
  industry: string;
  basic_industry: string;
}

export interface ScreenedStock {
  symbol: string;
  company_name: string;
  market_cap_cr: number | null;
  macro_sector: string;
  sector: string;
  industry: string;
  basic_industry: string;
  stock_id: string | null;
  exchange: string | null;
  analyzable: boolean;
}

export interface ScreeningResult {
  stocks: ScreenedStock[];
  count: number;
  descriptions: Record<string, string | null>;
}

export interface AnalysisStage {
  stage_name: string;
  status: "PENDING" | "RUNNING" | "COMPLETED" | "FAILED" | "SKIPPED";
  progress: number;
  message: string | null;
  error: string | null;
}

export interface AnalysisStatus {
  analysis_id: string;
  company: {
    company_name: string;
    symbol: string;
    exchange: string;
    macro_sector: string | null;
    sector: string | null;
    industry: string | null;
    basic_industry: string | null;
  } | null;
  status: "QUEUED" | "RUNNING" | "COMPLETED" | "FAILED" | "CANCELLED";
  current_stage: string | null;
  overall_progress: number;
  stage_progress: number;
  overall_score: number | null;
  confidence_score: number | null;
  ai_rating: string | null;
  stages: AnalysisStage[];
  error_message: string | null;
  completed_at: string | null;
  report_available: boolean;
}
