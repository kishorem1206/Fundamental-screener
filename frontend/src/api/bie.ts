import { req } from "./client";

export const bieApi = {
  bieSummary: (symbol: string) =>
    req<import("../pages/full-analysis/tabs/DeepReportSection").DeepReportSummary>(`/bie/${encodeURIComponent(symbol)}/summary`),
  // readOnly (the chart's Research panel): never starts a deep-report build just by being opened
  researchContext: (symbol: string, readOnly = false) =>
    req<import("../types").ResearchContext>(`/bie/${encodeURIComponent(symbol)}/research-context${readOnly ? "?start=false" : ""}`),
  bieStatus: (symbol: string) =>
    req<import("../shared/components/DeepReportButton").DeepReportStatus>(`/bie/${encodeURIComponent(symbol)}/status`),
  bieBuild: (symbol: string) =>
    req<{ status: string }>(`/bie/${encodeURIComponent(symbol)}/build`, { method: "POST" }),
  bieReports: () =>
    req<{ reports: { symbol: string; company_name: string; basic_industry: string | null; built_at: string }[]; building: string[] }>("/bie/reports"),
  bieAssumptions: (symbol: string, scenario: string) =>
    req<import("../pages/assumptions/AssumptionCenter").ControlCentre>(`/bie/${encodeURIComponent(symbol)}/assumptions?scenario=${scenario}`),
  bieSetOverride: (symbol: string, body: Record<string, unknown>) =>
    req<{ id: string }>(`/bie/${encodeURIComponent(symbol)}/overrides`, { method: "POST", body: JSON.stringify(body) }),
  bieResetOverride: (symbol: string, id: string) =>
    req<{ reset: string }>(`/bie/${encodeURIComponent(symbol)}/overrides/${id}`, { method: "DELETE" }),
  bieOverrideHistory: (symbol: string) =>
    req<{ history: import("../pages/assumptions/AssumptionCenter").HistoryRow[] }>(`/bie/${encodeURIComponent(symbol)}/overrides/history`),
  bieRanking: (symbol: string) =>
    req<{ ranking: import("../pages/assumptions/AssumptionCenter").RankRow[] }>(`/bie/${encodeURIComponent(symbol)}/assumption-ranking`),
  bieWhatIf: (symbol: string, params: Record<string, string>) =>
    req<{ results: (import("../pages/assumptions/AssumptionCenter").Lenses & { value: number })[] }>(`/bie/${encodeURIComponent(symbol)}/what-if?${new URLSearchParams(params).toString()}`),
};
