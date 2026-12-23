// The drawing tools (W3), one registry entry each: how many points it takes, its geometry (used for drawing and for
// hit-testing), how it is drawn, and its default text. Points are candle time and price; nothing is stored as pixels.
// W4 added pitchforks, the rest of Fibonacci, Gann, patterns, Elliott waves, cycles, forecasting and volume-based tools.
import type { ChartCandle } from "../chartApi";
import type { Mapper, Pt } from "./geometry";
import { distToSegment } from "./geometry";
import { measure } from "./measure";
import { bgOf, fontOf, lineEnds, rgba as rgbaS, styleX } from "./settings";
import { copyBars, forecastStatus, positionStats, regressionOf, type BarsMode, type PositionInputs, type Source } from "./forecast";
import { arcRadius, gannColor, gannSpec, ratioOf, type GannSpec } from "./gann";
import { smoothPath } from "./stroke";
import { levelColor, levelLabel, levelSpec, timeLevelsOf, type Level, type LevelSpec } from "./levels";

export interface Style { color: string; width?: number; dash?: boolean; fill?: boolean; size?: number; hidden?: boolean; z?: number }
export interface Drawing { id: string; stock_id: string; tf_scope: string; kind: string; points: Pt[]; style: Style; text?: string | null; locked: boolean; version: number }
export type XY = [number, number];
export interface Env { m: Mapper; W: number; H: number; candles: ChartCandle[]; xy: (p: Pt) => XY | null; images: Map<string, HTMLImageElement>; redraw: () => void;
  /** the selected drawing's id (a pin shows its note only when selected, D3) */
  selected?: string | null }
export interface Geom { segs: [number, number, number, number][]; boxes: [number, number, number, number][]; circles: [number, number, number][] }
export interface Tool {
  kind: string; label: string; group: string; key?: string;
  need: number;                 // points to place; 0 = drag (brushes); -1 = until double-click or Enter (path, polyline)
  text?: string;                // tools that carry text get this default and a text box when selected
  color?: string; width?: number;
  /** Expands the clicked points into the stored ones (positions: entry → entry, target, stop). */
  build?: (pts: Pt[], e: { candles: ChartCandle[]; screen?: BuildScreen }) => Pt[];
  geom: (d: Drawing, e: Env, P: XY[]) => Geom;
  render: (ctx: CanvasRenderingContext2D, d: Drawing, e: Env, P: XY[]) => void;
}

