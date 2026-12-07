// Level sets for the Fibonacci tools, pitchforks and pitchfan (D5, G7): each level's value, whether it's on and its
// colour, kept in the drawing's style (`style.levels`; the Fib speed fan also `style.timeLevels`), with TradingView's
// defaults (docs/development/D0_TRADINGVIEW_VERIFICATION.md V3, V7). A drawing made before D5 has no `style.levels`: it
// is read as a legacy set (its typed levels or the old built-in list, one colour, its old extend and label look), so
// it draws exactly as it did.
import type { Drawing } from "./tools";
import { styleX } from "./settings";

export interface Level { v: number; on: boolean; color?: string }
export interface LevelSpec {
  levels: Level[];             // all levels; draw the ones `on`
  oneColor: boolean;           // every level in the line colour
  fill: boolean; fillOpacity: number;
  extendLeft: boolean; extendRight: boolean;
  reverse: boolean;
  showPrices: boolean; showLevels: boolean; asPercent: boolean;
  labelsAt: "left" | "center" | "right";
  legacy: boolean;
}

const C: Record<string, string> = {
  "0": "#787B86", "0.236": "#F23645", "0.382": "#FF9800", "0.5": "#4CAF50", "0.618": "#089981", "0.786": "#00BCD4", "1": "#787B86",
  "1.272": "#FF9800", "1.414": "#F23645", "1.618": "#2962FF", "2": "#089981", "2.272": "#FF9800", "2.414": "#4CAF50", "2.618": "#F23645",
  "3": "#9C27B0", "3.272": "#00BCD4", "3.414": "#2962FF", "3.618": "#9C27B0", "4": "#4CAF50", "4.236": "#E91E63", "4.272": "#FF9800",
  "4.414": "#2962FF", "4.618": "#089981", "4.764": "#F23645",
  "0.25": "#ffb74d", "0.75": "#00bcd4", "1.5": "#9c27b0", "1.75": "#e91e63", "1.382": "#FF9800", "2.382": "#4CAF50",
};
const col = (v: number) => C[String(v)] ?? "#787B86";
const set = (vals: number[], on: number[]) => vals.map((v) => ({ v, on: on.includes(v), color: col(v) }));
const FIB24 = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1, 1.618, 2.618, 3.618, 4.236, 1.272, 1.414, 2.272, 2.414, 2, 3, 3.272, 3.414, 4, 4.272, 4.414, 4.618, 4.764];
const CIRCLES = [0.236, 0.382, 0.5, 0.618, 0.786, 1, 1.618, 2.618, 3.618, 4.236, 4.618];
const FORK = [0.25, 0.382, 0.5, 0.618, 0.75, 1, 1.5, 1.75, 2];
const FORK_COLORS: Record<string, string> = { "0.25": "#ffb74d", "0.382": "#81c784", "0.5": "#089981", "0.618": "#089981", "0.75": "#00bcd4", "1": "#2962FF", "1.5": "#9c27b0", "1.75": "#e91e63", "2": "#F77C80" };
const forkSet = () => FORK.map((v) => ({ v, on: v === 0.5 || v === 1, color: FORK_COLORS[String(v)] }));
const SPEED = [0, 0.25, 0.382, 0.5, 0.618, 0.75, 1];

export const PITCHFORKS = ["pitchfork", "schiff_pitchfork", "modified_schiff_pitchfork", "inside_pitchfork"];
/** TradingView's defaults per tool (D0 V3, V7): levels, and fill / extend / label settings. */
export const LEVEL_DEFAULTS: Record<string, { levels: () => Level[]; timeLevels?: () => Level[]; fill: boolean; labelsAt: LevelSpec["labelsAt"] }> = {
  fib_retracement: { levels: () => set(FIB24, [0, 0.382, 0.5, 0.618, 1]), fill: false, labelsAt: "right" },
  fib_extension: { levels: () => set(FIB24, [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1]), fill: false, labelsAt: "right" },
  fib_channel: { levels: () => set(FIB24, [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1, 1.618, 2.618, 3.618, 4.236]), fill: true, labelsAt: "left" },
  fib_time_zone: { levels: () => set([0, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89], [0, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89]), fill: false, labelsAt: "right" },
  trend_fib_time: { levels: () => set([0, 0.382, 0.5, 0.618, 1, 1.382, 1.618, 2, 2.382, 2.618, 3], [0, 0.382, 0.618, 1, 1.382, 1.618, 2, 2.382, 2.618, 3]), fill: true, labelsAt: "right" },
  fib_circles: { levels: () => set(CIRCLES, CIRCLES), fill: true, labelsAt: "center" },
  fib_speed_arcs: { levels: () => set(CIRCLES, CIRCLES), fill: true, labelsAt: "center" },
  fib_wedge: { levels: () => set(CIRCLES, [0.236, 0.382, 0.5, 0.618, 0.786, 1]), fill: true, labelsAt: "center" },
  fib_speed_fan: { levels: () => set(SPEED, SPEED), timeLevels: () => set(SPEED, SPEED), fill: true, labelsAt: "center" },
  pitchfan: { levels: forkSet, fill: true, labelsAt: "center" },
  ...Object.fromEntries(PITCHFORKS.map((k) => [k, { levels: forkSet, fill: true, labelsAt: "center" as const }])),
};
export const LEVEL_KINDS = new Set(Object.keys(LEVEL_DEFAULTS));

