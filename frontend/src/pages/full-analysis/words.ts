// Small phrases shared by the report and the dashboard tabs, so both say the same thing (23 Dec 2026).
import type { AIAnalysis } from "../../types/analysis";
import type { MarginWindow } from "../../types";
import { fixed } from "../../shared/lib/display";

export { ordinal } from "../../shared/ordinal";

export const fyOf = (period: string): string => (/^\d{4}/.test(period) ? `FY${period.slice(2, 4)}` : period);

// "CONSOLIDATED" was printed for companies that file only standalone accounts, because the toggle's label was used.
export function basisWords(basis: string | null | undefined, onlyOne?: boolean): string {
  if (basis === "STANDALONE") return onlyOne ? "standalone (no consolidated accounts are filed)" : "standalone";
  return basis === "CONSOLIDATED" ? "consolidated" : basis?.toLowerCase() || "—";
}

// "Expansion" alone does not say over which years: Coromandel read "Expansion" while its margins were falling.
export function directionWords(direction: string | null | undefined, window: MarginWindow | null | undefined): string {
  if (!direction || direction === "INSUFFICIENT_DATA") return "too few years to say";
  const word = direction.charAt(0) + direction.slice(1).toLowerCase().replace(/_/g, " ");
  return window ? `${word}, ${fyOf(window.from)} to ${fyOf(window.to)} (${fixed(window.from_value, 1)}% → ${fixed(window.to_value, 1)}%)` : word;
}

// Growth between a loss and a profit has no meaning: BPCL was shown +359.6%.
export const NOT_MEANINGFUL = "not meaningful (a loss in one of the two)";

// "LOW_CFO_CONVERSION" -> "Low CFO conversion"; it was printed "Low Cfo Conversion", and "P_AND_L" as "P And L".
const CAPITALS = /\b(cfo|fcf|pat|ebitda|ebit|roce|roe|roa|eps|opm|npm|wip|npa|yoy|qoq|capex)\b/gi;
// labels whose own words say too little, or the wrong thing: loans repaid are not "deleveraging" of a company with net cash
const PLAIN: Record<string, string> = { MIDDLE: "Neither strong nor weak", NET_DELEVERAGING: "Repaid more than it borrowed", NET_BORROWING: "Borrowed more than it repaid",
  HIGH_VOLATILE: "High, but it moves a lot", LOW_VOLATILE: "Low, and it moves a lot", HIGH_DECLINING: "High, but falling", HIGH_STABLE: "High and steady", LOW_IMPROVING: "Low, but rising", LOW_STABLE: "Low and steady" };
export function readable(s: string | null | undefined, empty = "—"): string {
  if (!s) return empty;
  if (PLAIN[s]) return PLAIN[s];
  const words = s.toLowerCase().replace(/_/g, " ").replace(/\bp and l\b/g, "P&L").replace(CAPITALS, (w) => (w === "capex" ? w : w === "yoy" ? "YoY" : w === "qoq" ? "QoQ" : w.toUpperCase()));
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/** How this section came about, in one or two sentences. */
export function aiMethod(ai: AIAnalysis | null | undefined): string {
  if (!ai || ai.unavailable) return "";
  if (!ai.origin) return `Written by ${ai.model || "a language model whose name was not recorded"} from the figures in this report. Its words are an interpretation, not a fact.`;
  const parts = Object.values(ai.origin);
  if (ai.note || !parts.some((x) => x !== "RULE") && !Object.keys(ai.readings ?? {}).length) return `The sentences are the app\u2019s own, written from this report\u2019s facts and chosen by rule.${ai.note ? ` ${ai.note}` : ""}`;
  const who = ai.model || "a language model whose name was not recorded";
  if (parts.includes("CHOSEN")) return `The sentences are the app\u2019s own, written from this report\u2019s facts; ${who} chose which to show. A line marked Platform AI is the model\u2019s, checked against those facts.`;
  return `Lines marked Platform AI were written by ${who} and checked against this report\u2019s facts; the others are the app\u2019s own, written from them.`;
}
