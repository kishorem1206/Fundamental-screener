// The pure rules behind drawing on the chart, moved out of useDrawings.ts unchanged (D1, 7 Dec 2026) so they can be
// tested without a browser: where a click lands once the magnet has had its say, how a drag moves a drawing's points,
// and which drawings show on a timeframe. useDrawings.ts calls these exactly where the inline code used to be.
import { FREEHAND } from "./stroke";
import { normalizeTf, type ChartCandle } from "../chartApi";
import type { Mapper, Pt } from "./geometry";
import { hitTool, insideTool, type Drawing, type Env, type XY } from "./tools";
import { isPinned, visibleOn } from "./workflow";

export interface SnapPrefs { magnet: "off" | "weak" | "strong"; snapIndicators: boolean }
export const WEAK_MAGNET_PX = 14;

/** The candle time and price under the pointer, snapped by the magnet: weak within 14 px, strong always; to
 *  open/high/low/close of the candle there, or to an indicator line when that is on. */
export function snapPoint(m: Mapper | null, x: number, y: number, prefs: SnapPrefs, candles: ChartCandle[], indicatorLines: (t: number) => number[]): Pt | null {
  if (!m) return null;
  const t0 = m.fromX(x), p0 = m.fromY(y);
  if (t0 === null || p0 === null) return null;
  const t = m.snap(t0);
  if (prefs.magnet === "off") return { t, p: p0 };
  const c = candles.find((k) => k.t === t);
  const levels = [...(c ? [c.o, c.h, c.l, c.c] : []), ...(prefs.snapIndicators ? indicatorLines(t) : [])];
  let best: number | null = null, bestD = Infinity;
  for (const v of levels) { const vy = m.toY(v); if (vy === null) continue; const dd = Math.abs(vy - y); if (dd < bestD) { bestD = dd; best = v; } }
  return best !== null && (prefs.magnet === "strong" || bestD <= WEAK_MAGNET_PX) ? { t, p: best } : { t, p: p0 };
}

/** A point of a freehand stroke: exactly under the pointer, not on a candle and not pulled by the magnet. */
export function freePoint(m: Mapper | null, x: number, y: number): Pt | null {
  const t = m?.fromXFine(x) ?? null, p = m?.fromY(y) ?? null;
  return t === null || p === null ? null : { t, p };
}

/** The points of a drawing being dragged. `handle` null moves the whole drawing by (dx, dy) pixels; otherwise that
 *  point goes to `snapped` (a horizontal line keeps its time, a vertical line its price). */
export function dragPoints(m: Mapper, kind: string, orig: Pt[], handle: number | null, dx: number, dy: number, snapped: Pt | null, pane: { W: number; H: number } = { W: 0, H: 0 }): Pt[] {
  // text fixed to the window: its point is a fraction of the pane, and stays inside it
  if (isPinned(kind)) return pane.W && pane.H ? orig.map((q) => ({ t: Math.max(0, Math.min(1, q.t + dx / pane.W)), p: Math.max(0, Math.min(1, q.p + dy / pane.H)) })) : orig;
  // a position with its width handle (D7): target and stop move in price only; the width handle moves the right edge;
  // the entry moves the left edge and the entry price, and the width handle stays on the entry line
  if ((kind === "long_position" || kind === "short_position") && orig.length >= 4 && handle !== null && snapped) {
    const [en, tg, st, wd] = orig;
    if (handle === 1) return [en, { t: tg.t, p: snapped.p }, st, wd];
    if (handle === 2) return [en, tg, { t: st.t, p: snapped.p }, wd];
    if (handle === 3) { const t = snapped.t > en.t ? snapped.t : wd.t; return [en, { ...tg, t }, { ...st, t }, { t, p: en.p }]; }
    const t = snapped.t < wd.t ? snapped.t : en.t;
    return [{ t, p: snapped.p }, tg, st, { t: wd.t, p: snapped.p }];
  }
  const keepT = kind === "hline" || kind === "horizontal_ray", keepP = kind === "vline";
  if (handle !== null) {
    const p = snapped as Pt;
    return orig.map((q, i) => (i === handle ? (keepT && kind === "hline" ? { t: q.t, p: p.p } : keepP ? { t: p.t, p: q.p } : p) : q));
  }
  return orig.map((q) => {
    const qx = m.toX(q.t), qy = m.toY(q.p);
    const t = qx === null ? q.t : ((FREEHAND.has(kind) ? m.fromXFine(qx + dx) : m.fromX(qx + dx)) ?? q.t), p = qy === null ? q.p : (m.fromY(qy + dy) ?? q.p);
    return { t: kind === "hline" ? q.t : t, p: keepP ? q.p : p };
  });
}