export const FIB_RET = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1];
export const FIB_EXT = [0, 0.618, 1, 1.272, 1.618, 2, 2.618];
const fmt = (x: number, d = 2) => x.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d });
export function rgba(c: string, a: number) {
  const m = c.replace("#", "").match(/.{2}/g);
  return c.startsWith("#") && m && m.length >= 3 ? `rgba(${parseInt(m[0], 16)}, ${parseInt(m[1], 16)}, ${parseInt(m[2], 16)}, ${a})` : c;
}
const G = (): Geom => ({ segs: [], boxes: [], circles: [] });
const seg = (g: Geom, a: XY, b: XY) => { g.segs.push([a[0], a[1], b[0], b[1]]); return g; };
const poly = (g: Geom, pts: XY[], closed = false) => { pts.forEach((p, i) => i && seg(g, pts[i - 1], p)); if (closed && pts.length > 2) seg(g, pts[pts.length - 1], pts[0]); return g; };
const box = (g: Geom, x: number, y: number, w: number, h: number) => { g.boxes.push([Math.min(x, x + w), Math.min(y, y + h), Math.abs(w), Math.abs(h)]); return g; };
const line = (ctx: CanvasRenderingContext2D, a: XY, b: XY) => { ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke(); };
const path = (ctx: CanvasRenderingContext2D, pts: XY[], closed = false) => { ctx.beginPath(); pts.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]))); if (closed) ctx.closePath(); };
const label = (ctx: CanvasRenderingContext2D, txt: string, x: number, y: number, align: CanvasTextAlign = "left") => { ctx.textAlign = align; ctx.fillText(txt, x, y); };
/** The point where the ray from a through b leaves the pane (both = also backwards). */
function extend(a: XY, b: XY, W: number, H: number): XY {
  const dx = b[0] - a[0], dy = b[1] - a[1];
  if (Math.abs(dx) < 1e-6) return [b[0], dy > 0 ? H : 0];
  const k = ((dx > 0 ? W : 0) - a[0]) / dx;
  return [a[0] + dx * k, a[1] + dy * k];
}
function tag(ctx: CanvasRenderingContext2D, lines: string[], x: number, y: number, col: string, W: number, H: number) {
  ctx.font = "11px sans-serif";
  const w = Math.max(...lines.map((l) => ctx.measureText(l).width)) + 12, h = 15 * lines.length + 6;
  const bx = Math.max(0, Math.min(x, W - w)), by = Math.max(0, Math.min(y, H - h));
  ctx.fillStyle = "rgba(15, 23, 42, 0.88)"; ctx.fillRect(bx, by, w, h);
  ctx.strokeStyle = col; ctx.lineWidth = 1; ctx.strokeRect(bx, by, w, h);
  ctx.fillStyle = "#e2e8f0"; lines.forEach((l, i) => label(ctx, l, bx + 6, by + 15 + i * 15));
  return [bx, by, w, h] as const;
}
/** A rounded, filled label with white centred text (TradingView's position stats); `above` puts it above y. */
function pill(ctx: CanvasRenderingContext2D, lines: string[], cx: number, y: number, above: boolean, bg: string, W: number, H: number) {
  ctx.save(); ctx.font = "13px sans-serif";
  const w = Math.max(...lines.map((l) => ctx.measureText(l).width)) + 16, h = 17 * lines.length + 8, r = 5;
  const x = Math.max(0, Math.min(cx - w / 2, W - w)), top = Math.max(0, Math.min(above ? y - h : y, H - h));
  ctx.fillStyle = bg; ctx.beginPath(); ctx.moveTo(x + r, top); ctx.arcTo(x + w, top, x + w, top + h, r); ctx.arcTo(x + w, top + h, x, top + h, r);
  ctx.arcTo(x, top + h, x, top, r); ctx.arcTo(x, top, x + w, top, r); ctx.closePath(); ctx.fill();
  ctx.fillStyle = "#ffffff"; lines.forEach((l, i) => label(ctx, l, x + w / 2, top + 17 + i * 17, "center"));
  ctx.restore();
  return [top, h] as const;
}
function bubble(ctx: CanvasRenderingContext2D, txt: string, x: number, y: number, col: string, fill = true) {
  ctx.font = "12px sans-serif";
  const rows = (txt || " ").split("\n"), w = Math.max(...rows.map((r) => ctx.measureText(r).width)) + 14, h = 16 * rows.length + 8;
  ctx.fillStyle = fill ? rgba(col, 0.9) : "rgba(15,23,42,0.88)"; ctx.strokeStyle = col;
  ctx.beginPath(); ctx.roundRect(x, y - h, w, h, 6); ctx.fill(); ctx.stroke();
  ctx.fillStyle = fill ? "#0b1220" : "#e2e8f0"; rows.forEach((r, i) => label(ctx, r, x + 7, y - h + 16 + i * 16));
  return [x, y - h, w, h] as const;
}
/** Bars between two times and calendar days, from the candles in memory. */
function span(e: Env, t0: number, t1: number) {
  const lo = Math.min(t0, t1), hi = Math.max(t0, t1);
  return { bars: e.candles.filter((c) => c.t > lo && c.t <= hi).length, days: Math.round((hi - lo) / 86400) };
}
/** Least-squares line through closes between two times, ± 2 standard deviations. */
export function regression(cands: ChartCandle[], t0: number, t1: number) {
  const pts = cands.filter((c) => c.t >= Math.min(t0, t1) && c.t <= Math.max(t0, t1));
  if (pts.length < 2) return null;
  const n = pts.length, xs = pts.map((_, i) => i), ys = pts.map((c) => c.c);
  const mx = xs.reduce((a, b) => a + b) / n, my = ys.reduce((a, b) => a + b) / n;
  const slope = xs.reduce((s, x, i) => s + (x - mx) * (ys[i] - my), 0) / xs.reduce((s, x) => s + (x - mx) ** 2, 0);
  const icpt = my - slope * mx;
  const sd = Math.sqrt(ys.reduce((s, y, i) => s + (y - (icpt + slope * xs[i])) ** 2, 0) / n);
  return { start: { t: pts[0].t, p: icpt }, end: { t: pts[n - 1].t, p: icpt + slope * (n - 1) }, sd };
}
function quad(a: XY, c: XY, b: XY, n = 24): XY[] {
  return Array.from({ length: n + 1 }, (_, i) => { const t = i / n, u = 1 - t; return [u * u * a[0] + 2 * u * t * c[0] + t * t * b[0], u * u * a[1] + 2 * u * t * c[1] + t * t * b[1]] as XY; });
}
function cubic(a: XY, c1: XY, c2: XY, b: XY, n = 32): XY[] {
  return Array.from({ length: n + 1 }, (_, i) => { const t = i / n, u = 1 - t; return [u ** 3 * a[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t ** 3 * b[0], u ** 3 * a[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t ** 3 * b[1]] as XY; });
}
function arrowHead(ctx: CanvasRenderingContext2D, from: XY, to: XY, size = 10) {
  const ang = Math.atan2(to[1] - from[1], to[0] - from[0]);
  ctx.beginPath(); ctx.moveTo(to[0], to[1]);
  ctx.lineTo(to[0] - size * Math.cos(ang - 0.4), to[1] - size * Math.sin(ang - 0.4));
  ctx.lineTo(to[0] - size * Math.cos(ang + 0.4), to[1] - size * Math.sin(ang + 0.4));
  ctx.closePath(); ctx.fill();
}
const two = (P: XY[]) => P.length >= 2;

// ── the tools ─────────────────────────────────────────────────────────────────────────────────────────────────────
const T: Tool[] = [
  // Lines
  // the line family's ends come from its extend settings (lineEnds: none for a trendline, right for a ray, both for an
  // extended line, unless the user changed them in the settings, D2)
  { kind: "trendline", label: "Trendline", group: "lines", key: "⌥T", need: 2,
    geom: (d, e, P) => (two(P) ? seg(G(), ...lineEnds(d, P[0], P[1], e.W, e.H)) : G()), render: (ctx, d, e, P) => { if (two(P)) line(ctx, ...lineEnds(d, P[0], P[1], e.W, e.H)); } },
  { kind: "ray", label: "Ray", group: "lines", need: 2,
    geom: (d, e, P) => (two(P) ? seg(G(), ...lineEnds(d, P[0], P[1], e.W, e.H)) : G()), render: (ctx, d, e, P) => { if (two(P)) line(ctx, ...lineEnds(d, P[0], P[1], e.W, e.H)); } },
  { kind: "info_line", label: "Info line", group: "lines", need: 2,
    geom: (d, e, P) => (two(P) ? seg(G(), ...lineEnds(d, P[0], P[1], e.W, e.H)) : G()),
    render: (ctx, d, e, P) => {
      if (!two(P)) return;
      line(ctx, ...lineEnds(d, P[0], P[1], e.W, e.H));
      // its numbers are the shared line stats (settings.ts), every one on and always shown by default (D4)
    } },
  { kind: "extended_line", label: "Extended line", group: "lines", need: 2,
    geom: (d, e, P) => (two(P) ? seg(G(), ...lineEnds(d, P[0], P[1], e.W, e.H)) : G()),
    render: (ctx, d, e, P) => { if (two(P)) line(ctx, ...lineEnds(d, P[0], P[1], e.W, e.H)); } },
  { kind: "trend_angle", label: "Trend angle", group: "lines", need: 2,
    geom: (d, e, P) => (two(P) ? seg(G(), ...lineEnds(d, P[0], P[1], e.W, e.H)) : G()),
    render: (ctx, d, e, P) => {
      if (!two(P)) return;
      line(ctx, ...lineEnds(d, P[0], P[1], e.W, e.H));
      const len = Math.hypot(P[1][0] - P[0][0], P[1][1] - P[0][1]), ang = Math.atan2(P[1][1] - P[0][1], P[1][0] - P[0][0]);
      ctx.save(); ctx.setLineDash([4, 3]); line(ctx, P[0], [P[0][0] + len * 0.6, P[0][1]]); ctx.restore();
      ctx.beginPath(); ctx.arc(P[0][0], P[0][1], 30, Math.min(0, ang), Math.max(0, ang)); ctx.stroke();
      ctx.font = "11px sans-serif"; label(ctx, `${(-ang * 180 / Math.PI).toFixed(1)}°`, P[0][0] + 36, P[0][1] - 4);
    } },
  { kind: "hline", label: "Horizontal line", group: "lines", key: "⌥H", need: 1,
    geom: (_d, e, P) => seg(G(), [0, P[0][1]], [e.W, P[0][1]]),
    render: (ctx, d, e, P) => { line(ctx, [0, P[0][1]], [e.W, P[0][1]]); ctx.font = "11px sans-serif"; label(ctx, fmt(d.points[0].p), e.W - 4, P[0][1] - 3, "right"); } },
  { kind: "horizontal_ray", label: "Horizontal ray", group: "lines", key: "⌥J", need: 1,
    geom: (_d, e, P) => seg(G(), P[0], [e.W, P[0][1]]),
    render: (ctx, d, e, P) => { line(ctx, P[0], [e.W, P[0][1]]); ctx.font = "11px sans-serif"; label(ctx, fmt(d.points[0].p), P[0][0] + 4, P[0][1] - 3); } },
  { kind: "vline", label: "Vertical line", group: "lines", key: "⌥V", need: 1,
    geom: (_d, e, P) => seg(G(), [P[0][0], 0], [P[0][0], e.H]), render: (ctx, _d, e, P) => line(ctx, [P[0][0], 0], [P[0][0], e.H]) },
  { kind: "crossline", label: "Crossline", group: "lines", key: "⌥C", need: 1,
    geom: (_d, e, P) => seg(seg(G(), [0, P[0][1]], [e.W, P[0][1]]), [P[0][0], 0], [P[0][0], e.H]),
    render: (ctx, _d, e, P) => { line(ctx, [0, P[0][1]], [e.W, P[0][1]]); line(ctx, [P[0][0], 0], [P[0][0], e.H]); } },

  // Channels
  { kind: "channel", label: "Parallel channel", group: "channels", need: 3,
    geom: (d, e, P) => {
      const g = G(); if (!two(P)) return g; seg(g, P[0], P[1]);
      if (d.points[2]) { const q = parallel(d, e); if (q) seg(g, q[0], q[1]); }
      return g;
    },
    render: (ctx, d, e, P) => {
      if (!two(P)) return; line(ctx, P[0], P[1]);
      const q = d.points[2] ? parallel(d, e) : null;
      if (q) { line(ctx, q[0], q[1]); ctx.fillStyle = bgOf(d, 0.08); path(ctx, [P[0], P[1], q[1], q[0]], true); ctx.fill(); }
    } },
  { kind: "regression", label: "Regression trend", group: "channels", need: 2,
    geom: (d, e) => { const g = G(); for (const q of regLines(d, e)) seg(g, q.a, q.b); return g; },
    render: (ctx, d, e) => {
      if (!d.points[1]) return;
      const qs = regLines(d, e), o = regOpts(d);
      const up = qs.find((q) => q.k === "upper"), lo = qs.find((q) => q.k === "lower");
      if (up && lo && o.fill) { ctx.fillStyle = bgOf(d, 0.08); path(ctx, [up.a, up.b, lo.b, lo.a], true); ctx.fill(); }
      for (const q of qs) { ctx.globalAlpha = q.k === "base" ? 1 : 0.6; line(ctx, q.a, q.b); ctx.globalAlpha = 1; }
      const r = regressionOf(e.candles, d.points[0].t, d.points[1].t, o.source), at = lo ?? qs[0];
      if (r && o.pearson && at) { ctx.save(); ctx.font = "11px sans-serif"; ctx.fillStyle = d.style.color; label(ctx, `R ${r.r.toFixed(3)}`, (at.a[0] + at.b[0]) / 2, Math.max(at.a[1], at.b[1]) + 14, "center"); ctx.restore(); }
    } },
  { kind: "flat_channel", label: "Flat top/bottom", group: "channels", need: 3,
    geom: (d, e, P) => {
      const g = G(); if (!two(P)) return g; seg(g, P[0], P[1]);
      const y = d.points[2] ? e.m.toY(d.points[2].p) : null; if (y !== null) seg(g, [P[0][0], y], [P[1][0], y]);
      return g;
    },
    render: (ctx, d, e, P) => {
      if (!two(P)) return; line(ctx, P[0], P[1]);
      const y = d.points[2] ? e.m.toY(d.points[2].p) : null;
      if (y !== null) { line(ctx, [P[0][0], y], [P[1][0], y]); ctx.fillStyle = bgOf(d, 0.08); path(ctx, [P[0], P[1], [P[1][0], y], [P[0][0], y]], true); ctx.fill(); }
    } },
  // TradingView's disjoint channel (D0 V4): 3 points; the second line starts at the first point's time, at the third
  // point's price, with the mirror-image slope of the first (a symmetric wedge). Drawings saved with 4 free points
  // (before D3) keep their two independent lines.
  { kind: "disjoint_channel", label: "Disjoint channel", group: "channels", need: 3,
    geom: (_d, _e, P) => { const g = G(); const q = disjoint(P); if (two(P)) seg(g, P[0], P[1]); if (q) seg(g, q[0], q[1]); return g; },
    render: (ctx, d, _e, P) => {
      if (two(P)) line(ctx, P[0], P[1]);
      const q = disjoint(P);
      if (q) { line(ctx, q[0], q[1]); ctx.fillStyle = bgOf(d, 0.08); path(ctx, [P[0], P[1], q[1], q[0]], true); ctx.fill(); }
    } },

  // Measurers
  { kind: "price_range", label: "Price range", group: "measure", need: 2,
    geom: (_d, _e, P) => (two(P) ? box(G(), P[0][0], P[0][1], P[1][0] - P[0][0], P[1][1] - P[0][1]) : G()),
    render: (ctx, d, e, P) => {
      if (!two(P)) return;
      const dp = d.points[1].p - d.points[0].p, col = dp >= 0 ? "#22c55e" : "#ef4444", mx = (P[0][0] + P[1][0]) / 2;
      ctx.fillStyle = rgba(col, 0.12); ctx.fillRect(P[0][0], P[0][1], P[1][0] - P[0][0], P[1][1] - P[0][1]);
      ctx.strokeStyle = col; ctx.fillStyle = col; line(ctx, [mx, P[0][1]], [mx, P[1][1]]); arrowHead(ctx, [mx, P[0][1]], [mx, P[1][1]], 8);
      tag(ctx, [`${dp >= 0 ? "+" : ""}${fmt(dp)} (${dp >= 0 ? "+" : ""}${(dp / d.points[0].p * 100).toFixed(2)}%)`], mx + 6, Math.min(P[0][1], P[1][1]) - 24, col, e.W, e.H);
    } },
  { kind: "date_range", label: "Date range", group: "measure", need: 2,
    geom: (_d, _e, P) => (two(P) ? box(G(), P[0][0], P[0][1], P[1][0] - P[0][0], P[1][1] - P[0][1]) : G()),
    render: (ctx, d, e, P) => {
      if (!two(P)) return;
      const s = span(e, d.points[0].t, d.points[1].t), my = (P[0][1] + P[1][1]) / 2, col = "#38bdf8";
      ctx.fillStyle = rgba(col, 0.12); ctx.fillRect(P[0][0], P[0][1], P[1][0] - P[0][0], P[1][1] - P[0][1]);
      ctx.strokeStyle = col; ctx.fillStyle = col; line(ctx, [P[0][0], my], [P[1][0], my]); arrowHead(ctx, [P[0][0], my], [P[1][0], my], 8);
      tag(ctx, [`${s.bars} bars, ${s.days} days`], Math.min(P[0][0], P[1][0]), Math.max(P[0][1], P[1][1]) + 4, col, e.W, e.H);
    } },
  { kind: "measure", label: "Date and price range", group: "measure", need: 2, color: "#22c55e",
    geom: (_d, _e, P) => (two(P) ? box(G(), P[0][0], P[0][1], P[1][0] - P[0][0], P[1][1] - P[0][1]) : G()),
    render: (ctx, d, e, P) => {
      if (!two(P)) return;
      const mm = measure(e.candles, d.points[0], d.points[1]);
      const up = mm.priceChange >= 0, c = up ? "#22c55e" : "#ef4444";
      ctx.fillStyle = rgba(c, 0.12); ctx.fillRect(P[0][0], P[0][1], P[1][0] - P[0][0], P[1][1] - P[0][1]);
      ctx.strokeStyle = c; ctx.strokeRect(P[0][0], P[0][1], P[1][0] - P[0][0], P[1][1] - P[0][1]);
      const lines = [
        `${up ? "+" : ""}${fmt(mm.priceChange)} (${up ? "+" : ""}${mm.pct.toFixed(2)}%) between levels`,
        mm.closePct !== null ? `Close→close ${mm.closePct >= 0 ? "+" : ""}${mm.closePct.toFixed(2)}%` : "No candles in range",
        `${mm.bars} bars · ${mm.sessions} sessions`,
        mm.drawdownPct !== null ? `Max fall ${mm.drawdownPct.toFixed(2)}% · max rise +${(mm.recoveryPct ?? 0).toFixed(2)}%` : "",
      ].filter(Boolean);
      const right = Math.max(P[0][0], P[1][0]) + 6;
      tag(ctx, lines, right + 250 <= e.W ? right : Math.min(P[0][0], P[1][0]) - 256, Math.min(P[0][1], P[1][1]), c, e.W, e.H);
    } },

  // Arrows
  { kind: "arrow_marker", label: "Arrow marker", group: "arrows", need: 2, text: "",
    geom: (_d, _e, P) => (two(P) ? seg(G(), P[0], P[1]) : G()),
    render: (ctx, d, _e, P) => {
      if (!two(P)) return;
      ctx.lineWidth = 4; line(ctx, P[0], [P[1][0] - (P[1][0] - P[0][0]) * 0.1, P[1][1] - (P[1][1] - P[0][1]) * 0.1]); arrowHead(ctx, P[0], P[1], 16);
      if (d.text) { ctx.font = "12px sans-serif"; label(ctx, d.text, P[0][0], P[0][1] + 16, "center"); }
    } },
  { kind: "arrow", label: "Arrow", group: "arrows", need: 2,
    geom: (d, e, P) => (two(P) ? seg(G(), ...lineEnds(d, P[0], P[1], e.W, e.H)) : G()),
    render: (ctx, d, e, P) => { if (two(P)) { const [a, b] = lineEnds(d, P[0], P[1], e.W, e.H); line(ctx, a, b); if (styleX(d).rightEnd !== "normal") arrowHead(ctx, a, b); } } },
  { kind: "arrow_up", label: "Arrow mark up", group: "arrows", need: 1, color: "#22c55e", text: "",
    geom: (_d, _e, P) => box(G(), P[0][0] - 9, P[0][1], 18, 24),
    render: (ctx, d, _e, P) => {
      const [x, y] = P[0]; path(ctx, [[x, y], [x + 9, y + 10], [x + 4, y + 10], [x + 4, y + 24], [x - 4, y + 24], [x - 4, y + 10], [x - 9, y + 10]], true); ctx.fill();
      if (d.text) { ctx.font = "11px sans-serif"; label(ctx, d.text, x, y + 38, "center"); }
    } },
  { kind: "arrow_down", label: "Arrow mark down", group: "arrows", need: 1, color: "#ef4444", text: "",
    geom: (_d, _e, P) => box(G(), P[0][0] - 9, P[0][1] - 24, 18, 24),
    render: (ctx, d, _e, P) => {
      const [x, y] = P[0]; path(ctx, [[x, y], [x + 9, y - 10], [x + 4, y - 10], [x + 4, y - 24], [x - 4, y - 24], [x - 4, y - 10], [x - 9, y - 10]], true); ctx.fill();
      if (d.text) { ctx.font = "11px sans-serif"; label(ctx, d.text, x, y - 30, "center"); }
    } },

  // Brushes
  { kind: "freehand", label: "Brush", group: "brushes", need: 0,
    geom: (_d, _e, P) => poly(G(), P), render: (ctx, _d, _e, P) => { ctx.lineCap = "round"; ctx.lineJoin = "round"; smoothPath(ctx, P); ctx.stroke(); } },
  { kind: "highlighter", label: "Highlighter", group: "brushes", need: 0, color: "#facc15", width: 12,
    geom: (_d, _e, P) => poly(G(), P),
    render: (ctx, d, _e, P) => { ctx.strokeStyle = rgba(d.style.color, 0.35); ctx.lineCap = "round"; ctx.lineJoin = "round"; smoothPath(ctx, P); ctx.stroke(); } },

  // Shapes
  { kind: "rect", label: "Rectangle", group: "shapes", key: "⌥⇧R", need: 2,
    geom: (_d, _e, P) => (two(P) ? poly(G(), [P[0], [P[1][0], P[0][1]], P[1], [P[0][0], P[1][1]]], true) : G()),
    render: (ctx, d, _e, P) => {
      if (!two(P)) return;
      ctx.fillStyle = bgOf(d, 0.12); ctx.fillRect(P[0][0], P[0][1], P[1][0] - P[0][0], P[1][1] - P[0][1]);
      ctx.strokeRect(P[0][0], P[0][1], P[1][0] - P[0][0], P[1][1] - P[0][1]);
    } },
  { kind: "rotated_rect", label: "Rotated rectangle", group: "shapes", need: 3,
    geom: (_d, _e, P) => (P.length >= 3 ? poly(G(), rotated(P), true) : two(P) ? seg(G(), P[0], P[1]) : G()),
    render: (ctx, d, _e, P) => {
      if (P.length < 3) { if (two(P)) line(ctx, P[0], P[1]); return; }
      const q = rotated(P); ctx.fillStyle = bgOf(d, 0.12); path(ctx, q, true); ctx.fill(); ctx.stroke();
    } },
  { kind: "path", label: "Path", group: "shapes", need: -1,
    geom: (_d, _e, P) => poly(G(), P), render: (ctx, _d, _e, P) => { path(ctx, P); ctx.stroke(); if (P.length >= 2) arrowHead(ctx, P[P.length - 2], P[P.length - 1]); } },
  { kind: "circle", label: "Circle", group: "shapes", need: 2,
    geom: (_d, _e, P) => { const g = G(); if (two(P)) g.circles.push([P[0][0], P[0][1], Math.hypot(P[1][0] - P[0][0], P[1][1] - P[0][1])]); return g; },
    render: (ctx, d, _e, P) => {
      if (!two(P)) return;
      ctx.beginPath(); ctx.arc(P[0][0], P[0][1], Math.hypot(P[1][0] - P[0][0], P[1][1] - P[0][1]), 0, Math.PI * 2);
      ctx.fillStyle = bgOf(d, 0.1); ctx.fill(); ctx.stroke();
    } },
  { kind: "ellipse", label: "Ellipse", group: "shapes", need: 2,
    geom: (_d, _e, P) => (two(P) ? poly(G(), ellipsePts(P), true) : G()),
    render: (ctx, d, _e, P) => { if (!two(P)) return; path(ctx, ellipsePts(P), true); ctx.fillStyle = bgOf(d, 0.1); ctx.fill(); ctx.stroke(); } },
  // TradingView (help page): a polyline closes when the last click lands on its first point; a double-click, Enter or
  // Esc finishes it open. `style.closed` records which; polylines saved before D3 (no flag) were always closed.
  { kind: "polyline", label: "Polyline", group: "shapes", need: -1,
    geom: (d, _e, P) => poly(G(), P, closedPoly(d)),
    render: (ctx, d, _e, P) => { const c = closedPoly(d) && P.length > 2; path(ctx, P, c); if (c) { ctx.fillStyle = bgOf(d, 0.1); ctx.fill(); } ctx.stroke(); } },
  { kind: "triangle", label: "Triangle", group: "shapes", need: 3,
    geom: (_d, _e, P) => poly(G(), P, true),
    render: (ctx, d, _e, P) => { path(ctx, P, P.length > 2); if (P.length > 2) { ctx.fillStyle = bgOf(d, 0.12); ctx.fill(); } ctx.stroke(); } },
  { kind: "arc", label: "Arc", group: "shapes", need: 3,
    geom: (_d, _e, P) => (P.length >= 3 ? poly(G(), quad(P[0], P[2], P[1])) : two(P) ? seg(G(), P[0], P[1]) : G()),
    render: (ctx, d, _e, P) => {
      if (P.length < 3) { if (two(P)) line(ctx, P[0], P[1]); return; }
      path(ctx, quad(P[0], P[2], P[1]), true); ctx.fillStyle = bgOf(d, 0.12); ctx.fill(); ctx.stroke();
    } },
  { kind: "curve", label: "Curve", group: "shapes", need: 3,
    geom: (_d, _e, P) => (P.length >= 3 ? poly(G(), quad(P[0], P[2], P[1])) : two(P) ? seg(G(), P[0], P[1]) : G()),
    render: (ctx, _d, _e, P) => { if (P.length < 3) { if (two(P)) line(ctx, P[0], P[1]); return; } path(ctx, quad(P[0], P[2], P[1])); ctx.stroke(); } },
  { kind: "double_curve", label: "Double curve", group: "shapes", need: 4,
    geom: (_d, _e, P) => (P.length >= 4 ? poly(G(), cubic(P[0], P[2], P[3], P[1])) : two(P) ? seg(G(), P[0], P[1]) : G()),
    render: (ctx, _d, _e, P) => { if (P.length < 4) { if (two(P)) line(ctx, P[0], P[1]); return; } path(ctx, cubic(P[0], P[2], P[3], P[1])); ctx.stroke(); } },

  // Text and notes
  { kind: "text", label: "Text", group: "text", need: 1, text: "Text",
    geom: (d, _e, P) => box(G(), P[0][0], P[0][1] - 16, 8 * Math.max(4, (d.text || "Text").length), 20),
    render: (ctx, d, _e, P) => {
      const s = styleX(d), size = s.size ?? 13, lh = Math.round(size * 1.25);
      ctx.font = fontOf(d, size);
      let rows = (d.text || "Text").split("\n");
      if (s.wrap) {                                     // wrap at about 200 px, as TradingView's default width
        const out: string[] = [];
        for (const r of rows) { let cur = ""; for (const w of r.split(" ")) { const t = cur ? `${cur} ${w}` : w; if (ctx.measureText(t).width > 200 && cur) { out.push(cur); cur = w; } else cur = t; } out.push(cur); }
        rows = out;
      }
      if (s.textBg || s.textBorder) {
        const w = Math.max(...rows.map((r) => ctx.measureText(r).width)) + 10, h = lh * rows.length + 6, x = P[0][0] - 5, y = P[0][1] - size - 3;
        if (s.textBg) { ctx.fillStyle = s.textBg; ctx.fillRect(x, y, w, h); }
        if (s.textBorder) { ctx.save(); ctx.setLineDash([]); ctx.strokeStyle = s.textBorder; ctx.lineWidth = 1; ctx.strokeRect(x, y, w, h); ctx.restore(); }
      }
      ctx.fillStyle = s.textColor ?? s.color;
      rows.forEach((r, i) => label(ctx, r, P[0][0], P[0][1] + i * lh));
    } },
  // fixed to the window (TradingView): the point is a fraction of the pane, so it stays put when the chart moves
  { kind: "anchored_text", label: "Anchored text", group: "text", need: 1, text: "Text",
    geom: (d, e, P) => TOOLS.text.geom(d, e, P), render: (ctx, d, e, P) => TOOLS.text.render(ctx, d, e, P) },
  { kind: "anchored_note", label: "Anchored note", group: "text", need: 1, text: "Note",
    geom: (d, _e, P) => { const rows = (d.text || "Note").split("\n"); return box(G(), P[0][0], P[0][1], 14 + 7 * Math.max(...rows.map((r) => r.length)), 8 + 16 * rows.length); },
    render: (ctx, d, _e, P) => { const rows = (d.text || "Note").split("\n"); bubble(ctx, d.text || "Note", P[0][0], P[0][1] + 8 + 16 * rows.length, d.style.color, false); } },
  { kind: "note", label: "Note", group: "text", need: 1, text: "Note",
    geom: (_d, _e, P) => box(G(), P[0][0], P[0][1] - 60, 180, 60),
    render: (ctx, d, _e, P) => { ctx.beginPath(); ctx.arc(P[0][0], P[0][1], 3, 0, 7); ctx.fill(); line(ctx, P[0], [P[0][0] + 14, P[0][1] - 14]); bubble(ctx, d.text || "Note", P[0][0] + 14, P[0][1] - 14, d.style.color, false); } },
  // TradingView (help page): two clicks, the price to note and where its label sits; notes saved with one point
  // (before D3) keep the label just above and right of the point
  { kind: "price_note", label: "Price note", group: "text", need: 2, text: "",
    geom: (_d, _e, P) => { const at = noteAt(P); return box(seg(G(), P[0], at), at[0], at[1] - 40, 160, 40); },
    render: (ctx, d, _e, P) => { const at = noteAt(P); ctx.beginPath(); ctx.arc(P[0][0], P[0][1], 3, 0, 7); ctx.fill(); line(ctx, P[0], at); bubble(ctx, `${fmt(d.points[0].p)}${d.text ? `\n${d.text}` : ""}`, at[0], at[1], d.style.color, false); } },
  { kind: "pin", label: "Pin", group: "text", need: 1, text: "",
    geom: (_d, _e, P) => box(G(), P[0][0] - 8, P[0][1] - 26, 16, 26),
    render: (ctx, d, e, P) => {
      const [x, y] = P[0]; ctx.beginPath(); ctx.arc(x, y - 18, 7, 0, 7); ctx.fill(); line(ctx, [x, y - 11], [x, y]);
      if (d.text && e.selected === d.id) bubble(ctx, d.text, x + 10, y - 22, d.style.color, false);   // shown when picked (TradingView)
    } },
  { kind: "table", label: "Table", group: "text", need: 1, text: "Level | Price\nEntry | \nStop | ",
    geom: (d, _e, P) => { const r = (d.text || "").split("\n"); return box(G(), P[0][0], P[0][1], 90 * Math.max(...r.map((x) => x.split("|").length)), 20 * r.length); },
    render: (ctx, d, _e, P) => {
      const rows = (d.text || "").split("\n").map((r) => r.split("|").map((c) => c.trim()));
      const cols = Math.max(...rows.map((r) => r.length)), w = 90, h = 20, [x, y] = P[0];
      ctx.fillStyle = "rgba(15,23,42,0.9)"; ctx.fillRect(x, y, w * cols, h * rows.length); ctx.font = "11px sans-serif";
      rows.forEach((r, i) => r.forEach((c, j) => { ctx.strokeStyle = rgba(d.style.color, 0.6); ctx.strokeRect(x + j * w, y + i * h, w, h); ctx.fillStyle = i === 0 ? d.style.color : "#e2e8f0"; label(ctx, c, x + j * w + 5, y + i * h + 14); }));
    } },
  { kind: "callout", label: "Callout", group: "text", need: 2, text: "Callout",
    geom: (_d, _e, P) => (two(P) ? box(seg(G(), P[0], P[1]), P[1][0], P[1][1] - 40, 160, 40) : G()),
    render: (ctx, d, _e, P) => { if (!two(P)) return; line(ctx, P[0], P[1]); bubble(ctx, d.text || "Callout", P[1][0], P[1][1], d.style.color); } },
  { kind: "comment", label: "Comment", group: "text", need: 1, text: "Comment",
    geom: (_d, _e, P) => box(G(), P[0][0], P[0][1] - 40, 160, 40),
    render: (ctx, d, _e, P) => { const [x, y] = P[0]; bubble(ctx, d.text || "Comment", x, y - 6, d.style.color, false); path(ctx, [[x + 8, y - 7], [x + 2, y], [x + 16, y - 7]]); ctx.fill(); } },
  { kind: "price_label", label: "Price label", group: "text", need: 1,
    geom: (_d, _e, P) => box(G(), P[0][0], P[0][1] - 10, 80, 20),
    render: (ctx, d, _e, P) => {
      const [x, y] = P[0], txt = fmt(d.points[0].p); ctx.font = "11px sans-serif"; const w = ctx.measureText(txt).width + 14;
      path(ctx, [[x, y], [x + 8, y - 10], [x + 8 + w, y - 10], [x + 8 + w, y + 10], [x + 8, y + 10]], true); ctx.fill();
      ctx.fillStyle = "#0b1220"; label(ctx, txt, x + 14, y + 4);
    } },
  // TradingView (help page): two clicks, the anchor and the label's distance, straight up or down from it; an emoji
  // can sit on the anchor. Signposts saved with one point (before D3) stand 40 px above it.
  { kind: "signpost", label: "Signpost", group: "text", need: 2, text: "Signpost",
    geom: (_d, _e, P) => { const ly = P[1] ? P[1][1] : P[0][1] - 40; return box(seg(G(), P[0], [P[0][0], ly]), P[0][0] - 10, ly - (ly <= P[0][1] ? 24 : 0), 140, 24); },
    render: (ctx, d, _e, P) => {
      const [x, y] = P[0], ly = P[1] ? P[1][1] : y - 40, up = ly <= y, s = d.style as { showEmoji?: boolean; emoji?: string };
      line(ctx, [x, y], [x, ly]);
      bubble(ctx, d.text || "Signpost", x - 10, up ? ly : ly + 24, d.style.color);
      if (s.showEmoji) { ctx.font = "16px sans-serif"; label(ctx, s.emoji || "🙂", x, y + 6, "center"); }
    } },
  { kind: "flag_mark", label: "Flag mark", group: "text", need: 1,
    geom: (_d, _e, P) => box(G(), P[0][0], P[0][1] - 26, 20, 26),
    render: (ctx, _d, _e, P) => { const [x, y] = P[0]; line(ctx, [x, y], [x, y - 26]); path(ctx, [[x, y - 26], [x + 18, y - 21], [x, y - 15]], true); ctx.fill(); } },

  // Content
  { kind: "image", label: "Image", group: "content", need: 2, text: "",
    geom: (_d, _e, P) => (two(P) ? box(G(), P[0][0], P[0][1], P[1][0] - P[0][0], P[1][1] - P[0][1]) : G()),
    render: (ctx, d, e, P) => {
      if (!two(P)) return;
      const url = d.text || "", img = url ? e.images.get(url) : undefined;
      if (url && !e.images.has(url)) { const im = new Image(); im.onload = e.redraw; im.src = url; e.images.set(url, im); }
      if (img && img.complete && img.naturalWidth) ctx.drawImage(img, Math.min(P[0][0], P[1][0]), Math.min(P[0][1], P[1][1]), Math.abs(P[1][0] - P[0][0]), Math.abs(P[1][1] - P[0][1]));
      else { ctx.setLineDash([4, 3]); ctx.strokeRect(P[0][0], P[0][1], P[1][0] - P[0][0], P[1][1] - P[0][1]); ctx.font = "11px sans-serif"; label(ctx, url ? "Loading image…" : "Choose an image in the drawing bar", P[0][0] + 6, P[0][1] + 16); }
    } },
  { kind: "idea", label: "Idea (private note)", group: "content", need: 1, text: "My idea",
    geom: (_d, _e, P) => box(G(), P[0][0] - 10, P[0][1] - 22, 20, 22),
    render: (ctx, d, _e, P) => { const [x, y] = P[0]; ctx.font = "18px sans-serif"; label(ctx, "💡", x, y, "center"); if (d.text) bubble(ctx, d.text, x + 12, y - 8, d.style.color, false); } },

  // Emoji, stickers, icons
  { kind: "emoji", label: "Emoji and icons", group: "emoji", need: 1, text: "🚀",
    geom: (d, _e, P) => { const s = d.style.size ?? 28; return box(G(), P[0][0] - s / 2, P[0][1] - s, s, s); },
    render: (ctx, d, _e, P) => { const s = d.style.size ?? 28; ctx.font = `${s}px sans-serif`; label(ctx, d.text || "🚀", P[0][0], P[0][1], "center"); } },

  // Fibonacci (the two built in Phase 6; W4 adds the rest of the group)
  { kind: "fib_retracement", label: "Fib retracement", group: "fib", key: "⌥F", need: 2,
    geom: (d, e, P) => {
      const g = G(); if (!two(P)) return g;
      const a = d.points[0].p, b = d.points[1].p, x0 = Math.min(P[0][0], P[1][0]);
      for (const f of FIB_RET) { const y = e.m.toY(b + (a - b) * f); if (y !== null) seg(g, [x0, y], [e.W, y]); }
      return g;
    },
    render: (ctx, d, e, P) => {
      if (!two(P)) return;
      const a = d.points[0].p, b = d.points[1].p, x0 = Math.min(P[0][0], P[1][0]);
      ctx.font = "11px sans-serif";
      for (const f of FIB_RET) {
        const price = b + (a - b) * f, y = e.m.toY(price);
        if (y === null) continue;
        ctx.globalAlpha = f === 0 || f === 1 ? 1 : 0.7; line(ctx, [x0, y], [e.W, y]); ctx.globalAlpha = 1;
        label(ctx, `${(f * 100).toFixed(1)}%  ${fmt(price)}`, x0 + 4, y - 3);
      }
    } },
  { kind: "fib_extension", label: "Trend-based fib extension", group: "fib", need: 3,
    geom: (_d, _e, P) => { const g = G(); if (two(P)) seg(g, P[0], P[1]); if (P.length >= 3) seg(g, P[1], P[2]); return g; },
    render: (ctx, d, e, P) => {
      if (!two(P)) return; line(ctx, P[0], P[1]);
      if (P.length < 3) return;
      line(ctx, P[1], P[2]);
      const move = d.points[1].p - d.points[0].p, base = d.points[2].p, x0 = P[2][0];
      ctx.font = "11px sans-serif";
      for (const f of FIB_EXT) {
        const price = base + move * f, y = e.m.toY(price);
        if (y === null) continue;
        ctx.globalAlpha = 0.75; line(ctx, [x0, y], [e.W, y]); ctx.globalAlpha = 1;
        label(ctx, `${(f * 100).toFixed(1)}%  ${fmt(price)}`, x0 + 4, y - 3);
      }
    } },
  // ── W4 ──────────────────────────────────────────────────────────────────────────────────────────────────────────
  // Pitchforks: median line from the handle through the middle of B–C, tines through B and C parallel to it
  ...(["pitchfork", "schiff_pitchfork", "modified_schiff_pitchfork", "inside_pitchfork"] as const).map((kind): Tool => ({
    kind, label: { pitchfork: "Pitchfork", schiff_pitchfork: "Schiff pitchfork", modified_schiff_pitchfork: "Modified Schiff pitchfork", inside_pitchfork: "Inside pitchfork" }[kind],
    group: "pitchforks", need: 3,
    geom: (_d, e, P) => { const f = fork(kind, P, e); return f ? poly(seg(seg(seg(G(), f.m0, f.mEnd), P[1], f.bEnd), P[2], f.cEnd), [P[0], P[1], P[2]]) : (two(P) ? seg(G(), P[0], P[1]) : G()); },
    render: (ctx, d, e, P) => {
      if (P.length < 3) { if (two(P)) line(ctx, P[0], P[1]); return; }
      const f = fork(kind, P, e)!;
      ctx.fillStyle = bgOf(d, 0.08); path(ctx, [P[1], f.bEnd, f.cEnd, P[2]], true); ctx.fill();
      line(ctx, f.m0, f.mEnd); line(ctx, P[1], f.bEnd); line(ctx, P[2], f.cEnd);
      ctx.save(); ctx.setLineDash([4, 3]); line(ctx, P[1], P[2]);
      if (f.handle) { line(ctx, P[0], P[1]); line(ctx, f.handle[0], f.handle[1]); } else if (f.m0 !== P[0]) line(ctx, P[0], f.m0);
      ctx.restore();
    },
  })),

  // Fibonacci, the rest (levels are editable: the text box holds them, comma-separated)
  { kind: "fib_channel", label: "Fib channel", group: "fib", need: 3, text: "0, 0.382, 0.5, 0.618, 1, 1.618, 2.618",
    geom: (d, e, P) => { const g = G(); if (two(P)) seg(g, P[0], P[1]); if (P.length >= 3) { const q = parallel(d, e); if (q) seg(g, q[0], q[1]); } return g; },
    render: (ctx, d, e, P) => {
      if (!two(P)) return; line(ctx, P[0], P[1]);
      if (P.length < 3) return;
      const [a, b, c] = d.points, at = b.t === a.t ? a.p : a.p + ((c.t - a.t) / (b.t - a.t)) * (b.p - a.p), off = c.p - at;
      for (const f of levels(d, [0, 0.382, 0.5, 0.618, 1, 1.618, 2.618])) {
        const q0 = e.xy({ t: a.t, p: a.p + off * f }), q1 = e.xy({ t: b.t, p: b.p + off * f });
        if (!q0 || !q1) continue;
        const r0 = extend(q1, q0, e.W, e.H), r1 = extend(q0, q1, e.W, e.H);
        ctx.globalAlpha = f === 0 || f === 1 ? 1 : 0.6; line(ctx, r0, r1); ctx.globalAlpha = 1;
        label(ctx, `${f}`, q0[0] + 4, q0[1] - 3);
      }
    } },
  { kind: "fib_time_zone", label: "Fib time zone", group: "fib", need: 2, text: "0, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89",
    geom: (d, e, P) => { const g = G(); for (const x of timeXs(d, e, d.points[0]?.t, (d.points[1]?.t ?? 0) - (d.points[0]?.t ?? 0), levels(d, [0, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89]))) seg(g, [x, 0], [x, e.H]); return P.length ? g : g; },
    render: (ctx, d, e) => {
      if (d.points.length < 2) return;
      const ks = levels(d, [0, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89]), xs = timeXs(d, e, d.points[0].t, d.points[1].t - d.points[0].t, ks);
      xs.forEach((x, i) => { ctx.globalAlpha = i < 2 ? 1 : 0.65; line(ctx, [x, 0], [x, e.H]); ctx.globalAlpha = 1; label(ctx, `${ks[i]}`, x + 3, e.H - 6); });
    } },
  { kind: "fib_speed_fan", label: "Fib speed resistance fan", group: "fib", need: 2, text: "0.25, 0.382, 0.5, 0.618, 0.75",
    geom: (d, e, P) => { const g = G(); if (two(P)) for (const r of speedRays(d, P)) seg(g, P[0], extend(P[0], r, e.W, e.H)); return g; },
    render: (ctx, d, e, P) => {
      if (!two(P)) return;
      ctx.save(); ctx.setLineDash([3, 3]); ctx.globalAlpha = 0.5; ctx.strokeRect(P[0][0], P[0][1], P[1][0] - P[0][0], P[1][1] - P[0][1]); ctx.restore();
      for (const r of speedRays(d, P)) line(ctx, P[0], extend(P[0], r, e.W, e.H));
    } },
  { kind: "trend_fib_time", label: "Trend-based fib time", group: "fib", need: 3, text: "0, 0.382, 0.5, 0.618, 1, 1.382, 1.618, 2, 2.618, 4.236",
    geom: (d, e, P) => { const g = G(); poly(g, P); if (d.points.length >= 3) for (const x of timeXs(d, e, d.points[2].t, d.points[1].t - d.points[0].t, levels(d, [0, 0.382, 0.5, 0.618, 1, 1.382, 1.618, 2, 2.618, 4.236]))) seg(g, [x, 0], [x, e.H]); return g; },
    render: (ctx, d, e, P) => {
      ctx.save(); ctx.setLineDash([4, 3]); path(ctx, P); ctx.stroke(); ctx.restore();
      if (d.points.length < 3) return;
      const ks = levels(d, [0, 0.382, 0.5, 0.618, 1, 1.382, 1.618, 2, 2.618, 4.236]);
      timeXs(d, e, d.points[2].t, d.points[1].t - d.points[0].t, ks).forEach((x, i) => { line(ctx, [x, 0], [x, e.H]); label(ctx, `${ks[i]}`, x + 3, 12); });
    } },
  // TradingView's Fib circles (D0 V6): centred on the midpoint of the two points; level 1 is the ellipse inscribed in
  // the box the two points span (circles in time and price, so ellipses on screen); 11 levels by default
  { kind: "fib_circles", label: "Fib circles", group: "fib", need: 2, text: "0.236, 0.382, 0.5, 0.618, 0.786, 1, 1.618, 2.618, 3.618, 4.236, 4.618",
    geom: (d, _e, P) => (two(P) ? poly(G(), ellipseAt(fibCircle(P), 1), true) : G()),
    render: (ctx, d, _e, P) => {
      if (!two(P)) return;
      const c = fibCircle(P);
      ctx.save(); ctx.setLineDash([4, 3]); line(ctx, P[0], P[1]); ctx.restore();
      for (const f of levels(d, [0.236, 0.382, 0.5, 0.618, 0.786, 1, 1.618, 2.618, 3.618, 4.236, 4.618])) {
        ctx.beginPath(); ctx.ellipse(c.x, c.y, Math.max(0.5, c.rx * f), Math.max(0.5, c.ry * f), 0, 0, Math.PI * 2); ctx.stroke();
        label(ctx, `${f}`, c.x, c.y + c.ry * f + 12, "center");
      }
    } },
  { kind: "fib_spiral", label: "Fib spiral", group: "fib", need: 2,
    geom: (_d, _e, P) => (two(P) ? poly(G(), spiral(P)) : G()),
    render: (ctx, _d, _e, P) => { if (!two(P)) return; ctx.save(); ctx.setLineDash([4, 3]); line(ctx, P[0], P[1]); ctx.restore(); path(ctx, spiral(P)); ctx.stroke(); } },
  { kind: "fib_speed_arcs", label: "Fib speed resistance arcs", group: "fib", need: 2, text: "0.236, 0.382, 0.5, 0.618, 0.786, 1",
    geom: (d, _e, P) => { const g = G(); if (two(P)) { seg(g, P[0], P[1]); const r = Math.hypot(P[1][0] - P[0][0], P[1][1] - P[0][1]); for (const f of levels(d, [1])) g.circles.push([P[0][0], P[0][1], r * f]); } return g; },
    render: (ctx, d, _e, P) => {
      if (!two(P)) return;
      line(ctx, P[0], P[1]);
      const r = Math.hypot(P[1][0] - P[0][0], P[1][1] - P[0][1]), up = P[1][1] < P[0][1];
      for (const f of levels(d, [0.236, 0.382, 0.5, 0.618, 0.786, 1])) {
        ctx.beginPath(); ctx.arc(P[0][0], P[0][1], r * f, up ? Math.PI : 0, up ? Math.PI * 2 : Math.PI); ctx.stroke();
        label(ctx, `${f}`, P[0][0] + r * f * 0.71 + 3, P[0][1] + (up ? -1 : 1) * r * f * 0.71);
      }
    } },
  { kind: "fib_wedge", label: "Fib wedge", group: "fib", need: 3, text: "0.236, 0.382, 0.5, 0.618, 0.786, 1",
    geom: (_d, _e, P) => { const g = G(); if (two(P)) seg(g, P[0], P[1]); if (P.length >= 3) seg(g, P[0], P[2]); return g; },
    render: (ctx, d, _e, P) => {
      if (!two(P)) return; line(ctx, P[0], P[1]);
      if (P.length < 3) return; line(ctx, P[0], P[2]);
      const r = Math.hypot(P[1][0] - P[0][0], P[1][1] - P[0][1]);
      const a1 = Math.atan2(P[1][1] - P[0][1], P[1][0] - P[0][0]), a2 = Math.atan2(P[2][1] - P[0][1], P[2][0] - P[0][0]);
      for (const f of levels(d, [0.236, 0.382, 0.5, 0.618, 0.786, 1])) { ctx.beginPath(); ctx.arc(P[0][0], P[0][1], r * f, Math.min(a1, a2), Math.max(a1, a2)); ctx.stroke(); }
    } },
  { kind: "pitchfan", label: "Pitchfan", group: "fib", need: 3, text: "0, 0.382, 0.5, 0.618, 1",
    geom: (d, e, P) => { const g = G(); if (P.length >= 3) for (const f of levels(d, [0, 0.5, 1])) seg(g, P[0], extend(P[0], lerp(P[1], P[2], f), e.W, e.H)); else if (two(P)) seg(g, P[0], P[1]); return g; },
    render: (ctx, d, e, P) => {
      if (P.length < 3) { if (two(P)) line(ctx, P[0], P[1]); return; }
      ctx.save(); ctx.setLineDash([4, 3]); line(ctx, P[1], P[2]); ctx.restore();
      for (const f of levels(d, [0, 0.382, 0.5, 0.618, 1])) { const q = lerp(P[1], P[2], f); line(ctx, P[0], extend(P[0], q, e.W, e.H)); label(ctx, `${f}`, q[0] + 4, q[1] - 3); }
    } },

  // Gann
  { kind: "gann_box", label: "Gann box", group: "gann", need: 2, text: "0, 0.25, 0.382, 0.5, 0.618, 0.75, 1",
    geom: (_d, _e, P) => (two(P) ? box(G(), P[0][0], P[0][1], P[1][0] - P[0][0], P[1][1] - P[0][1]) : G()),
    render: (ctx, d, _e, P) => { if (two(P)) gannGrid(ctx, d, P[0], P[1], levels(d, [0, 0.25, 0.382, 0.5, 0.618, 0.75, 1]), true); } },
  { kind: "gann_square_fixed", label: "Gann square fixed", group: "gann", need: 2,
    geom: (_d, _e, P) => { if (!two(P)) return G(); const q = square(P); return box(G(), P[0][0], P[0][1], q[0] - P[0][0], q[1] - P[0][1]); },
    render: (ctx, d, _e, P) => { if (!two(P)) return; const q = square(P); gannGrid(ctx, d, P[0], q, [0, 0.25, 0.5, 0.75, 1], true); arcs(ctx, P[0], q); } },
  { kind: "gann_square", label: "Gann square", group: "gann", need: 2,
    geom: (_d, _e, P) => (two(P) ? box(G(), P[0][0], P[0][1], P[1][0] - P[0][0], P[1][1] - P[0][1]) : G()),
    render: (ctx, d, _e, P) => { if (!two(P)) return; gannGrid(ctx, d, P[0], P[1], [0, 0.25, 0.5, 0.75, 1], true); arcs(ctx, P[0], P[1]); } },
  { kind: "gann_fan", label: "Gann fan", group: "gann", need: 2,
    geom: (_d, e, P) => { const g = G(); if (two(P)) for (const [, q] of gannRays(P)) seg(g, P[0], extend(P[0], q, e.W, e.H)); return g; },
    render: (ctx, _d, e, P) => { if (!two(P)) return; for (const [name, q] of gannRays(P)) { const end = extend(P[0], q, e.W, e.H); ctx.globalAlpha = name === "1x1" ? 1 : 0.65; line(ctx, P[0], end); ctx.globalAlpha = 1; label(ctx, name, q[0] + 3, q[1] - 3); } } },

  // Chart patterns (legs with their ratios)
  pattern("xabcd", "XABCD pattern", ["X", "A", "B", "C", "D"], harmonicRatios, [[0, 1, 2], [2, 3, 4]]),
  pattern("cypher", "Cypher pattern", ["X", "A", "B", "C", "D"], cypherRatios, [[0, 1, 2], [2, 3, 4]]),
  pattern("abcd", "ABCD pattern", ["A", "B", "C", "D"], (p) => [[1, 2, `${r(p, 1, 2, 0, 1)}`], [2, 3, `${r(p, 2, 3, 1, 2)}`]]),
  pattern("triangle_pattern", "Triangle pattern", ["A", "B", "C", "D"], () => [], [], true),
  pattern("three_drives", "Three drives pattern", ["", "1", "A", "2", "B", "3", ""], (p) => [[2, 3, `${r(p, 2, 3, 1, 2)}`], [4, 5, `${r(p, 4, 5, 3, 4)}`]]),
  pattern("head_shoulders", "Head and shoulders", ["", "Left shoulder", "", "Head", "", "Right shoulder", ""], () => [], [], false, true),

  // Elliott waves
  pattern("elliott_impulse", "Elliott impulse wave (12345)", ["", "(1)", "(2)", "(3)", "(4)", "(5)"], () => [], [], false, false, "elliott"),
  pattern("elliott_correction", "Elliott correction wave (ABC)", ["", "(A)", "(B)", "(C)"], () => [], [], false, false, "elliott"),
  pattern("elliott_triangle", "Elliott triangle wave (ABCDE)", ["", "(A)", "(B)", "(C)", "(D)", "(E)"], () => [], [], false, false, "elliott"),
  pattern("elliott_double_combo", "Elliott double combo wave (WXY)", ["", "(W)", "(X)", "(Y)"], () => [], [], false, false, "elliott"),
  pattern("elliott_triple_combo", "Elliott triple combo wave (WXYXZ)", ["", "(W)", "(X)", "(Y)", "(X)", "(Z)"], () => [], [], false, false, "elliott"),

  // Cycles
  { kind: "cyclic_lines", label: "Cyclic lines", group: "cycles", need: 2,
    geom: (d, e) => { const g = G(); for (const x of cycleXs(d, e)) seg(g, [x, 0], [x, e.H]); return g; },
    render: (ctx, d, e) => { for (const x of cycleXs(d, e)) line(ctx, [x, 0], [x, e.H]); } },
  // TradingView's time cycles (D0 V10): semicircles as wide as the interval, sitting on the first point's price,
  // repeated in both directions across the chart, filled
  { kind: "time_cycles", label: "Time cycles", group: "cycles", need: 2,
    geom: (d, e, P) => { const g = G(); if (two(P)) { const xs = cycleXs(d, e, true), r = Math.abs(P[1][0] - P[0][0]) / 2; xs.forEach((x, i) => i && g.circles.push([x - r, P[0][1], r])); } return g; },
    render: (ctx, d, e, P) => {
      if (!two(P)) return;
      const xs = cycleXs(d, e, true), r = Math.abs(P[1][0] - P[0][0]) / 2;
      ctx.fillStyle = bgOf(d, 0.25);
      ctx.beginPath(); ctx.moveTo(0, P[0][1]); ctx.lineTo(e.W, P[0][1]); ctx.stroke();
      xs.forEach((x, i) => { if (!i) return; ctx.beginPath(); ctx.arc(x - r, P[0][1], r, Math.PI, Math.PI * 2); ctx.closePath(); ctx.fill(); ctx.stroke(); });
    } },
  { kind: "sine_line", label: "Sine line", group: "cycles", need: 2,
    geom: (_d, e, P) => (two(P) ? poly(G(), sine(P, e.W)) : G()),
    render: (ctx, _d, e, P) => { if (two(P)) { path(ctx, sine(P, e.W)); ctx.stroke(); } } },

  // Forecasting (drawings only: never orders)
  position("long_position", "Long position", 1),
  position("short_position", "Short position", -1),
  { kind: "position_forecast", label: "Forecast", group: "forecast", need: 2,
    geom: (_d, _e, P) => (two(P) ? seg(G(), P[0], P[1]) : G()),
    render: (ctx, d, e, P) => {
      if (!two(P)) return;
      ctx.save(); ctx.setLineDash([5, 4]); line(ctx, P[0], P[1]); ctx.restore(); arrowHead(ctx, P[0], P[1]);
      const [a, b] = d.points, dp = b.p - a.p, s = span(e, a.t, b.t);
      ctx.beginPath(); ctx.arc(P[0][0], P[0][1], 4, 0, Math.PI * 2); ctx.fill();
      const st = forecastStatus(a, b, e.candles);
      tag(ctx, [`${fmt(a.p)} → ${fmt(b.p)}`, `${dp >= 0 ? "+" : ""}${fmt(dp)} (${dp >= 0 ? "+" : ""}${(dp / a.p * 100).toFixed(2)}%)`, `${Math.max(s.bars, Math.round(Math.abs(b.t - a.t) / barSeconds(e)))} bars`,
                 st === "success" ? "Success" : st === "failure" ? "Failure" : "Running"], P[1][0] + 8, P[1][1] - 20, st === "success" ? "#22c55e" : st === "failure" ? "#ef4444" : d.style.color, e.W, e.H);
    } },
  // TradingView (D0): two clicks mark the bars to copy; the copy is then moved by its handle (the third point, placed
  // just after the source bars)
  { kind: "bars_pattern", label: "Bars pattern", group: "forecast", need: 2,
    build: (pts, e) => {
      const [a, b] = pts, lo = Math.min(a.t, b.t), hi = Math.max(a.t, b.t), first = e.candles.find((k) => k.t >= lo);
      return [a, b, { t: hi + barSeconds(e) * 2, p: first ? first.o : a.p }];
    },
    geom: (d, e, P) => { const g = G(); const b = ghostBars(d, e); if (b.length) { const xs = b.map((k) => k.x), ys = b.flatMap((k) => [k.h, k.l]); box(g, Math.min(...xs), Math.min(...ys), Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)); } else if (two(P)) seg(g, P[0], P[1]); return g; },
    render: (ctx, d, e, P) => {
      if (two(P)) { ctx.save(); ctx.setLineDash([3, 3]); ctx.globalAlpha = 0.5; line(ctx, [P[0][0], 0], [P[0][0], e.H]); line(ctx, [P[1][0], 0], [P[1][0], e.H]); ctx.restore(); }
      drawGhost(ctx, d, ghostBars(d, e));
    } },
  { kind: "ghost_feed", label: "Ghost feed", group: "forecast", need: -1,
    geom: (_d, _e, P) => poly(G(), P),
    render: (ctx, d, e, P) => { if (two(P)) drawGhost(ctx, d, feedBars(P, e, d)); } },
  { kind: "sector", label: "Sector", group: "forecast", need: 3,
    geom: (_d, _e, P) => { const g = G(); if (two(P)) seg(g, P[0], P[1]); if (P.length >= 3) seg(g, P[0], P[2]); return g; },
    render: (ctx, d, _e, P) => {
      if (!two(P)) return; line(ctx, P[0], P[1]);
      if (P.length < 3) return; line(ctx, P[0], P[2]);
      const r = Math.hypot(P[1][0] - P[0][0], P[1][1] - P[0][1]);
      const a1 = Math.atan2(P[1][1] - P[0][1], P[1][0] - P[0][0]), a2 = Math.atan2(P[2][1] - P[0][1], P[2][0] - P[0][0]);
      ctx.fillStyle = bgOf(d, 0.12); ctx.beginPath(); ctx.moveTo(P[0][0], P[0][1]); ctx.arc(P[0][0], P[0][1], r, Math.min(a1, a2), Math.max(a1, a2)); ctx.closePath(); ctx.fill(); ctx.stroke();
    } },

  // Volume-based (from the chart's own candles; the profiles spread each candle's volume evenly over its range,
  // so they are approximate)
  { kind: "anchored_vwap", label: "Anchored VWAP", group: "volume", need: 1, color: "#38bdf8",
    geom: (d, e) => poly(G(), vwapLine(d, e)),
    render: (ctx, d, e, P) => {
      const pts = vwapLine(d, e); if (pts.length < 2) return;
      path(ctx, pts); ctx.stroke();
      ctx.beginPath(); ctx.arc(P[0][0], P[0][1], 4, 0, Math.PI * 2); ctx.fill();
      const last = pts[pts.length - 1], v = e.m.fromY(last[1]);
      if (v !== null) label(ctx, `VWAP ${fmt(v)}`, last[0] - 4, last[1] - 5, "right");
    } },
  { kind: "fixed_range_vp", label: "Fixed range volume profile", group: "volume", need: 2, color: "#38bdf8",
    geom: (d, e, P) => (two(P) ? profileBox(e, d.points[0].t, d.points[1].t, Math.min(P[0][0], P[1][0]), Math.abs(P[1][0] - P[0][0])) : G()),
    render: (ctx, d, e, P) => { if (two(P)) profile(ctx, d, e, d.points[0].t, d.points[1].t, Math.min(P[0][0], P[1][0]), Math.abs(P[1][0] - P[0][0])); } },
  { kind: "anchored_vp", label: "Anchored volume profile", group: "volume", need: 1, color: "#38bdf8",
    geom: (d, e, P) => profileBox(e, d.points[0].t, e.candles[e.candles.length - 1]?.t ?? d.points[0].t, P[0][0], Math.max(10, (e.m.toX(e.candles[e.candles.length - 1]?.t ?? d.points[0].t) ?? P[0][0]) - P[0][0])),
    render: (ctx, d, e, P) => {
      const end = e.candles[e.candles.length - 1]?.t ?? d.points[0].t, xe = e.m.toX(end) ?? P[0][0];
      profile(ctx, d, e, d.points[0].t, end, P[0][0], Math.max(10, xe - P[0][0]));
    } },
];

function disjoint(P: XY[]): [XY, XY] | null {
  if (P.length >= 4) return [P[2], P[3]];                          // a drawing saved before D3
  if (P.length < 3) return null;
  const start: XY = [P[0][0], P[2][1]];
  return [start, [P[1][0], start[1] - (P[1][1] - P[0][1])]];
}
const noteAt = (P: XY[]): XY => (P[1] ? P[1] : [P[0][0] + 14, P[0][1] - 14]);
const closedPoly = (d: Drawing) => (d.style as { closed?: boolean }).closed !== false;
function parallel(d: Drawing, e: Env): [XY, XY] | null {
  const [a, b, c] = d.points;
  const at = b.t === a.t ? a.p : a.p + ((c.t - a.t) / (b.t - a.t)) * (b.p - a.p);
  const off = c.p - at;
  const q0 = e.xy({ t: a.t, p: a.p + off }), q1 = e.xy({ t: b.t, p: b.p + off });
  return q0 && q1 ? [q0, q1] : null;
}
function rotated(P: XY[]): XY[] {
  const [a, b, c] = P, dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy) || 1;
  const nx = -dy / len, ny = dx / len, h = (c[0] - a[0]) * nx + (c[1] - a[1]) * ny;
  return [a, b, [b[0] + nx * h, b[1] + ny * h], [a[0] + nx * h, a[1] + ny * h]];
}
function ellipsePts(P: XY[]): XY[] {
  const cx = (P[0][0] + P[1][0]) / 2, cy = (P[0][1] + P[1][1]) / 2, rx = Math.abs(P[1][0] - P[0][0]) / 2, ry = Math.abs(P[1][1] - P[0][1]) / 2;
  return Array.from({ length: 40 }, (_, i) => [cx + rx * Math.cos(i / 40 * Math.PI * 2), cy + ry * Math.sin(i / 40 * Math.PI * 2)] as XY);
}


