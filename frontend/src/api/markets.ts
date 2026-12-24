import { req } from "./client";

export const marketsApi = {
  marketOverview: (benchmark: string) => req<import("../pages/markets/structure/MarketStructurePage").MarketOverview>(`/market/overview?${new URLSearchParams({ benchmark })}`),
  marketRotation: (benchmark: string, timeframe: string, period: string) => req<import("../pages/markets/structure/MarketStructurePage").MarketRotation>(`/market/rotation?${new URLSearchParams({ benchmark, timeframe, period })}`),
  marketBreadth: (universes: string, days: number) => req<Record<string, import("../pages/markets/structure/MarketStructurePage").BreadthDay[]>>(`/market/breadth?${new URLSearchParams({ universes, days: String(days) })}`),
  marketIndex: (name: string, benchmark: string) => req<import("../pages/markets/structure/MarketIndexDetail").MarketIndexPage>(`/market/index?${new URLSearchParams({ name, benchmark })}`),
  marketHistory: (benchmark: string) => req<import("../pages/markets/structure/MarketStructurePage").MarketHistory>(`/market/history?${new URLSearchParams({ benchmark })}`),
  marketResearch: (preset: string) => req<{ total: number; results: import("../pages/markets/structure/MarketStructurePage").ResearchRow[] }>(`/market/research?${new URLSearchParams({ preset })}`),
  marketUniverse: () => req<{ index_name: string; label: string; group: string; enabled: boolean }[]>("/market/universe"),
  saveMarketUniverse: (index_name: string, enabled: boolean) => req<{ saved: boolean }>("/market/universe", { method: "PUT", body: JSON.stringify({ index_name, enabled }) }),
  marketSettings: () => req<{ recalculating: boolean; settings: import("../shared/components/SettingsPanel").Setting[] }>("/market/settings"),
  saveMarketSettings: (changes: Record<string, number>) => req<Record<string, number>>("/market/settings", { method: "PUT", body: JSON.stringify(changes) }),
  rebuildMarket: () => req<{ started: boolean }>("/market/recalculate", { method: "POST" }),
  resultsCalendar: (month?: string) => req<import("../pages/markets/macro/ResultsCalendar").ResultsMonth>(`/macro/results-calendar${month ? `?month=${month}` : ""}`),
  resultsDay: (on: string) => req<import("../pages/markets/macro/ResultsCalendar").ResultsDay>(`/macro/results-calendar/day?on=${on}`),
  macroOverview: () => req<import("../pages/markets/macro/MacroPage").MacroOverview>(`/macro/overview`),
  dailySession: (on?: string) => req<import("../pages/markets/daily/types").DailySession>(`/daily/session${on ? `?on=${on}` : ""}`),
  dailyResearch: (on?: string) => req<import("../pages/markets/daily/types").Research>(`/daily/research${on ? `?on=${on}` : ""}`),
  dailySessions: () => req<{ sessions: string[] }>(`/daily/sessions`),
  macroWatch: () => req<import("../pages/markets/macro/MacroPage").MarketWatch>(`/macro/watch`),
  nseQuote: (symbol: string) =>
    req<{ last_price: number | null; change_pct: number | null; as_of: string | null; previous_close: number | null }>(`/nse/quote/${encodeURIComponent(symbol)}`),
};
