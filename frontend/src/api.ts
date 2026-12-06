const BASE = "/api";

/** One source of a person's holdings, as the backend may show it: never a secret, only its last characters. */
export type BrokerConnection = {
  kind: string; saved: boolean; saved_at?: string; last_import_at?: string | null; last_import?: Record<string, unknown> | null; last_error?: string | null;
  api_key?: string | null; secret_saved?: boolean; session_live?: boolean; session_ends_at?: string | null; account_id?: string | null;
  account_name?: string | null; connected_at?: string | null; url?: string | null; tab?: string | null; token?: string | null; connected?: boolean;
};
export type Connections = { connections: BrokerConnection[]; kite_redirect_url: string; brokers: Record<string, { label: string; help: string }> };
export type TradebookSummary = { trades: number; symbols: number; first: string | null; last: string | null; by_source: Record<string, number> };

async function req<T>(path: string, options?: RequestInit): Promise<T> {
  // Standalone export build: every GET the dashboard needs was pre-fetched
  // and embedded by html_export_service.py, keyed by this exact path string.
  // No section component needs to know this — same call, same path, either
  // build. See frontend/src/vite-env.d.ts + main.tsx.
  const bundle = window.__EXPORT_BUNDLE__;
  if (bundle) {
    if (path in bundle) return bundle[path] as T;
    throw new Error(`No embedded data for ${path} in this exported report`);
  }
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ message: res.statusText }));
    throw new Error(err.message || err.detail || "Request failed");
  }
  return res.json() as Promise<T>;
}