// ── W4 helpers ────────────────────────────────────────────────────────────────────────────────────────────────────
/** Levels from the drawing's text (comma-separated numbers) or the tool's defaults. */
function levels(d: Drawing, def: number[]): number[] {
  // blanks are skipped (Number("") is 0): an emptied box falls back to the defaults (F5)
  const got = (d.text ?? "").split(/[,\s]+/).filter((x) => x.trim() !== "").map(Number).filter((x) => Number.isFinite(x) && x >= -10 && x <= 100);
  return got.length ? got : def;
}
function fibCircle(P: XY[]) {
  return { x: (P[0][0] + P[1][0]) / 2, y: (P[0][1] + P[1][1]) / 2, rx: Math.abs(P[1][0] - P[0][0]) / 2 || 1, ry: Math.abs(P[1][1] - P[0][1]) / 2 || 1 };
}
function ellipseAt(c: { x: number; y: number; rx: number; ry: number }, f: number, n = 48): XY[] {
  return Array.from({ length: n }, (_, i) => [c.x + c.rx * f * Math.cos(i / n * Math.PI * 2), c.y + c.ry * f * Math.sin(i / n * Math.PI * 2)] as XY);
}
function lerp(a: XY, b: XY, f: number): XY { return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f]; }
/** Typical seconds per candle on this chart. */
function barSeconds(e: { candles: ChartCandle[] }): number {
  const c = e.candles, n = c.length;
  if (n < 2) return 86400;
  const diffs = c.slice(-50).map((k, i, a) => (i ? k.t - a[i - 1].t : 0)).filter((x) => x > 0).sort((a, b) => a - b);
  return diffs[Math.floor(diffs.length / 2)] || 86400;
}
function fork(kind: string, P: XY[], e: Env) {
  if (P.length < 3) return null;
  const [a, b, c] = P, mid = lerp(b, c, 0.5);
  if (kind === "inside_pitchfork") {
    // TradingView (D0 V2): the median starts at the middle of B–C and runs parallel to mid(A, B) → C, as do the tines
    const o = lerp(a, b, 0.5), dx = c[0] - o[0], dy = c[1] - o[1];
    return { m0: mid, mEnd: extend(mid, [mid[0] + dx, mid[1] + dy], e.W, e.H), bEnd: extend(b, [b[0] + dx, b[1] + dy], e.W, e.H),
             cEnd: extend(c, [c[0] + dx, c[1] + dy], e.W, e.H), handle: [o, c] as [XY, XY] };
  }
  const m0: XY = kind === "schiff_pitchfork" ? [a[0], (a[1] + b[1]) / 2] : kind === "modified_schiff_pitchfork" ? lerp(a, b, 0.5) : a;
  const dx = mid[0] - m0[0], dy = mid[1] - m0[1];
  const mEnd = extend(m0, mid, e.W, e.H);
  return { m0, mEnd, bEnd: extend(b, [b[0] + dx, b[1] + dy], e.W, e.H), cEnd: extend(c, [c[0] + dx, c[1] + dy], e.W, e.H), handle: null as [XY, XY] | null };
}
/** x of each level's time: start + step × level (beyond the candles too). */
function timeXs(_d: Drawing, e: Env, start: number | undefined, step: number, ks: number[]): number[] {
  if (start === undefined || !step) return [];
  return ks.map((k) => e.m.toX(start + step * k)).filter((x): x is number => x !== null && x >= -5 && x <= e.W + 5);
}
function speedRays(d: Drawing, P: XY[]): XY[] {
  const [a, b] = P, ks = levels(d, [0.25, 0.382, 0.5, 0.618, 0.75]);
  return [b, ...ks.map((k) => [b[0], a[1] + (b[1] - a[1]) * k] as XY), ...ks.map((k) => [a[0] + (b[0] - a[0]) * k, b[1]] as XY)];
}
function spiral(P: XY[]): XY[] {
  const [a, b] = P, r0 = Math.hypot(b[0] - a[0], b[1] - a[1]), base = Math.atan2(b[1] - a[1], b[0] - a[0]), phi = (1 + Math.sqrt(5)) / 2;
  const out: XY[] = [];
  for (let th = -4 * Math.PI; th <= 2.5 * Math.PI; th += 0.08) { const r = r0 * phi ** (th * 2 / Math.PI); if (r > 4000) break; out.push([a[0] + r * Math.cos(base + th), a[1] + r * Math.sin(base + th)]); }
  return out;
}
function square(P: XY[]): XY {
  const [a, b] = P, s = Math.max(Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1]));
  return [a[0] + Math.sign(b[0] - a[0] || 1) * s, a[1] + Math.sign(b[1] - a[1] || 1) * s];
}
function gannGrid(ctx: CanvasRenderingContext2D, d: Drawing, a: XY, b: XY, ks: number[], diagonals: boolean) {
  const w = b[0] - a[0], h = b[1] - a[1];
  ctx.fillStyle = bgOf(d, 0.05); ctx.fillRect(a[0], a[1], w, h);
  ctx.strokeRect(a[0], a[1], w, h);
  ctx.save(); ctx.globalAlpha = 0.6;
  for (const k of ks) {
    if (k <= 0 || k >= 1) continue;
    line(ctx, [a[0] + w * k, a[1]], [a[0] + w * k, b[1]]); line(ctx, [a[0], a[1] + h * k], [b[0], a[1] + h * k]);
    label(ctx, `${k}`, a[0] + w * k + 2, Math.max(a[1], b[1]) + 12); label(ctx, `${k}`, Math.min(a[0], b[0]) - 4, a[1] + h * k + 4, "right");
  }
  if (diagonals) { line(ctx, a, b); line(ctx, [a[0], b[1]], [b[0], a[1]]); }
  ctx.restore();
}
function arcs(ctx: CanvasRenderingContext2D, a: XY, b: XY) {
  const w = Math.abs(b[0] - a[0]);
  ctx.save(); ctx.globalAlpha = 0.5; ctx.beginPath(); ctx.rect(Math.min(a[0], b[0]), Math.min(a[1], b[1]), w, Math.abs(b[1] - a[1])); ctx.clip();
  for (const k of [0.5, 1]) { ctx.beginPath(); ctx.ellipse(a[0], a[1], w * k, Math.abs(b[1] - a[1]) * k, 0, 0, Math.PI * 2); ctx.stroke(); }
  ctx.restore();
}
/** Gann fan: 1×1 is the line through the two points; the others change its slope by the ratio. */
function gannRays(P: XY[]): [string, XY][] {
  const [a, b] = P, dx = b[0] - a[0], dy = b[1] - a[1];
  const R: [string, number][] = [["1x8", 1 / 8], ["1x4", 1 / 4], ["1x3", 1 / 3], ["1x2", 1 / 2], ["1x1", 1], ["2x1", 2], ["3x1", 3], ["4x1", 4], ["8x1", 8]];
  return R.map(([n, k]) => [n, [a[0] + dx, a[1] + dy * k] as XY]);
}
/** |leg c-d| / |leg a-b| as a ratio of price moves, to 3 decimals. */
function r(p: Pt[], c: number, d: number, a: number, b: number): string {
  if (!p[a] || !p[b] || !p[c] || !p[d]) return "";            // still being placed (F2)
  const den = Math.abs(p[b].p - p[a].p);
  return den ? (Math.abs(p[d].p - p[c].p) / den).toFixed(3) : "–";
}
function harmonicRatios(p: Pt[]): [number, number, string][] {
  const out: [number, number, string][] = [];
  if (p.length >= 3) out.push([0, 2, r(p, 1, 2, 0, 1)]);
  if (p.length >= 4) out.push([1, 3, r(p, 2, 3, 1, 2)]);
  if (p.length >= 5) { out.push([2, 4, r(p, 3, 4, 2, 3)]); out.push([0, 4, r(p, 1, 4, 0, 1)]); }
  return out;
}
/** TradingView's Cypher labels (D0 V17): on X–B AB/XA; on A–C XC/XA (C as an extension of XA); on B–D CD/BC;
 *  on X–D CD/XC. */
