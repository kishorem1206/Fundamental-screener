import type { PeBenchmark } from "../../types";
import { fixed } from "../../shared/lib/display";

/** "47.6× aggregate · median 63.2×": the peer P/E benchmark in one cell, aggregate first (user's choice, 6 Dec 2026). */
export function peBenchmarkCell(aggregate: number | null | undefined, median: number | null | undefined): string | null {
  if (aggregate == null) return median != null ? `${fixed(median, 1)}×` : null;
  return `${fixed(aggregate, 1)}× aggregate${median != null ? ` · median ${fixed(median, 1)}×` : ""}`;
}

/** One sentence describing how the peer P/E benchmark was built, for notes under P/E tables. */
export function peBenchmarkNote(b: PeBenchmark): string {
  const left = b.not_meaningful.length
    ? `; not meaningful: ${b.not_meaningful.map((p) => `${p.name} (${p.why})`).join(", ")}`
    : "";
  return `Peer P/E ${fixed(b.aggregate, 1)}× is the aggregate: total market cap ÷ total earnings of the ${b.n_used} peer${b.n_used === 1 ? "" : "s"} with a positive P/E (range ${fixed(b.low, 1)}–${fixed(b.high, 1)}×)${b.median != null ? `; median ${fixed(b.median, 1)}×` : ""}${left}. With this few peers a median is one company's own P/E, so the aggregate is the headline.`;
}
