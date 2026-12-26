import type { GrowthOnRecord } from "../../types/analysis";

const fy = (y: string): string => y.replace(/^FY(?:20)?(\d\d)$/, "FY$1");

/** "FY25 to FY26: 24.7%" and why no 3-year rate stands beside it. A single year's growth is never called a 3-year rate. */
export function growthOnRecordText(g: GrowthOnRecord | null | undefined, key: "revenue" | "pat" = "revenue"): string | undefined {
  const rate = g?.[key];
  if (!g || rate == null) return undefined;
  return `${fy(g.from)} to ${fy(g.to)}: ${rate > 0 ? "+" : ""}${rate.toFixed(1)}%${g.years > 1 ? " a year" : ""} · too few years on file for a 3-year rate`;
}

export interface NetDebtParts { net_debt: number; borrowings: number; leases: number | null; cash: number; current_investments: number | null }

/** What the net debt is made of, in words: "borrowings 115 − cash 29 − current investments 210; leases of 20 left out (₹ Cr)". */
export function netDebtText(p: NetDebtParts | null | undefined): string | undefined {
  if (!p) return undefined;
  const cr = (v: number): string => Math.round(v).toLocaleString("en-IN");
  const invested = p.current_investments == null ? "; current investments not on file, so not counted" : "";
  return `Borrowings ${cr(p.borrowings)} − cash ${cr(p.cash)}${p.current_investments != null ? ` − current investments ${cr(p.current_investments)}` : ""}`
    + `${p.leases ? `; leases and similar items of ${cr(p.leases)} left out` : ""}${invested} (₹ Cr)`;
}

/** "3-year cumulative", or the years there are. */
export const cumulativeLabel = (years: number | undefined): string => (years && years < 3 ? `${years}-year cumulative` : "3-year cumulative");
export const averageLabel = (years: number | undefined): string => (years && years < 5 ? `${years}-year` : "5-year");

// Standalone sales over consolidated sales, named the wrong way round before ("consolidation-to-standalone 0.96").
export const CSR_WORDS: Record<string, string> = {
  PRIMARILY_PARENT_DOMESTIC: "nearly all of it", MATERIAL_SUBSIDIARY_CONTRIBUTION: "subsidiaries add a good part", SIGNIFICANT_GROUP_CONTRIBUTION: "subsidiaries make up more than half",
  CONSOLIDATED_STRUCTURE_DOMINATES: "most of it is in the subsidiaries",
};
