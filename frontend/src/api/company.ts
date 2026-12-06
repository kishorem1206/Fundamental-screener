import { req } from "./client";

export const companyApi = {
  getCompanySummary: (companyId: string) =>
    req<import("../types").CompanySummaryResponse>(`/company-summary/${companyId}`),
  getCompanyNews: (companyId: string) =>
    req<import("../types").CompanyNewsResponse>(`/yfinance/${companyId}/news`),
  getEarningsCalendar: (companyId: string) =>
    req<import("../types").EarningsCalendarResponse>(`/yfinance/${companyId}/calendar`),
  getCorporateActions: (companyId: string) =>
    req<import("../types").CorporateActionsResponse>(`/yfinance/${companyId}/corporate-actions`),
  getForwardEstimates: (companyId: string) =>
    req<import("../types").ForwardEstimatesResponse>(`/yfinance/${companyId}/forward-estimates`),
  getInsiderActivity: (companyId: string) =>
    req<import("../types").InsiderActivityResponse>(`/yfinance/${companyId}/insider-activity`),
  getBusinessSegments: (companyId: string) =>
    req<import("../types").BusinessSegmentsResponse>(`/segments/${companyId}`),
  getMarketMovers: () =>
    req<import("../types").MarketMoversResponse>(`/market-movers`),
  getBrokerReports: (companyId: string) =>
    req<import("../types").BrokerReportsResponse>(`/broker-reports/${companyId}`),
  getBrands: (companyId: string) =>
    req<import("../types").BrandsResponse>(`/brands/${companyId}`),
  getConcallIntelligence: (companyId: string) =>
    req<import("../types").ConcallIntelligenceResponse>(`/concall/${companyId}`),
  getPremiumExtras: (companyId: string) =>
    req<import("../types").PremiumExtrasResponse>(`/premium/${companyId}`),
  getHistoryCharts: (companyId: string) =>
    req<import("../types").HistoryChartsResponse>(`/history-charts/${companyId}`),
  // `statementType` powers the Consolidated/Standalone toggle on each of
  // these three tabs — omit it to let the backend pick whichever actually
  // has data (preferring CONSOLIDATED); pass it to force exactly that one.
  getPlIntelligence: (companyId: string, statementType?: "CONSOLIDATED" | "STANDALONE") =>
    req<import("../types").PlIntelligence>(`/pl-intelligence/${companyId}${statementType ? `?statement_type=${statementType}` : ""}`),
  getBalanceSheetIntelligence: (companyId: string, statementType?: "CONSOLIDATED" | "STANDALONE") =>
    req<import("../types").BalanceSheetIntelligence>(`/balance-sheet-intelligence/${companyId}${statementType ? `?statement_type=${statementType}` : ""}`),
  getCashFlowIntelligence: (companyId: string, statementType?: "CONSOLIDATED" | "STANDALONE") =>
    req<import("../types").CashFlowIntelligence>(`/cash-flow-intelligence/${companyId}${statementType ? `?statement_type=${statementType}` : ""}`),
  getQuarterlyIntelligence: (companyId: string, statementType?: "CONSOLIDATED" | "STANDALONE") =>
    req<import("../types").QuarterlyIntelligence>(`/quarterly-intelligence/${companyId}${statementType ? `?statement_type=${statementType}` : ""}`),
  getBankRoe: (companyId: string) =>
    req<import("../types").BankRoeAnalysis>(`/bank-roe/${companyId}`),
  getCompanyScores: (params: Record<string, string>) =>
    req<import("../types").CompanyScoresResponse>(`/company-scores?${new URLSearchParams(params).toString()}`),
  getCreditRatings: (companyId: string) =>
    req<import("../pages/combined-score/types").CreditRatings>(`/governance/${companyId}/credit-ratings`),
};
