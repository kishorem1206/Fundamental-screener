// Sector rotation labels, shared by every page that shows them.
export const QUADRANT: Record<string, { label: string; color: string }> = {
  LEADING: { label: "Leading", color: "var(--stage-2)" }, IMPROVING: { label: "Improving", color: "var(--stage-1)" },
  WEAKENING: { label: "Weakening", color: "var(--stage-3)" }, LAGGING: { label: "Lagging", color: "var(--stage-4)" }, BENCHMARK: { label: "Benchmark", color: "var(--stage-none)" },
};
export interface MarketBrief { index: string; index_name: string; quadrant: string; opportunity: string; price_state: string | null; rs_ratio: number; rs_momentum: number; rank: number | null; kind: string }
export const marketTitle = (m: MarketBrief) => `${m.index}${m.kind === "closest" ? " (closest index for this sector)" : ""}: RS-Ratio ${m.rs_ratio}, RS-Momentum ${m.rs_momentum}. From the Market Structure page. It changes no score.`;