function cypherRatios(p: Pt[]): [number, number, string][] {
  const out: [number, number, string][] = [];
  if (p.length >= 3) out.push([0, 2, r(p, 1, 2, 0, 1)]);
  if (p.length >= 4) out.push([1, 3, r(p, 0, 3, 0, 1)]);
  if (p.length >= 5) { out.push([2, 4, r(p, 3, 4, 2, 3)]); out.push([0, 4, r(p, 3, 4, 0, 3)]); }
  return out;
}
/** A multi-point pattern: legs, point names, ratio labels on dashed links, optional filled triangles. */
function pattern(kind: string, lbl: string, names: string[], ratios: (p: Pt[]) => [number, number, string][], fills: number[][] = [],
                 converge = false, neckline = false, group = "patterns"): Tool {
  return {
    kind, label: lbl, group, need: names.length,
    geom: (_d, _e, P) => poly(G(), P),
    render: (ctx, d, e, P) => {
      if (P.length < 2) return;
      ctx.fillStyle = bgOf(d, 0.12);
      for (const f of fills) if (f.every((i) => P[i])) { path(ctx, f.map((i) => P[i]), true); ctx.fill(); }
      path(ctx, P); ctx.stroke();
      ctx.save(); ctx.setLineDash([4, 3]); ctx.globalAlpha = 0.7; ctx.font = "11px sans-serif"; ctx.fillStyle = d.style.color;
      for (const [i, j, txt] of ratios(d.points)) if (P[i] && P[j] && txt) { line(ctx, P[i], P[j]); const m = lerp(P[i], P[j], 0.5); label(ctx, txt, m[0], m[1] - 3, "center"); }
      if (converge && P.length >= 4) { line(ctx, P[0], extend(P[0], P[2], e.W, e.H)); line(ctx, P[1], extend(P[1], P[3], e.W, e.H)); }
      if (neckline && P.length >= 5) line(ctx, extend(P[4], P[2], e.W, e.H), extend(P[2], P[4], e.W, e.H));
      ctx.restore();
      ctx.font = "bold 12px sans-serif"; ctx.fillStyle = d.style.color;
      P.forEach((p, i) => {
        if (!names[i]) return;
        const up = i === 0 ? (P[1] ? p[1] < P[1][1] : true) : p[1] <= P[i - 1][1];
        label(ctx, names[i], p[0], p[1] + (up ? -8 : 16), "center");
      });
    },
  };
}
/** Cycle lines from the first point every (second − first), across the visible pane (and backwards too, for the
 *  time cycles, as TradingView draws them). */