/** Shown on this timeframe: "all", or the one timeframe it was made for; and within its interval ranges, when it has them. */
export const onTimeframe = (d: Drawing, tf: string) => (d.tf_scope === "all" || normalizeTf(d.tf_scope) === tf) && visibleOn(d, tf);

/** The drawings in scope on a timeframe; during replay (`cutoff`), not those that start after the replay point. */
export function inScope(all: Drawing[], tf: string, cutoff: number | null): Drawing[] {
  return all.filter((d) => onTimeframe(d, tf) && (cutoff === null || !d.points.length || isPinned(d.kind) || Math.min(...d.points.map((p) => p.t)) <= cutoff));
}

/** What is drawn: nothing on price-built chart types or with "hide drawings"; positions left out with "hide positions". */
export function visibleDrawings(scoped: Drawing[], o: { hideAll: boolean; hideDrawings: boolean; hidePositions: boolean }, positionKinds: string[]): Drawing[] {
  return o.hideAll || o.hideDrawings ? [] : o.hidePositions ? scoped.filter((d) => !positionKinds.includes(d.kind)) : scoped;
}

/** The drawing under the pointer: the front-most (highest z) of those whose geometry is hit. */
export function pickAt(drawings: Drawing[], e: Env, xyOf: (d: Drawing) => XY[], x: number, y: number): Drawing | undefined {
  // the one painted on top wins: higher z first, and among equals the later in the list
  return [...drawings].reverse().sort((a, b) => (b.style.z ?? 0) - (a.style.z ?? 0)).find((d) => hitTool(d, e, xyOf(d), x, y));
}

/** The filled shape under the pointer when no outline is: a click selects it, and once selected it can be dragged from inside
 *  (dragging inside an unselected shape still pans the chart). */
export const pickInside = (drawings: Drawing[], e: Env, xyOf: (d: Drawing) => XY[], x: number, y: number): Drawing | undefined =>
  [...drawings].reverse().sort((a, b) => (b.style.z ?? 0) - (a.style.z ?? 0)).find((d) => insideTool(d, e, xyOf(d), x, y));

/** Drawings the pointer can pick on a timeframe (hidden ones can't be picked). */
export const pickable = (all: Drawing[], tf: string) => all.filter((d) => !d.style.hidden && onTimeframe(d, tf));

const ANGLE_TOOLS = new Set(["trendline", "ray", "extended_line", "info_line", "trend_angle", "arrow", "arrow_marker"]);
const SQUARE_TOOLS = new Set(["rect", "ellipse", "fib_circles", "circle"]);
/** Shift while drawing (TradingView, D4): line tools snap to 45° steps; rectangles, ellipses and Fib circles become
 *  square (round) on screen. `anchor` is the fixed point, `p` the one under the pointer. */
export function constrain(kind: string, m: Mapper, anchor: Pt, p: Pt): Pt {
  const ax = m.toX(anchor.t), ay = m.toY(anchor.p), px = m.toX(p.t), py = m.toY(p.p);
  if (ax === null || ay === null || px === null || py === null) return p;
  let x = px, y = py;
  if (ANGLE_TOOLS.has(kind)) {
    const len = Math.hypot(px - ax, py - ay), step = Math.PI / 4, ang = Math.round(Math.atan2(py - ay, px - ax) / step) * step;
    x = ax + len * Math.cos(ang); y = ay + len * Math.sin(ang);
  } else if (SQUARE_TOOLS.has(kind)) {
    const side = Math.max(Math.abs(px - ax), Math.abs(py - ay));
    x = ax + Math.sign(px - ax || 1) * side; y = ay + Math.sign(py - ay || 1) * side;
  } else return p;
  // time comes back from x unrounded (between candles is fine: F1) so the angle holds exactly
  const t = m.fromX(x) === null ? p.t : timeAtX(m, x, anchor.t, ax), pr = m.fromY(y);
  return { t, p: pr ?? p.p };
}
/** The time at pixel x, interpolated (fromX rounds to a candle, which would bend a 45° line). */
function timeAtX(m: Mapper, x: number, t0: number, x0: number): number {
  const t1 = m.fromX(x0 + 10) ?? t0, x1 = m.toX(t1) ?? x0 + 10;
  return x1 === x0 ? t0 : t0 + (t1 - t0) * (x - x0) / (x1 - x0);
}
