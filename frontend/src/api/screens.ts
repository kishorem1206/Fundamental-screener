import { BASE, req } from "./client";

export const screensApi = {
  stageOverview: () => req<import("../pages/stage-screener/StageScreener").StageOverview>("/stages/overview"),
  stageScores: (params: Record<string, string>) =>
    req<{ total: number; results: import("../pages/stage-screener/StageScreener").StageRow[] }>(`/stages/scores?${new URLSearchParams(params)}`),
  stageStock: (stockId: string) => req<import("../pages/stage-screener/StageDetail").StageStock>(`/stages/stock?${new URLSearchParams({ stock_id: stockId })}`),
  stageWatch: (stockId: string, on: boolean) =>
    req<{ watched: boolean }>(`/stages/watchlist?${new URLSearchParams({ stock_id: stockId, on: String(on) })}`, { method: "PUT" }),
  stageThresholds: () => req<{ recalculating: boolean; thresholds: import("../pages/stage-screener/StageScreener").StageThreshold[] }>("/stages/thresholds"),
  saveStageThresholds: (changes: Record<string, number>) =>
    req<Record<string, number>>("/stages/thresholds", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(changes) }),
  recalculateStages: () => req<{ started: boolean }>("/stages/recalculate", { method: "POST" }),
  stageExportUrl: (params: Record<string, string>, format: "csv" | "xlsx") => `${BASE}/stages/export?${new URLSearchParams({ ...params, format })}`,
  convergenceSettings: () => req<{ version: string; recalculating: boolean; settings: { key: string; value: number; default: number; min: number; max: number; group: string; label: string }[] }>("/framework/convergence/settings"),
  saveConvergenceSettings: (changes: Record<string, number>) =>
    req<Record<string, number>>("/framework/convergence/settings", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(changes) }),
  recalculateConvergence: () => req<{ started: boolean }>("/framework/convergence/recalculate", { method: "POST" }),
  frameworkExportUrl: (params: Record<string, string>, format: "csv" | "xlsx") => `${BASE}/framework/export?${new URLSearchParams({ ...params, format })}`,
  companyKpis: (symbol: string) => req<import("../shared/components/CompanyKpis").CompanyKpiData>(`/company-kpis/${encodeURIComponent(symbol)}`),
  readCompanyKpis: (symbol: string) => req<{ started: boolean }>(`/company-kpis/${encodeURIComponent(symbol)}/read`, { method: "POST" }),
  trendlineOverview: (params: Record<string, string>) => req<import("../pages/trendlines/TrendlinePage").TrendlineOverview>(`/trendlines/overview?${new URLSearchParams(params)}`),
  trendlineScores: (params: Record<string, string>) => req<{ total: number; results: import("../pages/trendlines/TrendlinePage").TrendlineRow[] }>(`/trendlines/scores?${new URLSearchParams(params)}`),
  trendlineStock: (stockId: string, timeframe: string) => req<import("../pages/trendlines/TrendlineChart").TrendlineStock>(`/trendlines/stock?${new URLSearchParams({ stock_id: stockId, timeframe })}`),
  trendlineEvidence: (timeframe: string, nifty: boolean) => req<import("../pages/trendlines/TrendlineEvidence").TrendlineEvidenceData>(`/trendlines/evidence?${new URLSearchParams({ timeframe, nifty_500: String(nifty) })}`),
  trendlineSettings: () => req<{ recalculating: boolean; settings: import("../shared/components/SettingsPanel").Setting[] }>("/trendlines/settings"),
  saveTrendlineSettings: (changes: Record<string, number>) => req<Record<string, number>>("/trendlines/settings", { method: "PUT", body: JSON.stringify(changes) }),
  rescanTrendlines: () => req<{ started: boolean }>("/trendlines/recalculate", { method: "POST" }),
  trendlineExportUrl: (params: Record<string, string>) => `${BASE}/trendlines/export?${new URLSearchParams(params)}`,
  saveTrendlineManual: (line: { stock_id: string; timeframe: string; start_date: string; start_price: number; end_date: string; end_price: number }) => req<{ saved: boolean }>("/trendlines/manual", { method: "PUT", body: JSON.stringify(line) }),
  deleteTrendlineManual: (stockId: string, timeframe: string) => req<{ deleted: boolean }>(`/trendlines/manual?${new URLSearchParams({ stock_id: stockId, timeframe })}`, { method: "DELETE" }),
  canslimScores: (params: Record<string, string>) =>
    req<import("../pages/canslim/CanslimPage").CanslimResponse>(`/canslim/scores?${new URLSearchParams(params)}`),
  getFrameworkStock: (symbol: string) =>
    req<import("../pages/combined-score/types").FrameworkStockDetail>(`/framework/${encodeURIComponent(symbol)}`),
  explainFramework: (symbol: string) =>
    req<{ summary: string; major_risks?: string[]; what_would_change_it?: string | null; author: string }>(`/framework/${encodeURIComponent(symbol)}/explain`, { method: "POST" }),
  getFrameworkScores: (params: Record<string, string>) =>
    req<import("../pages/combined-score/types").FrameworkScoresResponse>(`/framework/scores?${new URLSearchParams(params).toString()}`),
  getQuickScores: (params: Record<string, string>) =>
    req<import("../types").CompanyScoresResponse>(`/quick-scores?${new URLSearchParams(params).toString()}`),};