function cycleXs(d: Drawing, e: Env, both = false): number[] {
  if (d.points.length < 2) return [];
  const t0 = d.points[0].t, step = Math.abs(d.points[1].t - t0);
  if (!step) return [];
  const out: number[] = [];
  let k0 = 0;
  if (both) { const x0 = e.m.toX(t0), x1 = e.m.toX(t0 + step); if (x0 !== null && x1 !== null && x1 > x0) k0 = -Math.ceil((x0 + 5) / (x1 - x0)) - 1; }
  for (let k = k0; k < 400; k++) { const x = e.m.toX(t0 + step * k); if (x === null) continue; if (x > e.W + 5) break; if (x >= -5 - (both ? e.W : 0)) out.push(x); }
  return out;
}
function sine(P: XY[], W: number): XY[] {
  const [a, b] = P, half = b[0] - a[0] || 1, amp = (b[1] - a[1]) / 2, mid = (a[1] + b[1]) / 2;
  const out: XY[] = [];
  for (let x = Math.min(a[0], 0); x <= W; x += 3) out.push([x, mid - amp * Math.cos(Math.PI * (x - a[0]) / half)]);
  return out;
}
/** Long or short position: entry, target, stop. One click places it with a target 3% and a stop 1.5% away, 20 bars
 *  wide; the handles move each. Risk/reward and, where candles exist after entry, which level was reached first. */
