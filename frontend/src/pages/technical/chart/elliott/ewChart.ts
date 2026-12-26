// E4: the chart workspace's Elliott count (route /api/technical/chart/{symbol}/elliott). Pure helpers shared by the
// overlay, the panel and the tests: overlay labels, and the editable drawings "Draw on chart" creates from a count.
// One reading of the swings, not a fact: zones and projections are reference levels, not targets or stops.
import { req } from "../../../../api/client";
import type { EwCount, EwParts, EwPoint, EwRejected, EwChange, EwBroken } from "../../elliottApi";

export interface EwChartCount {
  symbol: string; timeframe: string; available: boolean; source?: "stored" | "computed"; disclaimer: string; reason?: string;
  status?: "OK" | "INSUFFICIENT_DATA" | "NO_COUNT" | "DEVELOPING" | "REVIEW"; as_of?: string | null; as_of_t?: number | null; price?: number; atr?: number;
  live_price?: number | null; ewo?: { now: number | null; rising: boolean | null } | null; state?: string | null;
  primary?: EwCount | null; alternates?: EwCount[]; rejected?: EwRejected[];
  parts?: EwParts | null; history?: EwChange[] | null; invalidated?: EwBroken | null; computed_at?: string | null;
}

export const getChartElliott = (symbol: string, tf: string) =>
  req<EwChartCount>(`/technical/chart/${encodeURIComponent(symbol)}/elliott?tf=${encodeURIComponent(tf)}`);

/** The labels drawn at a count's points: the primary's own ("?" on the running point), an alternate's in brackets.
 *  Where the primary has a point on the same candle, an alternate's label is stacked beyond the primary's (`stack`
 *  rows out; the n-th alternate one row further), or left out when it says the same (both "0"): a triangle or double
 *  three shares its later swings with the primary, and its D, E or Y would otherwise never show. */
export function overlayLabels(c: Pick<EwCount, "points">, main: boolean, primary: Pick<EwCount, "points"> | null, n = 0): { text: string; stack: number }[] {
  const at = new Map((primary?.points ?? []).map((p) => [p.t ?? p.i, p.label]));
  return c.points.map((p) => {
    if (main) return { text: `${p.label}${p.confirmed === false ? "?" : ""}`, stack: 0 };
    const under = at.get(p.t ?? p.i);
    if (under === undefined) return { text: `(${p.label})`, stack: 0 };
    return under === p.label ? { text: "", stack: 0 } : { text: `(${p.label})`, stack: n + 1 };
  });
}

/** Which points of a count the Fibonacci drawing uses: a retracement of the wave being corrected, or a trend-based
 *  extension (start, end, and where the next wave starts) for a wave now developing; the whole move once complete. */
export const FIB_FOR: Record<string, { kind: "fib_retracement" | "fib_extension"; idx: number[]; what: string }> = {
  W2: { kind: "fib_retracement", idx: [0, 1], what: "retracement of wave 1" },
  W3: { kind: "fib_extension", idx: [0, 1, 2], what: "wave 1 projected from the end of wave 2" },
  W4: { kind: "fib_retracement", idx: [2, 3], what: "retracement of wave 3" },
  W5: { kind: "fib_extension", idx: [0, 1, 4], what: "wave 1 projected from the end of wave 4" },
  W5_DONE: { kind: "fib_retracement", idx: [0, 5], what: "retracement of the whole impulse" },
  B: { kind: "fib_retracement", idx: [0, 1], what: "retracement of wave A" },
  C: { kind: "fib_extension", idx: [0, 1, 2], what: "wave A projected from the end of B" },
  ABC_DONE: { kind: "fib_retracement", idx: [0, 3], what: "retracement of the whole correction" },
  X: { kind: "fib_retracement", idx: [0, 1], what: "retracement of wave W" },
  Y: { kind: "fib_extension", idx: [0, 1, 2], what: "wave W projected from the end of X" },
  WXY_DONE: { kind: "fib_retracement", idx: [0, 3], what: "retracement of the whole double three" },
  TRI_D: { kind: "fib_extension", idx: [1, 2, 3], what: "wave B projected from the end of C" },
  TRI_E: { kind: "fib_extension", idx: [2, 3, 4], what: "wave C projected from the end of D" },
  // the thrust runs against wave A: the extension measures A backwards (its end to its start) from the end of E
  TRI_DONE: { kind: "fib_extension", idx: [1, 0, 5], what: "the triangle's widest part (wave A) projected from the end of E" },
};

/** the drawing tool and how many of the count's points it takes, per pattern */
export function waveTool(c: Pick<EwCount, "family" | "pattern">): { kind: string; n: number; name: string } {
  if (c.family === "impulse") return { kind: "elliott_impulse", n: 6, name: "impulse" };
  if (c.pattern === "triangle") return { kind: "elliott_triangle", n: 6, name: "triangle" };
  if (c.pattern === "double_three") return { kind: "elliott_double_combo", n: 4, name: "double three" };
  return { kind: "elliott_correction", n: 4, name: "correction" };
}

export interface NewDrawing { kind: string; points: { t: number; p: number }[]; text: string | null }

/** The drawings "Draw on chart" creates: the wave pattern (Elliott impulse 0-5, correction 0-A-B-C, triangle
 *  0-A-B-C-D-E or double three 0-W-X-Y; a count still forming gives fewer points, which the tool draws as far as they
 *  go) and its Fibonacci tool. Both are ordinary, editable drawings once placed. */
export function countDrawings(c: Pick<EwCount, "setup" | "family" | "points"> & { pattern?: string }): NewDrawing[] {
  const pts = c.points.filter((p): p is EwPoint & { t: number } => p.t != null);
  if (pts.length !== c.points.length) return [];
  if (c.setup === "ABC_DONE" && pts.length === 9) {
    const anchors = pts.map(p => ({ t: p.t, p: p.price }));
    return [
      { kind: "elliott_impulse", points: anchors.slice(0, 6), text: null },
      { kind: "elliott_correction", points: anchors.slice(5), text: null },
      { kind: "fib_retracement", points: [anchors[5], anchors[8]], text: null },
    ];
  }
  const out: NewDrawing[] = [];
  const tool = waveTool({ family: c.family, pattern: c.pattern ?? "" });
  const wave = pts.slice(0, tool.n);
  if (wave.length >= 2) out.push({ kind: tool.kind, points: wave.map((p) => ({ t: p.t, p: p.price })), text: null });
  const f = FIB_FOR[c.setup];
  if (f && f.idx.every((i) => i < pts.length)) out.push({ kind: f.kind, points: f.idx.map((i) => ({ t: pts[i].t, p: pts[i].price })), text: null });
  return out;
}
