import { BASE, req } from "./client";

export const analysesApi = {
  getSectors: () => req<{ sectors: string[] }>("/stocks/sectors"),
  getSectorCounts: () =>
    req<import("../types").SectorCountsResponse>("/stocks/sector-counts"),
  getStocks: (sector?: string, limit = 200) => {
    const params = new URLSearchParams();
    if (sector) params.set("sector", sector);
    params.set("limit", String(limit));
    return req<{ stocks: import("../types").Stock[]; count: number }>(`/stocks?${params.toString()}`);
  },
  startAnalysis: (stockId: string) =>
    req<{ analysis_id: string; status: string }>("/fundamental/analyses", {
      method: "POST",
      body: JSON.stringify({ stock_id: stockId }),
    }),
  activeAnalyses: () => req<{ analyses: { analysis_id: string; company_name: string; symbol: string; status: string;
    current_stage: string | null; overall_progress: number }[] }>("/fundamental/analyses/active"),
  getAnalysisStatus: (id: string) =>
    req<import("../types").AnalysisStatus>(`/fundamental/analyses/${id}/status`),
  getAnalysis: (id: string) =>
    req<import("../types").FullAnalysis>(`/fundamental/analyses/${id}`),
  getAnalyses: () =>
    req<{ analyses: import("../types").FullAnalysis[] }>("/fundamental/analyses"),
  generateReport: (id: string) =>
    req<{ report_path: string }>(`/fundamental/analyses/${id}/generate-report`, { method: "POST" }),
  getReportUrl: (id: string) => `${BASE}/fundamental/analyses/${id}/report`,
  getHtmlReportUrl: (id: string) => `${BASE}/fundamental/analyses/${id}/report?format=html`,
  getScreeningTaxonomy: () =>
    req<{ combinations: import("../types").TaxonomyCombination[] }>("/screening/taxonomy"),
  screenStocks: (filters: {
    macro_sector?: string;
    sector?: string;
    industry?: string;
    basic_industry?: string;
  }) => {
    const params = new URLSearchParams();
    for (const [k, v] of Object.entries(filters)) {
      if (v) params.set(k, v);
    }
    const qs = params.toString();
    return req<import("../types").ScreeningResult>(`/screening/stocks${qs ? `?${qs}` : ""}`);
  },
  getAnalystConsensus: (companyId: string) =>
    req<import("../types").AnalystConsensusResponse>(`/analyst-consensus/${companyId}`),
};