/** The pane's scale when a drawing is placed: price per pixel, its width and height in pixels, bars across it. */
export interface BuildScreen { pricePerPx: number; W: number; H: number; barsPerPx: number }
function position(kind: string, lbl: string, dir: 1 | -1): Tool {
  return {
    kind, label: lbl, group: "forecast", need: 1, color: dir > 0 ? "#089981" : "#F23645",
    // Sized to the chart on screen (TradingView), target 1.5 × the stop's distance (user's default), wide
    // enough that the stats sit inside and the handles stay clear of them
    build: (pts, e) => {
      const [a] = pts, s = e.screen;
      // risk/reward 1:1.5 by default (user, 7 Dec 2026)
      // the stop at least 80 px away, so the P&L label fits inside its box and the handles stay clear
      const risk = s && s.pricePerPx > 0 ? Math.min(Math.max(s.H * 0.15, 80) * s.pricePerPx, a.p * 0.3) : a.p * 0.02;
      const bars = s && s.barsPerPx > 0 ? Math.max(5, Math.round(Math.max(110, s.W * 0.1) * s.barsPerPx)) : 10;   // shorter by default (user)
      const end = a.t + barSeconds(e) * bars;
      // the 4th point is the width handle at the right end of the entry line (TradingView)
      return [a, { t: end, p: a.p + dir * risk * 1.5 }, { t: end, p: a.p - dir * risk }, { t: end, p: a.p }];
    },
    geom: (_d, _e, P) => {
      if (P.length < 3) return G();
      const x1 = P[3] ? P[3][0] : null, w1 = (x1 ?? P[1][0]) - P[0][0], w2 = (x1 ?? P[2][0]) - P[0][0];
      return box(box(G(), P[0][0], P[0][1], w1, P[1][1] - P[0][1]), P[0][0], P[0][1], w2, P[2][1] - P[0][1]);
    },
    // TradingView's look (user, 7 Dec): pale target and stop boxes, a green pill above the target, a red one below the
    // stop, and the P&L pill under the entry line, green or red by its sign
    render: (ctx, d, e, P) => {
      if (P.length < 3) return;
      const [en, tg, st] = d.points, x1 = P[3] ? P[3][0] : Math.max(P[1][0], P[2][0]), w = x1 - P[0][0], o = d.style as Partial<PositionInputs> & { compact?: boolean };
      ctx.fillStyle = "rgba(8, 153, 129, 0.2)"; ctx.fillRect(P[0][0], P[0][1], w, P[1][1] - P[0][1]);
      ctx.fillStyle = "rgba(242, 54, 69, 0.2)"; ctx.fillRect(P[0][0], P[0][1], w, P[2][1] - P[0][1]);
      ctx.save(); ctx.strokeStyle = "#787B86"; ctx.lineWidth = 1; line(ctx, P[0], [x1, P[0][1]]); ctx.restore();
      const ps = positionStats(dir, en, tg.p, st.p, Math.max(tg.t, st.t), e.candles, o), num = (x: number) => String(Number(x.toFixed(2)));
      const leg = (name: string, l: typeof ps.target) => (o.compact ? `${name}: ${fmt(l.price)}` : `${name}: ${fmt(l.price)} (${Math.abs(l.pct).toFixed(2)}%) ${l.ticks}, Amount: ${fmt(l.amount)}`);
      const cx = P[0][0] + w / 2, tUp = P[1][1] < P[0][1], sUp = P[2][1] < P[0][1];
      pill(ctx, [leg("Target", ps.target)], cx, P[1][1] + (tUp ? -6 : 6), tUp, "#089981", e.W, e.H);
      const rr = `Risk/reward ratio: ${ps.rr === null ? "–" : num(ps.rr)}`;
      const pnl = ps.status === "open" ? "Open PnL" : "Closed PnL";
      const mid = o.compact ? [rr] : [`${pnl}: ${fmt(ps.pnl)}, Qty: ${ps.qty}`, rr, "Theoretical · not an order"];
      const [mTop, mH] = pill(ctx, mid, cx, P[0][1] + (sUp ? -10 : 10), sUp, ps.pnl < 0 ? "#F23645" : "#089981", e.W, e.H);
      // the stop's pill sits beyond its box edge, and beyond the P&L pill when the box is too small to hold it
      pill(ctx, [leg("Stop", ps.stop)], cx, sUp ? Math.min(P[2][1] - 6, mTop - 4) : Math.max(P[2][1] + 6, mTop + mH + 4), sUp, "#F23645", e.W, e.H);
    },
  };
}
interface Ghost { x: number; o: number; h: number; l: number; c: number; w: number }
/** Bars pattern: the candles between the first two points, copied so the first opens at the third point. */
function ghostBars(d: Drawing, e: Env): Ghost[] {
  if (d.points.length < 3) return [];
  const [a, b, c] = d.points, lo = Math.min(a.t, b.t), hi = Math.max(a.t, b.t);
  const src = e.candles.filter((k) => k.t >= lo && k.t <= hi);
  if (!src.length) return [];
  const step = barSeconds(e), x0 = e.m.toX(c.t), x1 = e.m.toX(c.t + step);
  if (x0 === null || x1 === null) return [];
  const bw = Math.max(1, (x1 - x0) * 0.7), o = d.style as { mirrored?: boolean; flipped?: boolean };
  const y = (p: number) => e.m.toY(p) ?? 0;
  return copyBars(src, c.p, !!o.mirrored, !!o.flipped).map((k, i) => ({ x: (e.m.toX(c.t + step * i) ?? x0), o: y(k.o), h: y(k.h), l: y(k.l), c: y(k.c), w: bw }));
}
/** Ghost feed: imagined candles along the path, about one per bar width. */
function feedBars(P: XY[], e: Env, d?: Drawing): Ghost[] {
  const o = (d?.style ?? {}) as { candleSize?: number; variance?: number }, size = o.candleSize ?? 1, vary = o.variance ?? 1;
  const step = barSeconds(e), t0 = e.m.fromX(P[0][0]), x1 = t0 === null ? null : e.m.toX(t0 + step);
  const bw = x1 !== null ? Math.max(3, x1 - P[0][0]) : 8;
  const out: Ghost[] = [];
  let prev = P[0][1];
  for (let i = 1; i < P.length; i++) {
    const n = Math.max(1, Math.round(Math.abs(P[i][0] - P[i - 1][0]) / bw));
    for (let k = 1; k <= n; k++) {
      const q = lerp(P[i - 1], P[i], k / n), wig = ((k * 7919) % 5 - 2) * 1.5 * vary;
      const close = q[1] + wig;
      out.push({ x: q[0], o: prev, c: close, h: Math.min(prev, close) - (3 + Math.abs(wig)) * size, l: Math.max(prev, close) + (3 + Math.abs(wig)) * size, w: bw * 0.7 });
      prev = close;
    }
  }
  return out;
}
function drawGhost(ctx: CanvasRenderingContext2D, d: Drawing, bars: Ghost[]) {
  ctx.save(); ctx.globalAlpha = 0.55;
  const mode = ((d.style as { mode?: BarsMode }).mode ?? "candles") as BarsMode;
  if (mode.startsWith("line_")) {
    const pick = (k: Ghost) => (mode === "line_open" ? k.o : mode === "line_high" ? k.h : mode === "line_low" ? k.l : mode === "line_hl2" ? (k.h + k.l) / 2 : k.c);
    ctx.globalAlpha = 0.8; ctx.strokeStyle = d.style.color; path(ctx, bars.map((k) => [k.x, pick(k)] as XY)); ctx.stroke(); ctx.restore(); return;
  }
  for (const k of bars) {
    if (mode !== "candles") {
      const up = k.c <= k.o; ctx.strokeStyle = up ? "#22c55e" : "#ef4444"; line(ctx, [k.x, k.h], [k.x, k.l]);
      if (mode === "oc_bars") { line(ctx, [k.x - k.w / 2, k.o], [k.x, k.o]); line(ctx, [k.x, k.c], [k.x + k.w / 2, k.c]); }
      continue;
    }
    const up = k.c <= k.o;                                   // pixel y: smaller is higher
    ctx.strokeStyle = up ? "#22c55e" : "#ef4444"; ctx.fillStyle = up ? "rgba(34,197,94,0.35)" : "rgba(239,68,68,0.35)";
    line(ctx, [k.x, k.h], [k.x, k.l]);
    ctx.fillRect(k.x - k.w / 2, Math.min(k.o, k.c), k.w, Math.max(1, Math.abs(k.c - k.o)));
  }
  ctx.restore();
}
type RegLine = { k: "base" | "upper" | "lower"; a: XY; b: XY };
const regOpts = (d: Drawing) => {
  const s = d.style as { upperDev?: number; lowerDev?: number; useUpper?: boolean; useLower?: boolean; source?: Source; pearson?: boolean; extendLeft?: boolean; extendRight?: boolean; fill?: boolean };
  return { upper: s.upperDev ?? 2, lower: s.lowerDev ?? -2, useUpper: s.useUpper !== false, useLower: s.useLower !== false, source: s.source ?? "close",
           pearson: s.pearson !== false, extendLeft: !!s.extendLeft, extendRight: !!s.extendRight, fill: s.fill !== false };
};
/** The regression trend's lines (D7): base, upper and lower at their deviations, extended when set. */
function regLines(d: Drawing, e: Env): RegLine[] {
  if (!d.points[0]) return [];
  const o = regOpts(d), r = regressionOf(e.candles, d.points[0].t, d.points[1]?.t ?? d.points[0].t, o.source);
  if (!r) return [];
  const out: RegLine[] = [];
  for (const [k, dev, on] of [["upper", o.upper, o.useUpper], ["base", 0, true], ["lower", o.lower, o.useLower]] as [RegLine["k"], number, boolean][]) {
    if (!on) continue;
    let a = e.xy({ t: r.start.t, p: r.start.p + dev * r.sd }), b = e.xy({ t: r.end.t, p: r.end.p + dev * r.sd });
    if (!a || !b) continue;
    if (o.extendRight) b = extend(a, b, e.W, e.H);
    if (o.extendLeft) a = extend(b, a, e.W, e.H);
    out.push({ k, a, b });
  }
  return out;
}
function vwapLine(d: Drawing, e: Env): XY[] {
  if (!d.points.length) return [];
  let pv = 0, vv = 0;
  const out: XY[] = [];
  for (const c of e.candles) {
    if (c.t < d.points[0].t) continue;
    const v = c.v ?? 0; pv += ((c.h + c.l + c.c) / 3) * v; vv += v;
    if (!vv) continue;
    const xy = e.xy({ t: c.t, p: pv / vv }); if (xy) out.push(xy);
  }
  return out;
}
/** Volume by price between two times: 24 rows, point of control and the 70% value area. */
export function profileRows(e: Env, t0: number, t1: number) {
  const lo = Math.min(t0, t1), hi = Math.max(t0, t1);
  const cs = e.candles.filter((c) => c.t >= lo && c.t <= hi && (c.v ?? 0) > 0);
  if (!cs.length) return null;
  const pl = Math.min(...cs.map((c) => c.l)), ph = Math.max(...cs.map((c) => c.h)), n = 24, step = (ph - pl) / n || 1;
  const vol = new Array(n).fill(0);
  for (const c of cs) {
    const a = Math.max(0, Math.floor((c.l - pl) / step)), b = Math.min(n - 1, Math.floor((c.h - pl) / step));
    for (let i = a; i <= b; i++) vol[i] += (c.v ?? 0) / (b - a + 1);
  }
  const poc = vol.indexOf(Math.max(...vol)), total = vol.reduce((s, v) => s + v, 0);
  let inVa = vol[poc], up = poc, dn = poc;
  while (inVa < total * 0.7 && (up < n - 1 || dn > 0)) {
    const nu = up < n - 1 ? vol[up + 1] : -1, nd = dn > 0 ? vol[dn - 1] : -1;
    if (nu >= nd) { up++; inVa += nu; } else { dn--; inVa += nd; }
  }
  return { pl, step, vol, poc, dn, up, max: Math.max(...vol) };
}
function profile(ctx: CanvasRenderingContext2D, d: Drawing, e: Env, t0: number, t1: number, x0: number, w: number) {
  const pr = profileRows(e, t0, t1);
  ctx.save(); ctx.setLineDash([3, 3]); ctx.globalAlpha = 0.5; line(ctx, [x0, 0], [x0, e.H]); line(ctx, [x0 + w, 0], [x0 + w, e.H]); ctx.restore();
  if (!pr) return;
  const width = Math.min(w, 220) * 0.9;
  pr.vol.forEach((v, i) => {
    const yTop = e.m.toY(pr.pl + pr.step * (i + 1)), yBot = e.m.toY(pr.pl + pr.step * i);
    if (yTop === null || yBot === null) return;
    const inVa = i >= pr.dn && i <= pr.up;
    ctx.fillStyle = i === pr.poc ? rgba("#f5b942", 0.75) : rgba(d.style.color, inVa ? 0.45 : 0.18);
    ctx.fillRect(x0, yTop + 0.5, width * v / pr.max, Math.max(1, yBot - yTop - 1));
  });
  const yp = e.m.toY(pr.pl + pr.step * (pr.poc + 0.5));
  if (yp !== null) { ctx.strokeStyle = "#f5b942"; line(ctx, [x0, yp], [x0 + w, yp]); ctx.fillStyle = "#f5b942"; ctx.font = "10px sans-serif"; label(ctx, `POC ${fmt(pr.pl + pr.step * (pr.poc + 0.5))} · approx.`, x0 + w - 2, yp - 3, "right"); }
}
function profileBox(e: Env, t0: number, t1: number, x0: number, w: number): Geom {
  const pr = profileRows(e, t0, t1), g = G();
  if (!pr) return g;
  const top = e.m.toY(pr.pl + pr.step * pr.vol.length), bot = e.m.toY(pr.pl);
  return top === null || bot === null ? g : box(g, x0, top, Math.max(10, Math.min(w, 220) * 0.9), bot - top);
}

