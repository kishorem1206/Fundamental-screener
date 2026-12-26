/** The report's design tokens (premium redesign, 26 Dec 2026): one set of colours for the pages, the tables and every chart.
 *  Nothing here reads or changes a figure. The app's own pages keep their own theme. */
import type { NoteLook } from "../../../shared/components/metrics/FigureNotes";
import type { ScoreLook } from "../../../shared/components/metrics/ScoreExplained";

export const P = {
  paper: "#FAF7F0", plate: "#FFFDF9", head: "#F1ECE0", line: "#E3DCCB", lineSoft: "#ECE6D9",
  green: "#12382F", green2: "#1F5B4B", sage: "#B4C4BA", sageSoft: "#E9EFE8",
  gold: "#A98743", goldSoft: "#F4ECDA", goldInk: "#7A5D22",
  ink: "#23282A", grey: "#5C625F", faint: "#7C817D",
  good: "#1F6B4F", watch: "#94661B", risk: "#9C3D2E", slate: "#3F5B70",
} as const;

/** Bars are quiet, lines carry the message; the same measure has the same colour in every chart. */
export const CHART = { bar: P.sage, line: P.green, line2: P.gold, total: "#2B5E50", up: "#8DB09F", down: "#C08A6A" } as const;

export const CATEGORY_COLORS: Record<string, string> = {
  growth: "#7FA08F", profitability: P.green, cash_flow: P.gold, balance_sheet: "#4E7D6C", efficiency: "#D3BE8D", valuation: "#8A6F5C",
};
/** The company itself first, in the strongest colour; its peers in quieter ones. */
export const PEER_COLORS = [P.green, P.gold, "#9C5A45", "#5E7F96", "#8A7A9C", "#9AA39D"];

export const REPORT_LOOK: NoteLook = { text: "var(--er-ink)", muted: "var(--er-muted)", line: "var(--er-line)", good: P.good, watch: P.watch, bad: P.risk };
export const SCORE_LOOK: ScoreLook = {
  card: "er-card er-score-part", text: "var(--er-ink)", muted: "var(--er-muted)", line: "var(--er-line)", good: P.good, bad: P.risk, soft: P.head,
  strong: P.green2, weak: "#C39A4C", track: "#E8E1D2", band: P.green, dashed: "er-dashed", serif: "var(--er-serif)",
};

export type Provenance = "reported" | "calculated" | "benchmark" | "ai" | "third_party" | "unavailable";
export const PROV_LABEL: Record<Provenance, string> = {
  reported: "Reported", calculated: "Calculated", benchmark: "Benchmark", ai: "Platform AI", third_party: "Third-party", unavailable: "Unavailable",
};
