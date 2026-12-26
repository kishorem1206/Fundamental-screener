// Small phrases shared by the report and the dashboard tabs, so both say the same thing (23 Dec 2026).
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