export const api = {
  marketOverview: (benchmark: string) => req<import("./pages/markets/structure/MarketStructurePage").MarketOverview>(`/market/overview?${new URLSearchParams({ benchmark })}`),
  marketRotation: (benchmark: string, timeframe: string, period: string) => req<import("./pages/markets/structure/MarketStructurePage").MarketRotation>(`/market/rotation?${new URLSearchParams({ benchmark, timeframe, period })}`),
  marketBreadth: (universes: string, days: number) => req<Record<string, import("./pages/markets/structure/MarketStructurePage").BreadthDay[]>>(`/market/breadth?${new URLSearchParams({ universes, days: String(days) })}`),
  marketIndex: (name: string, benchmark: string) => req<import("./pages/markets/structure/MarketIndexDetail").MarketIndexPage>(`/market/index?${new URLSearchParams({ name, benchmark })}`),
  marketHistory: (benchmark: string) => req<import("./pages/markets/structure/MarketStructurePage").MarketHistory>(`/market/history?${new URLSearchParams({ benchmark })}`),
  marketResearch: (preset: string) => req<{ total: number; results: import("./pages/markets/structure/MarketStructurePage").ResearchRow[] }>(`/market/research?${new URLSearchParams({ preset })}`),
  marketUniverse: () => req<{ index_name: string; label: string; group: string; enabled: boolean }[]>("/market/universe"),
  saveMarketUniverse: (index_name: string, enabled: boolean) => req<{ saved: boolean }>("/market/universe", { method: "PUT", body: JSON.stringify({ index_name, enabled }) }),
  marketSettings: () => req<{ recalculating: boolean; settings: import("./shared/components/SettingsPanel").Setting[] }>("/market/settings"),
  saveMarketSettings: (changes: Record<string, number>) => req<Record<string, number>>("/market/settings", { method: "PUT", body: JSON.stringify(changes) }),
  rebuildMarket: () => req<{ started: boolean }>("/market/recalculate", { method: "POST" }),
  transcribeAudio: async (audio: Blob) => {
    const form = new FormData();
    form.append("audio", audio, audio.type.includes("mp4") ? "speech.m4a" : "speech.webm");
    const res = await fetch(`${BASE}/voice/transcribe`, { method: "POST", body: form });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(err.detail || "Could not read that recording");
    }
    return res.json() as Promise<{ text: string }>;
  },
  bieSummary: (symbol: string) =>
    req<import("./pages/full-analysis/tabs/DeepReportSection").DeepReportSummary>(`/bie/${encodeURIComponent(symbol)}/summary`),
  researchContext: (symbol: string) =>
    req<import("./types").ResearchContext>(`/bie/${encodeURIComponent(symbol)}/research-context`),
  bieStatus: (symbol: string) =>
    req<import("./shared/components/DeepReportButton").DeepReportStatus>(`/bie/${encodeURIComponent(symbol)}/status`),
  bieBuild: (symbol: string) =>
    req<{ status: string }>(`/bie/${encodeURIComponent(symbol)}/build`, { method: "POST" }),
  bieReports: () =>
    req<{ reports: { symbol: string; company_name: string; basic_industry: string | null; built_at: string }[]; building: string[] }>("/bie/reports"),
  bieAssumptions: (symbol: string, scenario: string) =>
    req<import("./pages/assumptions/AssumptionCenter").ControlCentre>(`/bie/${encodeURIComponent(symbol)}/assumptions?scenario=${scenario}`),
  bieSetOverride: (symbol: string, body: Record<string, unknown>) =>
    req<{ id: string }>(`/bie/${encodeURIComponent(symbol)}/overrides`, { method: "POST", body: JSON.stringify(body) }),
  bieResetOverride: (symbol: string, id: string) =>
    req<{ reset: string }>(`/bie/${encodeURIComponent(symbol)}/overrides/${id}`, { method: "DELETE" }),
  bieOverrideHistory: (symbol: string) =>
    req<{ history: import("./pages/assumptions/AssumptionCenter").HistoryRow[] }>(`/bie/${encodeURIComponent(symbol)}/overrides/history`),
  bieRanking: (symbol: string) =>
    req<{ ranking: import("./pages/assumptions/AssumptionCenter").RankRow[] }>(`/bie/${encodeURIComponent(symbol)}/assumption-ranking`),
  bieWhatIf: (symbol: string, params: Record<string, string>) =>
    req<{ results: (import("./pages/assumptions/AssumptionCenter").Lenses & { value: number })[] }>(`/bie/${encodeURIComponent(symbol)}/what-if?${new URLSearchParams(params).toString()}`),
  getSectors: () => req<{ sectors: string[] }>("/stocks/sectors"),
  getSectorCounts: () =>
    req<import("./types").SectorCountsResponse>("/stocks/sector-counts"),
  getStocks: (sector?: string, limit = 200) => {
    const params = new URLSearchParams();
    if (sector) params.set("sector", sector);
    params.set("limit", String(limit));
    return req<{ stocks: import("./types").Stock[]; count: number }>(`/stocks?${params.toString()}`);
  },
  startAnalysis: (stockId: string) =>
    req<{ analysis_id: string; status: string }>("/fundamental/analyses", {
      method: "POST",
      body: JSON.stringify({ stock_id: stockId }),
    }),
  activeAnalyses: () => req<{ analyses: { analysis_id: string; company_name: string; symbol: string; status: string;
    current_stage: string | null; overall_progress: number }[] }>("/fundamental/analyses/active"),
  getAnalysisStatus: (id: string) =>
    req<import("./types").AnalysisStatus>(`/fundamental/analyses/${id}/status`),
  getAnalysis: (id: string) =>
    req<import("./types").FullAnalysis>(`/fundamental/analyses/${id}`),
  getAnalyses: () =>
    req<{ analyses: import("./types").FullAnalysis[] }>("/fundamental/analyses"),
  generateReport: (id: string) =>
    req<{ report_path: string }>(`/fundamental/analyses/${id}/generate-report`, { method: "POST" }),
  getReportUrl: (id: string) => `${BASE}/fundamental/analyses/${id}/report`,
  getHtmlReportUrl: (id: string) => `${BASE}/fundamental/analyses/${id}/report?format=html`,
  getScreeningTaxonomy: () =>
    req<{ combinations: import("./types").TaxonomyCombination[] }>("/screening/taxonomy"),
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
    return req<import("./types").ScreeningResult>(`/screening/stocks${qs ? `?${qs}` : ""}`);
  },
  getCompanySummary: (companyId: string) =>
    req<import("./types").CompanySummaryResponse>(`/company-summary/${companyId}`),
  getCompanyNews: (companyId: string) =>
    req<import("./types").CompanyNewsResponse>(`/yfinance/${companyId}/news`),
  getEarningsCalendar: (companyId: string) =>
    req<import("./types").EarningsCalendarResponse>(`/yfinance/${companyId}/calendar`),
  getCorporateActions: (companyId: string) =>
    req<import("./types").CorporateActionsResponse>(`/yfinance/${companyId}/corporate-actions`),
  getForwardEstimates: (companyId: string) =>
    req<import("./types").ForwardEstimatesResponse>(`/yfinance/${companyId}/forward-estimates`),
  getInsiderActivity: (companyId: string) =>
    req<import("./types").InsiderActivityResponse>(`/yfinance/${companyId}/insider-activity`),
  getBusinessSegments: (companyId: string) =>
    req<import("./types").BusinessSegmentsResponse>(`/segments/${companyId}`),
  getAnalystConsensus: (companyId: string) =>
    req<import("./types").AnalystConsensusResponse>(`/analyst-consensus/${companyId}`),
  getMarketMovers: () =>
    req<import("./types").MarketMoversResponse>(`/market-movers`),
  getBrokerReports: (companyId: string) =>
    req<import("./types").BrokerReportsResponse>(`/broker-reports/${companyId}`),
  getBrands: (companyId: string) =>
    req<import("./types").BrandsResponse>(`/brands/${companyId}`),
  getConcallIntelligence: (companyId: string) =>
    req<import("./types").ConcallIntelligenceResponse>(`/concall/${companyId}`),
  getPremiumExtras: (companyId: string) =>
    req<import("./types").PremiumExtrasResponse>(`/premium/${companyId}`),
  getHistoryCharts: (companyId: string) =>
    req<import("./types").HistoryChartsResponse>(`/history-charts/${companyId}`),
  // `statementType` powers the Consolidated/Standalone toggle on each of
  // these three tabs — omit it to let the backend pick whichever actually
  // has data (preferring CONSOLIDATED); pass it to force exactly that one.
  getPlIntelligence: (companyId: string, statementType?: "CONSOLIDATED" | "STANDALONE") =>
    req<import("./types").PlIntelligence>(`/pl-intelligence/${companyId}${statementType ? `?statement_type=${statementType}` : ""}`),
  getBalanceSheetIntelligence: (companyId: string, statementType?: "CONSOLIDATED" | "STANDALONE") =>
    req<import("./types").BalanceSheetIntelligence>(`/balance-sheet-intelligence/${companyId}${statementType ? `?statement_type=${statementType}` : ""}`),
  getCashFlowIntelligence: (companyId: string, statementType?: "CONSOLIDATED" | "STANDALONE") =>
    req<import("./types").CashFlowIntelligence>(`/cash-flow-intelligence/${companyId}${statementType ? `?statement_type=${statementType}` : ""}`),
  getQuarterlyIntelligence: (companyId: string, statementType?: "CONSOLIDATED" | "STANDALONE") =>
    req<import("./types").QuarterlyIntelligence>(`/quarterly-intelligence/${companyId}${statementType ? `?statement_type=${statementType}` : ""}`),
  getBankRoe: (companyId: string) =>
    req<import("./types").BankRoeAnalysis>(`/bank-roe/${companyId}`),
  getCompanyScores: (params: Record<string, string>) =>
    req<import("./types").CompanyScoresResponse>(`/company-scores?${new URLSearchParams(params).toString()}`),
  stageOverview: () => req<import("./pages/stage-screener/StageScreener").StageOverview>("/stages/overview"),
  stageScores: (params: Record<string, string>) =>
    req<{ total: number; results: import("./pages/stage-screener/StageScreener").StageRow[] }>(`/stages/scores?${new URLSearchParams(params)}`),
  stageStock: (stockId: string) => req<import("./pages/stage-screener/StageDetail").StageStock>(`/stages/stock?${new URLSearchParams({ stock_id: stockId })}`),
  stageWatch: (stockId: string, on: boolean) =>
    req<{ watched: boolean }>(`/stages/watchlist?${new URLSearchParams({ stock_id: stockId, on: String(on) })}`, { method: "PUT" }),
  stageThresholds: () => req<{ recalculating: boolean; thresholds: import("./pages/stage-screener/StageScreener").StageThreshold[] }>("/stages/thresholds"),
  saveStageThresholds: (changes: Record<string, number>) =>
    req<Record<string, number>>("/stages/thresholds", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(changes) }),
  recalculateStages: () => req<{ started: boolean }>("/stages/recalculate", { method: "POST" }),
  stageExportUrl: (params: Record<string, string>, format: "csv" | "xlsx") => `${BASE}/stages/export?${new URLSearchParams({ ...params, format })}`,
  convergenceSettings: () => req<{ version: string; recalculating: boolean; settings: { key: string; value: number; default: number; min: number; max: number; group: string; label: string }[] }>("/framework/convergence/settings"),
  saveConvergenceSettings: (changes: Record<string, number>) =>
    req<Record<string, number>>("/framework/convergence/settings", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(changes) }),
  recalculateConvergence: () => req<{ started: boolean }>("/framework/convergence/recalculate", { method: "POST" }),
  frameworkExportUrl: (params: Record<string, string>, format: "csv" | "xlsx") => `${BASE}/framework/export?${new URLSearchParams({ ...params, format })}`,
  companyKpis: (symbol: string) => req<import("./shared/components/CompanyKpis").CompanyKpiData>(`/company-kpis/${encodeURIComponent(symbol)}`),
  readCompanyKpis: (symbol: string) => req<{ started: boolean }>(`/company-kpis/${encodeURIComponent(symbol)}/read`, { method: "POST" }),
  trendlineOverview: (params: Record<string, string>) => req<import("./pages/trendlines/TrendlinePage").TrendlineOverview>(`/trendlines/overview?${new URLSearchParams(params)}`),
  trendlineScores: (params: Record<string, string>) => req<{ total: number; results: import("./pages/trendlines/TrendlinePage").TrendlineRow[] }>(`/trendlines/scores?${new URLSearchParams(params)}`),
  trendlineStock: (stockId: string, timeframe: string) => req<import("./pages/trendlines/TrendlineChart").TrendlineStock>(`/trendlines/stock?${new URLSearchParams({ stock_id: stockId, timeframe })}`),
  trendlineEvidence: (timeframe: string, nifty: boolean) => req<import("./pages/trendlines/TrendlineEvidence").TrendlineEvidenceData>(`/trendlines/evidence?${new URLSearchParams({ timeframe, nifty_500: String(nifty) })}`),
  trendlineSettings: () => req<{ recalculating: boolean; settings: import("./shared/components/SettingsPanel").Setting[] }>("/trendlines/settings"),
  saveTrendlineSettings: (changes: Record<string, number>) => req<Record<string, number>>("/trendlines/settings", { method: "PUT", body: JSON.stringify(changes) }),
  rescanTrendlines: () => req<{ started: boolean }>("/trendlines/recalculate", { method: "POST" }),
  trendlineExportUrl: (params: Record<string, string>) => `${BASE}/trendlines/export?${new URLSearchParams(params)}`,
  saveTrendlineManual: (line: { stock_id: string; timeframe: string; start_date: string; start_price: number; end_date: string; end_price: number }) => req<{ saved: boolean }>("/trendlines/manual", { method: "PUT", body: JSON.stringify(line) }),
  deleteTrendlineManual: (stockId: string, timeframe: string) => req<{ deleted: boolean }>(`/trendlines/manual?${new URLSearchParams({ stock_id: stockId, timeframe })}`, { method: "DELETE" }),
  canslimScores: (params: Record<string, string>) =>
    req<import("./pages/canslim/CanslimPage").CanslimResponse>(`/canslim/scores?${new URLSearchParams(params)}`),
  resultsCalendar: (month?: string) => req<import("./pages/markets/macro/ResultsCalendar").ResultsMonth>(`/macro/results-calendar${month ? `?month=${month}` : ""}`),
  resultsDay: (on: string) => req<import("./pages/markets/macro/ResultsCalendar").ResultsDay>(`/macro/results-calendar/day?on=${on}`),
  macroOverview: () => req<import("./pages/markets/macro/MacroPage").MacroOverview>(`/macro/overview`),
  stockGlance: (key: string) => req<import("./shared/components/StockGlance").Glance>(`/stocks/glance/${encodeURIComponent(key)}`),
  dailySession: (on?: string) => req<import("./pages/markets/daily/types").DailySession>(`/daily/session${on ? `?on=${on}` : ""}`),
  dailyResearch: () => req<import("./pages/markets/daily/types").Research>(`/daily/research`),
  dailySessions: () => req<{ sessions: string[] }>(`/daily/sessions`),
  macroWatch: () => req<import("./pages/markets/macro/MacroPage").MarketWatch>(`/macro/watch`),
  getCreditRatings: (companyId: string) =>
    req<import("./pages/combined-score/CombinedScore").CreditRatings>(`/governance/${companyId}/credit-ratings`),
  getFrameworkStock: (symbol: string) =>
    req<import("./pages/combined-score/CombinedScore").FrameworkStockDetail>(`/framework/${encodeURIComponent(symbol)}`),
  connections: () => req<Connections>(`/portfolio/connections`),
  saveKiteKeys: (body: { api_key?: string; api_secret?: string }) => req<BrokerConnection>(`/portfolio/broker/kite/keys`, { method: "PUT", body: JSON.stringify(body) }),
  kiteImport: () => req<{ holdings: number; funds: number; positions: number; trades_today: number; trades_added: number }>(`/portfolio/broker/kite/import`, { method: "POST" }),
  kiteLogout: () => req<{ ended: boolean }>(`/portfolio/broker/kite/session`, { method: "DELETE" }),
  saveBrokerToken: (kind: string, token: string) => req<BrokerConnection>(`/portfolio/broker/${kind}/token`, { method: "PUT", body: JSON.stringify({ token }) }),
  saveSheet: (url: string, tab?: string) => req<BrokerConnection>(`/portfolio/broker/gsheet`, { method: "PUT", body: JSON.stringify({ url, tab }) }),
  importSource: (kind: string) => req<{ rows: number; added: number; already_stored: number; total_trades: number; unreadable: number; trades_read?: number; trades_added?: number; history_from?: string }>(`/portfolio/broker/${kind}/import`, { method: "POST" }),
  indmoneyImport: () => req<{ us_shares: number; crypto: number; value: number; not_priced_by_yahoo: string[] }>(`/portfolio/broker/indmoney/import`, { method: "POST" }),
  removeConnection: (kind: string) => req<{ removed: boolean }>(`/portfolio/broker/${kind}`, { method: "DELETE" }),
  tradebook: () => req<TradebookSummary>(`/portfolio/tradebook`),
  clearTradebook: () => req<{ deleted: number }>(`/portfolio/tradebook`, { method: "DELETE" }),
  nseQuote: (symbol: string) =>
    req<{ last_price: number | null; change_pct: number | null; as_of: string | null; previous_close: number | null }>(`/nse/quote/${encodeURIComponent(symbol)}`),
  explainFramework: (symbol: string) =>
    req<{ summary: string; major_risks?: string[]; what_would_change_it?: string | null; author: string }>(`/framework/${encodeURIComponent(symbol)}/explain`, { method: "POST" }),
  getFrameworkScores: (params: Record<string, string>) =>
    req<import("./pages/combined-score/CombinedScore").FrameworkScoresResponse>(`/framework/scores?${new URLSearchParams(params).toString()}`),
  getQuickScores: (params: Record<string, string>) =>
    req<import("./types").CompanyScoresResponse>(`/quick-scores?${new URLSearchParams(params).toString()}`),
};
