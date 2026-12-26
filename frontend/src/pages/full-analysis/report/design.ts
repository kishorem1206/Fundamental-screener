/** The report's design tokens (premium redesign, 26 Dec 2026): one set of colours for the pages, the tables and every chart.
 *  Nothing here reads or changes a figure. The app's own pages keep their own theme. */
import type { NoteLook } from "../../../shared/components/metrics/FigureNotes";
import type { ScoreLook } from "../../../shared/components/metrics/ScoreExplained";

/** Named by the part they play, not by a judgement: a low multiple is not "good" and a missing figure is not "bad". */
export const P = {
  paper: "#F8F6F0", plate: "#FDFBF6", head: "#EFEEE6", line: "#DADFD6", lineSoft: "#E7EAE2", lineStrong: "#B9C3B8",
  green: "#12382F", green2: "#275D4D", sage: "#B7C8BD", sageEdge: "#6E8C7D", sageSoft: "#E8EEE7",
  gold: "#A68747", goldSoft: "#F3EDDD", goldInk: "#73571C", goldOnGreen: "#DCC38D",
  ink: "#202C29", grey: "#4E5C56", faint: "#59625E",
  good: "#275D4D", watch: "#7A5716", risk: "#843E3A", riskSoft: "#F3E7E3", slate: "#3B566B", ai: "#84402F", third: "#5F5378",
} as const;

/** The printed page, in points. Text is never under 10, a table's body never under 9.5, a note never under 8.5; only the marks that say
 *  where a figure comes from, and the ticks of a crowded axis, are 8 (user's specification, 26 Dec 2026). */
export const PT = {
  company: 36, score: 34, headline: 18, coverHeadline: 21, sub: 12.5, minor: 11, body: 10, table: 9.5, tableHead: 8.5, note: 8.5, mark: 8, metric: 15, side: 16,
} as const;

/** Bars are quiet, lines carry the message; the same measure has the same colour in every chart. Each pair can also be told apart in grey:
 *  a total is solid, a rise light with an edge, a fall pale with a dark edge; the first line is solid with round dots, the second broken with square ones. */
export const CHART = { bar: P.sage, barEdge: P.sageEdge, line: P.green, line2: "#80611F", total: P.green2, up: "#A9C4B5", upEdge: "#4F7F6C", down: "#EBD3C8", downEdge: P.risk } as const;

export const CATEGORY_COLORS: Record<string, string> = {
  growth: "#9DB8AB", profitability: P.green, cash_flow: P.gold, balance_sheet: "#3E6A59", efficiency: "#DCCB9C", valuation: "#7B4B3F",
};
/** The company itself first, solid and strongest; its peers thinner, each with a colour and a stroke of its own. */
export const PEER_COLORS = [P.green, P.gold, P.risk, "#4F6F8C", "#6B5B86", P.faint];
export const PEER_DASHES = ["", "", "7 3", "2 2.5", "9 3 2 3", "4 4"];

export const REPORT_LOOK: NoteLook = { text: "var(--er-ink)", muted: "var(--er-muted)", line: "var(--er-line)", good: P.good, watch: P.watch, bad: P.risk };
export const SCORE_LOOK: ScoreLook = {
  card: "er-card er-score-part", text: "var(--er-ink)", muted: "var(--er-muted)", line: "var(--er-line)", good: P.good, bad: P.risk, soft: P.head,
  strong: P.green2, weak: "#B8934A", track: "#E3E6DC", band: P.green, dashed: "er-dashed", serif: "var(--er-serif)",
};

export type Provenance = "reported" | "calculated" | "benchmark" | "ai" | "third_party" | "unavailable";
export const PROV_LABEL: Record<Provenance, string> = {
  reported: "Reported", calculated: "Calculated", benchmark: "Benchmark", ai: "Platform AI", third_party: "Third-party", unavailable: "Unavailable",
};
