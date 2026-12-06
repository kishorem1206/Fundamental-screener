// Trendline statuses, shared by every page that shows one.
export const TRENDLINE_STATUS: Record<string, { label: string; color: string }> = {
  PRE_BREAKOUT: { label: "Pre-Breakout", color: "var(--stage-3)" }, DEVELOPING: { label: "Developing", color: "var(--stage-1)" }, CONFIRMED: { label: "Breakout Confirmed", color: "var(--stage-2)" }, BREAKING_OUT: { label: "Breaking Out", color: "var(--accent-sky)" },
  EARLY: { label: "Early Formation", color: "var(--stage-none)" }, FAILED: { label: "Failed Breakout", color: "var(--stage-4)" }, EXTENDED: { label: "Extended", color: "var(--stage-none)" }, INVALIDATED: { label: "Invalidated", color: "var(--stage-4)" },
};
export interface TrendlineBrief { status: string; timeframe: string; distance_pct: number; pressure: number | null }
export const trendlineText = (t: TrendlineBrief) => `${TRENDLINE_STATUS[t.status]?.label ?? t.status}, ${t.timeframe === "1W" ? "weekly" : "daily"}`;
