// D6: the Gann tools' settings, with TradingView's defaults (D0 V7). Gann box: price and time levels each 0, 0.25,
// 0.382, 0.5, 0.618, 0.75, 1; angles off; both backgrounds on. Gann square and square fixed: grid levels 0–5; fans
// 2x1, 1x1, 1x2 on (the others off); arcs 1x0 to 5x1 all on. Gann fan: 9 lines, all on. Settings live in the drawing's
// style; a drawing made before D6 has none and draws as it did.
import type { Drawing } from "./tools";
import type { Level } from "./levels";

export interface Named { name: string; on: boolean; color: string }
export const GANN_KINDS = new Set(["gann_box", "gann_square", "gann_square_fixed", "gann_fan"]);

const BOX_COLORS: Record<string, string> = { "0": "#787B86", "0.25": "#FF9800", "0.382": "#81C784", "0.5": "#4CAF50", "0.618": "#089981", "0.75": "#00BCD4", "1": "#787B86" };
const boxLevels = (): Level[] => [0, 0.25, 0.382, 0.5, 0.618, 0.75, 1].map((v) => ({ v, on: true, color: BOX_COLORS[String(v)] }));
const SQ_COLORS = ["#787B86", "#FF9800", "#4CAF50", "#089981", "#2962FF", "#787B86"];
const squareLevels = (): Level[] => [0, 1, 2, 3, 4, 5].map((v, i) => ({ v, on: true, color: SQ_COLORS[i] }));
const FAN_COLORS: Record<string, string> = { "8x1": "#F23645", "5x1": "#FF9800", "4x1": "#FF9800", "3x1": "#4CAF50", "2x1": "#089981", "1x1": "#2962FF",
  "1x2": "#089981", "1x3": "#4CAF50", "1x4": "#FF9800", "1x5": "#FF9800", "1x8": "#F23645" };
const SQUARE_FANS = ["8x1", "5x1", "4x1", "3x1", "2x1", "1x1", "1x2", "1x3", "1x4", "1x5", "1x8"];
const FAN_LINES = ["8x1", "4x1", "3x1", "2x1", "1x1", "1x2", "1x3", "1x4", "1x8"];
const ARCS = ["1x0", "1x1", "1.5x0", "2x0", "2x1", "3x0", "3x1", "4x0", "4x1", "5x0", "5x1"];
const ARC_COLORS = ["#FF9800", "#FF9800", "#4CAF50", "#4CAF50", "#089981", "#089981", "#2962FF", "#2962FF", "#9C27B0", "#9C27B0", "#E91E63"];

/** "PxT": P units of price for T units of time (Gann's notation). */
export const ratioOf = (name: string): [number, number] => { const [p, t] = name.split("x").map(Number); return [p, t]; };
/** An arc "AxB" has radius √(A² + B²) grid units. */
export const arcRadius = (name: string) => { const [a, b] = ratioOf(name); return Math.hypot(a, b); };

/** The settings a new Gann drawing starts with. */
export function newGannStyle(kind: string): Record<string, unknown> | null {
  if (kind === "gann_box") return { levels: boxLevels(), timeLevels: boxLevels(), angles: false, fillPrice: true, fillTime: true, bgOpacity: 0.1, showLabels: true };
  if (kind === "gann_square" || kind === "gann_square_fixed")
    return { levels: squareLevels(), fans: SQUARE_FANS.map((name) => ({ name, on: ["2x1", "1x1", "1x2"].includes(name), color: FAN_COLORS[name] })),
             arcs: ARCS.map((name, i) => ({ name, on: true, color: ARC_COLORS[i] })), fill: true, bgOpacity: 0.1, showLabels: true };
  if (kind === "gann_fan") return { fans: FAN_LINES.map((name) => ({ name, on: true, color: FAN_COLORS[name] })), showLabels: true };
  return null;
}

export interface GannSpec {
  legacy: boolean; levels: Level[]; timeLevels: Level[]; fans: Named[]; arcs: Named[];
  angles: boolean; fillPrice: boolean; fillTime: boolean; fill: boolean; opacity: number; showLabels: boolean;
}
/** How a Gann drawing is drawn: its settings, or (made before D6) `legacy` with the old look. */
export function gannSpec(d: Drawing): GannSpec {
  const s = d.style as unknown as Record<string, unknown>, legacy = !s.levels && !s.fans;
  return {
    legacy, levels: (s.levels as Level[]) ?? [], timeLevels: (s.timeLevels as Level[]) ?? (s.levels as Level[]) ?? [],
    fans: (s.fans as Named[]) ?? [], arcs: (s.arcs as Named[]) ?? [], angles: !!s.angles, fillPrice: s.fillPrice !== false, fillTime: s.fillTime !== false,
    fill: s.fill !== false, opacity: (s.bgOpacity as number | undefined) ?? 0.1, showLabels: s.showLabels !== false,
  };
}
export const gannColor = (d: Drawing, c?: string) => ((d.style as { oneColor?: boolean }).oneColor || !c ? d.style.color : c);