/** The built-in lists before D5, and the look those drawings had. */
const LEGACY: Record<string, number[]> = {
  fib_retracement: [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1], fib_extension: [0, 0.618, 1, 1.272, 1.618, 2, 2.618],
  fib_channel: [0, 0.382, 0.5, 0.618, 1, 1.618, 2.618], fib_time_zone: [0, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89],
  trend_fib_time: [0, 0.382, 0.5, 0.618, 1, 1.382, 1.618, 2, 2.618, 4.236], fib_circles: [0.236, 0.382, 0.5, 0.618, 0.786, 1, 1.618, 2.618],
  fib_speed_arcs: [0.236, 0.382, 0.5, 0.618, 0.786, 1], fib_wedge: [0.236, 0.382, 0.5, 0.618, 0.786, 1], fib_speed_fan: [0.25, 0.382, 0.5, 0.618, 0.75],
  pitchfan: [0, 0.382, 0.5, 0.618, 1],
};
/** Levels typed before D5 (comma-separated in the text box); blanks skipped. */
export function typedLevels(text: string | null | undefined): number[] {
  return (text ?? "").split(/[,\s]+/).filter((x) => x.trim() !== "").map(Number).filter((x) => Number.isFinite(x) && x >= -10 && x <= 100);
}

/** How a drawing's levels are drawn. */
export function levelSpec(d: Drawing): LevelSpec {
  const s = styleX(d) as ReturnType<typeof styleX> & Record<string, unknown>, def = LEVEL_DEFAULTS[d.kind];
  const stored = s.levels as Level[] | undefined;
  if (stored) {
    return { levels: stored, oneColor: !!s.oneColor, fill: (s.fill as boolean | undefined) ?? def?.fill ?? false, fillOpacity: (s.bgOpacity as number | undefined) ?? 0.2,
             extendLeft: !!s.extendLeft, extendRight: !!s.extendRight, reverse: !!s.reverse, showPrices: s.showPrices !== false,
             showLevels: s.showLevels !== false, asPercent: !!s.asPercent, labelsAt: (s.labelsAt as LevelSpec["labelsAt"]) ?? def?.labelsAt ?? "left", legacy: false };
  }
  // before D5: the typed list or the old built-in one, all on, one colour; the old look per tool
  const typed = typedLevels(d.text), vals = typed.length ? typed : LEGACY[d.kind] ?? [];
  const retr = d.kind === "fib_retracement" || d.kind === "fib_extension";
  return { levels: PITCHFORKS.includes(d.kind) ? [{ v: 1, on: true }] : vals.map((v) => ({ v, on: true })), oneColor: true,
           fill: PITCHFORKS.includes(d.kind) ? s.fill !== false : false, fillOpacity: 0.08,
           extendLeft: d.kind === "fib_channel", extendRight: retr || d.kind === "fib_channel", reverse: false, showPrices: retr,
           showLevels: true, asPercent: retr, labelsAt: "left", legacy: true };
}
export const timeLevelsOf = (d: Drawing): Level[] | null => ((d.style as unknown as Record<string, unknown>).timeLevels as Level[] | undefined) ?? null;

/** A level's colour: its own, or the line colour when "use one colour" is on. */
export const levelColor = (d: Drawing, spec: LevelSpec, l: Level) => (spec.oneColor || !l.color ? d.style.color : l.color);

/** A level's label: "0.618", "61.8%" and/or the price, as chosen. */
export function levelLabel(spec: LevelSpec, v: number, price?: number): string {
  const lv = spec.showLevels ? (spec.asPercent ? `${(v * 100).toFixed(1)}%` : `${v}`) : "";
  const pr = spec.showPrices && price !== undefined ? price.toLocaleString("en-IN", { maximumFractionDigits: 2, minimumFractionDigits: 2 }) : "";
  if (spec.legacy) return [lv, pr].filter(Boolean).join("  ");
  return lv && pr ? `${lv} (${pr})` : lv || pr;
}

/** The settings a new drawing starts with (TradingView's defaults). */
export function newLevelStyle(kind: string): Record<string, unknown> | null {
  const def = LEVEL_DEFAULTS[kind];
  if (!def) return null;
  return { levels: def.levels(), ...(def.timeLevels ? { timeLevels: def.timeLevels() } : {}), fill: def.fill, bgOpacity: 0.2, labelsAt: def.labelsAt };
}