// ── D5: level tools with their own level sets ─────────────────────────────────────────────────────────────────────
// A drawing with `style.levels` (every one made since D5) draws through these; one made before keeps the code above.
type LG = { geom: Tool["geom"]; render: Tool["render"] };
const onLevels = (spec: LevelSpec) => spec.levels.filter((l) => l.on);
function levelText(ctx: CanvasRenderingContext2D, spec: LevelSpec, txt: string, x0: number, x1: number, y: number, color: string) {
  if (!txt) return;
  ctx.save(); ctx.setLineDash([]); ctx.fillStyle = color; ctx.font = "11px sans-serif";
  const at = spec.labelsAt;
  label(ctx, txt, at === "left" ? x0 + 4 : at === "right" ? x1 - 4 : (x0 + x1) / 2, y - 3, at === "left" ? "left" : at === "right" ? "right" : "center");
  ctx.restore();
}
/** Horizontal price levels between x0 and x1 (or the pane's edges when extended), with fills between neighbours. */
function priceLevels(ctx: CanvasRenderingContext2D, d: Drawing, e: Env, spec: LevelSpec, x0: number, x1: number, priceOf: (v: number) => number) {
  const xa = spec.extendLeft ? 0 : x0, xb = spec.extendRight ? e.W : x1;
  const ls = onLevels(spec).map((l) => ({ l, price: priceOf(l.v), y: e.m.toY(priceOf(l.v)) })).filter((q) => q.y !== null) as { l: Level; price: number; y: number }[];
  ls.sort((a, b) => a.y - b.y);
  if (spec.fill) ls.forEach((q, i) => { if (!i) return; ctx.fillStyle = rgbaS(levelColor(d, spec, q.l), spec.fillOpacity); ctx.fillRect(xa, ls[i - 1].y, xb - xa, q.y - ls[i - 1].y); });
  for (const q of ls) {
    const c = levelColor(d, spec, q.l);
    ctx.save(); ctx.strokeStyle = c; line(ctx, [xa, q.y], [xb, q.y]); ctx.restore();
    levelText(ctx, spec, levelLabel(spec, q.l.v, q.price), xa, xb, q.y, c);
  }
}
function priceLevelGeom(d: Drawing, e: Env, spec: LevelSpec, x0: number, x1: number, priceOf: (v: number) => number): Geom {
  const g = G(), xa = spec.extendLeft ? 0 : x0, xb = spec.extendRight ? e.W : x1;
  for (const l of onLevels(spec)) { const y = e.m.toY(priceOf(l.v)); if (y !== null) seg(g, [xa, y], [xb, y]); }
  return g;
}
const retrPrice = (d: Drawing, spec: LevelSpec) => { const a = d.points[0].p, b = d.points[1].p; return (v: number) => (spec.reverse ? a + (b - a) * v : b + (a - b) * v); };
const extPrice = (d: Drawing, spec: LevelSpec) => { const m = d.points[1].p - d.points[0].p, c = d.points[2].p; return (v: number) => (spec.reverse ? c - m * v : c + m * v); };
/** Vertical time levels (time zones): bands between neighbours, labels at the bottom. */
function timeLevels(ctx: CanvasRenderingContext2D, d: Drawing, e: Env, spec: LevelSpec, start: number, step: number, labelY: number) {
  const xs = onLevels(spec).map((l) => ({ l, x: e.m.toX(start + step * l.v) })).filter((q) => q.x !== null) as { l: Level; x: number }[];
  xs.sort((a, b) => a.x - b.x);
  if (spec.fill) xs.forEach((q, i) => { if (!i) return; ctx.fillStyle = rgbaS(levelColor(d, spec, q.l), spec.fillOpacity); ctx.fillRect(xs[i - 1].x, 0, q.x - xs[i - 1].x, e.H); });
  for (const q of xs) { const c = levelColor(d, spec, q.l); ctx.save(); ctx.strokeStyle = c; line(ctx, [q.x, 0], [q.x, e.H]); ctx.restore(); if (spec.showLevels) levelText(ctx, { ...spec, labelsAt: "left" }, levelLabel({ ...spec, showPrices: false }, q.l.v), q.x, q.x, labelY, c); }
}
function timeGeom(d: Drawing, e: Env, spec: LevelSpec, start: number, step: number): Geom {
  const g = G(); for (const l of onLevels(spec)) { const x = e.m.toX(start + step * l.v); if (x !== null) seg(g, [x, 0], [x, e.H]); } return g;
}
/** Rings (circles, arcs, wedge): annulus fills between neighbours, labels below each. */
function rings(ctx: CanvasRenderingContext2D, d: Drawing, spec: LevelSpec, cx: number, cy: number, rx: number, ry: number, a0: number, a1: number, labels: (l: Level, r: number) => XY | null) {
  const ls = onLevels(spec).slice().sort((a, b) => a.v - b.v);
  if (spec.fill) ls.forEach((l, i) => {
    const inner = i ? ls[i - 1].v : 0;
    ctx.beginPath(); ctx.ellipse(cx, cy, Math.max(0.5, rx * l.v), Math.max(0.5, ry * l.v), 0, a0, a1);
    if (inner > 0) ctx.ellipse(cx, cy, Math.max(0.5, rx * inner), Math.max(0.5, ry * inner), 0, a1, a0, true); else ctx.lineTo(cx, cy);
    ctx.closePath(); ctx.fillStyle = rgbaS(levelColor(d, spec, l), spec.fillOpacity); ctx.fill();
  });
  for (const l of ls) {
    const c = levelColor(d, spec, l);
    ctx.save(); ctx.strokeStyle = c; ctx.beginPath(); ctx.ellipse(cx, cy, Math.max(0.5, rx * l.v), Math.max(0.5, ry * l.v), 0, a0, a1); ctx.stroke(); ctx.restore();
    const at = labels(l, rx * l.v); if (at && spec.showLevels) { ctx.save(); ctx.fillStyle = c; ctx.font = "11px sans-serif"; label(ctx, levelLabel({ ...spec, showPrices: false }, l.v), at[0], at[1], "center"); ctx.restore(); }
  }
}
/** Rays from an origin through points (fans), fills between neighbours. */
function rays(ctx: CanvasRenderingContext2D, d: Drawing, e: Env, spec: LevelSpec, o: XY, through: { l: Level; q: XY }[], labelText = true) {
  const ends = through.map(({ l, q }) => ({ l, q, end: extend(o, q, e.W, e.H) }));
  if (spec.fill) {
    const sorted = ends.slice().sort((a, b) => Math.atan2(a.q[1] - o[1], a.q[0] - o[0]) - Math.atan2(b.q[1] - o[1], b.q[0] - o[0]));
    sorted.forEach((r, i) => { if (!i) return; ctx.fillStyle = rgbaS(levelColor(d, spec, r.l), spec.fillOpacity); path(ctx, [o, sorted[i - 1].end, r.end], true); ctx.fill(); });
  }
  for (const r of ends) {
    const c = levelColor(d, spec, r.l); ctx.save(); ctx.strokeStyle = c; line(ctx, o, r.end); ctx.restore();
    if (labelText && spec.showLevels) { ctx.save(); ctx.fillStyle = c; ctx.font = "11px sans-serif"; label(ctx, levelLabel({ ...spec, showPrices: false }, r.l.v), r.q[0] + 4, r.q[1] - 3); ctx.restore(); }
  }
}
const forkLines = (kind: string, P: XY[], e: Env, spec: LevelSpec) => {
  const f = fork(kind, P, e)!, [, b, c] = P, mid = lerp(b, c, 0.5), dx = f.mEnd[0] - f.m0[0], dy = f.mEnd[1] - f.m0[1];
  const len = Math.hypot(dx, dy) || 1, ux = dx / len, uy = dy / len;
  // each level k: lines through mid ± k × (tine offset), parallel to the median, from the B–C line outwards
  const out: { l: Level; side: number; a: XY; b: XY }[] = [];
  for (const l of onLevels(spec)) for (const side of [-1, 1]) {
    const toward = side > 0 ? b : c, start: XY = [mid[0] + (toward[0] - mid[0]) * l.v, mid[1] + (toward[1] - mid[1]) * l.v];
    const back: XY = spec.extendLeft ? extend([start[0] + ux, start[1] + uy], start, e.W, e.H) : start;
    out.push({ l, side, a: back, b: extend(start, [start[0] + ux, start[1] + uy], e.W, e.H) });
  }
  return { f, out };
};
const LEVEL_TOOLS: Record<string, LG> = {
  fib_retracement: {
    geom: (d, e, P) => (two(P) ? priceLevelGeom(d, e, levelSpec(d), Math.min(P[0][0], P[1][0]), Math.max(P[0][0], P[1][0]), retrPrice(d, levelSpec(d))) : G()),
    render: (ctx, d, e, P) => {
      if (!two(P)) return; const spec = levelSpec(d);
      ctx.save(); ctx.setLineDash([4, 3]); line(ctx, P[0], P[1]); ctx.restore();
      priceLevels(ctx, d, e, spec, Math.min(P[0][0], P[1][0]), Math.max(P[0][0], P[1][0]), retrPrice(d, spec));
    } },
  fib_extension: {
    geom: (d, e, P) => { const g = G(); if (two(P)) seg(g, P[0], P[1]); if (P.length >= 3) { seg(g, P[1], P[2]); const sp = levelSpec(d), w = Math.abs(P[1][0] - P[0][0]); g.segs.push(...priceLevelGeom(d, e, sp, P[2][0], P[2][0] + w, extPrice(d, sp)).segs); } return g; },
    render: (ctx, d, e, P) => {
      if (!two(P)) return; ctx.save(); ctx.setLineDash([4, 3]); line(ctx, P[0], P[1]); if (P.length >= 3) line(ctx, P[1], P[2]); ctx.restore();
      if (P.length < 3) return; const spec = levelSpec(d), w = Math.abs(P[1][0] - P[0][0]);
      priceLevels(ctx, d, e, spec, P[2][0], P[2][0] + Math.max(w, 40), extPrice(d, spec));
    } },
  fib_channel: {
    geom: (d, e, P) => { const g = G(); if (two(P)) seg(g, P[0], P[1]); for (const q of channelLevels(d, e)) seg(g, q.a, q.b); return g; },
    render: (ctx, d, e, P) => {
      if (!two(P)) return; const spec = levelSpec(d), qs = channelLevels(d, e);
      if (spec.fill) qs.forEach((q, i) => { if (!i) return; ctx.fillStyle = rgbaS(levelColor(d, spec, q.l), spec.fillOpacity); path(ctx, [qs[i - 1].a, qs[i - 1].b, q.b, q.a], true); ctx.fill(); });
      for (const q of qs) { const c = levelColor(d, spec, q.l); ctx.save(); ctx.strokeStyle = c; line(ctx, q.a, q.b); ctx.restore(); levelText(ctx, spec, levelLabel(spec, q.l.v, q.price), q.a[0], q.b[0], q.a[1] + (q.b[1] - q.a[1]) * (spec.labelsAt === "right" ? 1 : spec.labelsAt === "center" ? 0.5 : 0), c); }
    } },
  fib_time_zone: {
    geom: (d, e) => (d.points.length < 2 ? G() : timeGeom(d, e, levelSpec(d), d.points[0].t, d.points[1].t - d.points[0].t)),
    render: (ctx, d, e) => { if (d.points.length >= 2) timeLevels(ctx, d, e, levelSpec(d), d.points[0].t, d.points[1].t - d.points[0].t, e.H - 3); } },
  trend_fib_time: {
    geom: (d, e, P) => { const g = poly(G(), P); if (d.points.length >= 3) g.segs.push(...timeGeom(d, e, levelSpec(d), d.points[2].t, d.points[1].t - d.points[0].t).segs); return g; },
    render: (ctx, d, e, P) => { ctx.save(); ctx.setLineDash([4, 3]); path(ctx, P); ctx.stroke(); ctx.restore(); if (d.points.length >= 3) timeLevels(ctx, d, e, levelSpec(d), d.points[2].t, d.points[1].t - d.points[0].t, 14); } },
  fib_circles: {
    geom: (d, _e, P) => (two(P) ? poly(G(), ellipseAt(fibCircle(P), 1), true) : G()),
    render: (ctx, d, _e, P) => {
      if (!two(P)) return; const c = fibCircle(P);
      ctx.save(); ctx.setLineDash([4, 3]); line(ctx, P[0], P[1]); ctx.restore();
      rings(ctx, d, levelSpec(d), c.x, c.y, c.rx, c.ry, 0, Math.PI * 2, (l) => [c.x, c.y + c.ry * l.v + 12]);
    } },
  fib_speed_arcs: {
    geom: (d, _e, P) => { const g = G(); if (two(P)) { seg(g, P[0], P[1]); g.circles.push([P[0][0], P[0][1], Math.hypot(P[1][0] - P[0][0], P[1][1] - P[0][1])]); } return g; },
    render: (ctx, d, _e, P) => {
      if (!two(P)) return; line(ctx, P[0], P[1]);
      const r = Math.hypot(P[1][0] - P[0][0], P[1][1] - P[0][1]), up = P[1][1] < P[0][1], full = !!(d.style as { fullCircles?: boolean }).fullCircles;
      const [a0, a1] = full ? [0, Math.PI * 2] : up ? [Math.PI, Math.PI * 2] : [0, Math.PI];
      rings(ctx, d, levelSpec(d), P[0][0], P[0][1], r, r, a0, a1, (_l, rr) => [P[0][0], P[0][1] + (up ? -rr - 3 : rr + 12)]);
    } },
  fib_wedge: {
    geom: (_d, _e, P) => { const g = G(); if (two(P)) seg(g, P[0], P[1]); if (P.length >= 3) seg(g, P[0], P[2]); return g; },
    render: (ctx, d, _e, P) => {
      if (!two(P)) return; line(ctx, P[0], P[1]); if (P.length < 3) return; line(ctx, P[0], P[2]);
      const r = Math.hypot(P[1][0] - P[0][0], P[1][1] - P[0][1]);
      const a1 = Math.atan2(P[1][1] - P[0][1], P[1][0] - P[0][0]), a2 = Math.atan2(P[2][1] - P[0][1], P[2][0] - P[0][0]);
      const mid = (Math.min(a1, a2) + Math.max(a1, a2)) / 2;
      rings(ctx, d, levelSpec(d), P[0][0], P[0][1], r, r, Math.min(a1, a2), Math.max(a1, a2), (_l, rr) => [P[0][0] + rr * Math.cos(mid), P[0][1] + rr * Math.sin(mid)]);
    } },
  fib_speed_fan: {
    geom: (d, e, P) => { const g = G(); if (two(P)) for (const r of speedFanRays(d, P)) seg(g, P[0], extend(P[0], r.q, e.W, e.H)); return g; },
    render: (ctx, d, e, P) => {
      if (!two(P)) return; const spec = levelSpec(d);
      if ((d.style as { grid?: boolean }).grid !== false) { ctx.save(); ctx.setLineDash([3, 3]); ctx.globalAlpha = 0.45; ctx.strokeRect(P[0][0], P[0][1], P[1][0] - P[0][0], P[1][1] - P[0][1]); ctx.restore(); }
      rays(ctx, d, e, spec, P[0], speedFanRays(d, P));
    } },
  pitchfan: {
    geom: (d, e, P) => { const g = G(); if (P.length >= 3) for (const r of pitchfanRays(d, P)) seg(g, P[0], extend(P[0], r.q, e.W, e.H)); else if (two(P)) seg(g, P[0], P[1]); return g; },
    render: (ctx, d, e, P) => {
      if (P.length < 3) { if (two(P)) line(ctx, P[0], P[1]); return; }
      ctx.save(); ctx.setLineDash([4, 3]); line(ctx, P[1], P[2]); ctx.restore();
      const mid = lerp(P[1], P[2], 0.5); line(ctx, P[0], extend(P[0], mid, e.W, e.H));
      rays(ctx, d, e, levelSpec(d), P[0], pitchfanRays(d, P));
    } },
  ...Object.fromEntries((["pitchfork", "schiff_pitchfork", "modified_schiff_pitchfork", "inside_pitchfork"] as const).map((kind) => [kind, {
    geom: (d, e, P) => {
      if (P.length < 3) return two(P) ? seg(G(), P[0], P[1]) : G();
      const { f, out } = forkLines(kind, P, e, levelSpec(d)), g = seg(G(), f.m0, f.mEnd);
      for (const q of out) seg(g, q.a, q.b);
      return poly(g, [P[0], P[1], P[2]]);
    },
    render: (ctx, d, e, P) => {
      if (P.length < 3) { if (two(P)) line(ctx, P[0], P[1]); return; }
      const spec = levelSpec(d), { f, out } = forkLines(kind, P, e, spec);
      if (spec.fill) for (const side of [-1, 1]) {
        const ls = out.filter((q) => q.side === side).sort((a, b) => a.l.v - b.l.v);
        let prevA: XY = lerp(P[1], P[2], 0.5), prevB: XY = f.mEnd;      // from the median, starting on the B–C line
        for (const q of ls) { ctx.fillStyle = rgbaS(levelColor(d, spec, q.l), spec.fillOpacity); path(ctx, [prevA, prevB, q.b, q.a], true); ctx.fill(); prevA = q.a; prevB = q.b; }
      }
      ctx.save(); if (!spec.oneColor) ctx.strokeStyle = "#F23645"; line(ctx, f.m0, f.mEnd); ctx.restore();   // TradingView's median is red
      for (const q of out) { ctx.save(); ctx.strokeStyle = levelColor(d, spec, q.l); line(ctx, q.a, q.b); ctx.restore(); }
      ctx.save(); ctx.setLineDash([4, 3]); line(ctx, P[1], P[2]);
      if (f.handle) { line(ctx, P[0], P[1]); line(ctx, f.handle[0], f.handle[1]); } else if (f.m0 !== P[0]) line(ctx, P[0], f.m0);
      ctx.restore();
    },
  } as LG])),
};
function channelLevels(d: Drawing, e: Env) {
  if (d.points.length < 3) return [];
  const spec = levelSpec(d), [a, b, c] = d.points, at = b.t === a.t ? a.p : a.p + ((c.t - a.t) / (b.t - a.t)) * (b.p - a.p), off = c.p - at;
  const out: { l: Level; a: XY; b: XY; price: number }[] = [];
  for (const l of onLevels(spec)) {
    const q0 = e.xy({ t: a.t, p: a.p + off * l.v }), q1 = e.xy({ t: b.t, p: b.p + off * l.v });
    if (!q0 || !q1) continue;
    out.push({ l, a: spec.extendLeft ? extend(q1, q0, e.W, e.H) : q0, b: spec.extendRight ? extend(q0, q1, e.W, e.H) : q1, price: a.p + off * l.v });
  }
  return out.sort((x, y) => x.l.v - y.l.v);
}
function speedFanRays(d: Drawing, P: XY[]): { l: Level; q: XY }[] {
  const [a, b] = P, spec = levelSpec(d), time = timeLevelsOf(d) ?? spec.levels;
  return [...onLevels(spec).map((l) => ({ l, q: [b[0], a[1] + (b[1] - a[1]) * l.v] as XY })),
          ...time.filter((l) => l.on).map((l) => ({ l, q: [a[0] + (b[0] - a[0]) * l.v, b[1]] as XY }))].filter((r) => r.q[0] !== a[0] || r.q[1] !== a[1]);
}
function pitchfanRays(d: Drawing, P: XY[]): { l: Level; q: XY }[] {
  const mid = lerp(P[1], P[2], 0.5), out: { l: Level; q: XY }[] = [];
  for (const l of onLevels(levelSpec(d))) for (const to of [P[1], P[2]]) out.push({ l, q: [mid[0] + (to[0] - mid[0]) * l.v, mid[1] + (to[1] - mid[1]) * l.v] });
  return out;
}
// ── D6: Gann tools with their own levels, fans and arcs ───────────────────────────────────────────────────────────
function gannBox(d: Drawing, e: Env, P: XY[], g: GannSpec, ctx: CanvasRenderingContext2D | null): Geom {
  const out = G(), [a, b] = P, w = b[0] - a[0], h = b[1] - a[1];
  box(out, a[0], a[1], w, h);
  const ps = g.levels.filter((l) => l.on).sort((x, y) => x.v - y.v), ts = g.timeLevels.filter((l) => l.on).sort((x, y) => x.v - y.v);
  if (ctx) {
    if (g.fillPrice) ps.forEach((l, i) => { if (!i) return; ctx.fillStyle = rgbaS(gannColor(d, l.color), g.opacity); ctx.fillRect(a[0], a[1] + h * ps[i - 1].v, w, h * (l.v - ps[i - 1].v)); });
    if (g.fillTime) ts.forEach((l, i) => { if (!i) return; ctx.fillStyle = rgbaS(gannColor(d, l.color), g.opacity); ctx.fillRect(a[0] + w * ts[i - 1].v, a[1], w * (l.v - ts[i - 1].v), h); });
    ctx.font = "11px sans-serif";
  }
  for (const l of ps) {
    const y = a[1] + h * l.v; seg(out, [a[0], y], [b[0], y]);
    if (ctx) { ctx.save(); ctx.strokeStyle = gannColor(d, l.color); line(ctx, [a[0], y], [b[0], y]); if (g.showLabels) { ctx.fillStyle = ctx.strokeStyle; label(ctx, `${l.v}`, Math.min(a[0], b[0]) - 4, y + 4, "right"); } ctx.restore(); }
  }
  for (const l of ts) {
    const x = a[0] + w * l.v; seg(out, [x, a[1]], [x, b[1]]);
    if (ctx) { ctx.save(); ctx.strokeStyle = gannColor(d, l.color); line(ctx, [x, a[1]], [x, b[1]]); if (g.showLabels) { ctx.fillStyle = ctx.strokeStyle; label(ctx, `${l.v}`, x, Math.max(a[1], b[1]) + 12, "center"); } ctx.restore(); }
  }
  if (g.angles) { seg(out, a, b); seg(out, [a[0], b[1]], [b[0], a[1]]); if (ctx) { line(ctx, a, b); line(ctx, [a[0], b[1]], [b[0], a[1]]); } }
  void e;
  return out;
}
function gannSquare(d: Drawing, P: XY[], g: GannSpec, fixed: boolean, ctx: CanvasRenderingContext2D | null): Geom {
  const out = G(), a = P[0], b = fixed ? square(P) : P[1], w = b[0] - a[0], h = b[1] - a[1], ux = w / 5, uy = h / 5;
  box(out, a[0], a[1], w, h);
  if (ctx) {
    ctx.save(); ctx.beginPath(); ctx.rect(Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.abs(w), Math.abs(h)); ctx.clip();
    const arcs = g.arcs.filter((x) => x.on).map((x) => ({ x, r: arcRadius(x.name) })).sort((p, q) => p.r - q.r);
    if (g.fill) arcs.forEach(({ x, r }, i) => {
      const r0 = i ? arcs[i - 1].r : 0;
      ctx.beginPath(); ctx.ellipse(a[0], a[1], Math.abs(ux) * r, Math.abs(uy) * r, 0, 0, Math.PI * 2);
      if (r0 > 0) ctx.ellipse(a[0], a[1], Math.abs(ux) * r0, Math.abs(uy) * r0, 0, Math.PI * 2, 0, true);
      ctx.fillStyle = rgbaS(gannColor(d, x.color), g.opacity); ctx.fill();
    });
    for (const { x, r } of arcs) { ctx.strokeStyle = gannColor(d, x.color); ctx.beginPath(); ctx.ellipse(a[0], a[1], Math.abs(ux) * r, Math.abs(uy) * r, 0, 0, Math.PI * 2); ctx.stroke(); }
    ctx.restore();
    ctx.font = "11px sans-serif";
  }
  for (const l of g.levels.filter((q) => q.on)) {
    const x = a[0] + ux * l.v, y = a[1] + uy * l.v;
    seg(out, [x, a[1]], [x, b[1]]); seg(out, [a[0], y], [b[0], y]);
    if (ctx) { ctx.save(); ctx.strokeStyle = gannColor(d, l.color); ctx.globalAlpha = 0.7; line(ctx, [x, a[1]], [x, b[1]]); line(ctx, [a[0], y], [b[0], y]); ctx.restore(); }
  }
  for (const f of g.fans.filter((q) => q.on)) {
    const [p, t] = ratioOf(f.name), k = Math.min(5 / t, 5 / p), end: XY = [a[0] + ux * t * k, a[1] + uy * p * k];
    seg(out, a, end);
    if (ctx) { ctx.save(); ctx.strokeStyle = gannColor(d, f.color); line(ctx, a, end); if (g.showLabels) { ctx.fillStyle = ctx.strokeStyle; label(ctx, f.name, end[0] + 3, end[1] - 3); } ctx.restore(); }
  }
  return out;
}
function gannFan(d: Drawing, e: Env, P: XY[], g: GannSpec, ctx: CanvasRenderingContext2D | null): Geom {
  const out = G(), [a, b] = P, dx = b[0] - a[0], dy = b[1] - a[1];
  if (ctx) ctx.font = "11px sans-serif";
  for (const f of g.fans.filter((q) => q.on)) {
    const [p, t] = ratioOf(f.name), q: XY = [a[0] + dx, a[1] + dy * (p / t)], end = extend(a, q, e.W, e.H);
    seg(out, a, end);
    if (ctx) { ctx.save(); ctx.strokeStyle = gannColor(d, f.color); line(ctx, a, end); if (g.showLabels) { ctx.fillStyle = ctx.strokeStyle; label(ctx, f.name, q[0] + 3, q[1] - 3); } ctx.restore(); }
  }
  return out;
}
const GANN_TOOLS: Record<string, LG> = {
  gann_box: { geom: (d, e, P) => (two(P) ? gannBox(d, e, P, gannSpec(d), null) : G()), render: (ctx, d, e, P) => { if (two(P)) gannBox(d, e, P, gannSpec(d), ctx); } },
  gann_square: { geom: (d, _e, P) => (two(P) ? gannSquare(d, P, gannSpec(d), false, null) : G()), render: (ctx, d, _e, P) => { if (two(P)) gannSquare(d, P, gannSpec(d), false, ctx); } },
  gann_square_fixed: { geom: (d, _e, P) => (two(P) ? gannSquare(d, P, gannSpec(d), true, null) : G()), render: (ctx, d, _e, P) => { if (two(P)) gannSquare(d, P, gannSpec(d), true, ctx); } },
  gann_fan: { geom: (d, e, P) => (two(P) ? gannFan(d, e, P, gannSpec(d), null) : G()), render: (ctx, d, e, P) => { if (two(P)) gannFan(d, e, P, gannSpec(d), ctx); } },
};
for (const t of T) {
  const ng = GANN_TOOLS[t.kind];
  if (!ng) continue;
  const old = { geom: t.geom, render: t.render };
  t.geom = (d, e, P) => (gannSpec(d).legacy ? old.geom(d, e, P) : ng.geom(d, e, P));
  t.render = (ctx, d, e, P) => (gannSpec(d).legacy ? old.render(ctx, d, e, P) : ng.render(ctx, d, e, P));
}
for (const t of T) {
  const nl = LEVEL_TOOLS[t.kind];
  if (!nl) continue;
  const old = { geom: t.geom, render: t.render };
  t.geom = (d, e, P) => (levelSpec(d).legacy ? old.geom(d, e, P) : nl.geom(d, e, P));
  t.render = (ctx, d, e, P) => (levelSpec(d).legacy ? old.render(ctx, d, e, P) : nl.render(ctx, d, e, P));
}

export const TOOLS: Record<string, Tool> = Object.fromEntries(T.map((t) => [t.kind, t]));
export const GROUP_ORDER: { id: string; label: string }[] = [
  { id: "lines", label: "Lines" }, { id: "channels", label: "Channels" }, { id: "fib", label: "Fibonacci" }, { id: "shapes", label: "Shapes" },
  { id: "brushes", label: "Brushes" }, { id: "arrows", label: "Arrows" }, { id: "text", label: "Text and notes" }, { id: "content", label: "Content" },
  { id: "pitchforks", label: "Pitchforks" }, { id: "gann", label: "Gann" }, { id: "patterns", label: "Patterns" }, { id: "elliott", label: "Elliott waves" },
  { id: "cycles", label: "Cycles" }, { id: "forecast", label: "Forecasting" }, { id: "volume", label: "Volume-based" },
  { id: "measure", label: "Measurers" }, { id: "emoji", label: "Emoji and icons" },
];
export const toolsIn = (group: string) => T.filter((t) => t.group === group);

/** Hit test from a tool's geometry: near a segment, inside a box, or on a circle. */
export function hitTool(d: Drawing, e: Env, P: XY[], x: number, y: number): boolean {
  const tool = TOOLS[d.kind];
  if (!tool) return false;
  const g = tool.geom(d, e, P);
  if (g.segs.some(([x1, y1, x2, y2]) => distToSegment(x, y, x1, y1, x2, y2) < 6)) return true;
  if (g.boxes.some(([bx, by, w, h]) => x >= bx - 4 && x <= bx + w + 4 && y >= by - 4 && y <= by + h + 4)) return true;
  return g.circles.some(([cx, cy, r]) => Math.abs(Math.hypot(x - cx, y - cy) - r) < 6 || Math.hypot(x - cx, y - cy) < r);
}

const AREAS = new Set(["rect", "rotated_rect", "ellipse", "triangle", "polyline"]);
/** Inside a filled shape, away from its outline (even-odd rule over the outline). An outline under the pointer always wins. */
export function insideTool(d: Drawing, e: Env, P: XY[], x: number, y: number): boolean {
  const s = d.style as { fill?: boolean; closed?: boolean };
  if (!AREAS.has(d.kind) || s.fill === false || (d.kind === "polyline" && s.closed === false) || P.length < 2) return false;
  if (d.kind === "rect") return x > Math.min(P[0][0], P[1][0]) && x < Math.max(P[0][0], P[1][0]) && y > Math.min(P[0][1], P[1][1]) && y < Math.max(P[0][1], P[1][1]);
  let n = 0;
  for (const [x1, y1, x2, y2] of TOOLS[d.kind].geom(d, e, P).segs) if (y1 > y !== y2 > y && x < x1 + ((y - y1) * (x2 - x1)) / (y2 - y1)) n++;
  return n % 2 === 1;
}

export const EMOJI = ["🚀", "🔥", "⭐", "✅", "❌", "⚠️", "💡", "📈", "📉", "🎯", "💰", "🏁", "👀", "🤔", "🐂", "🐻", "⬆️", "⬇️", "➡️", "⏳", "📌", "🔔", "💎", "🛑"];
