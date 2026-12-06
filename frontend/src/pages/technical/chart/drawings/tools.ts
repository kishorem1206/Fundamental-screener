// The drawing tools (W3), one registry entry each: how many points it takes, its geometry (used for drawing and for
// hit-testing), how it is drawn, and its default text. Points are candle time and price; nothing is stored as pixels.
// W4 adds pitchforks, Fibonacci, Gann, patterns, Elliott waves, cycles, forecasting and volume-based tools.
import type { ChartCandle } from "../chartApi";
import type { Mapper, Pt } from "./geometry";
import { distToSegment } from "./geometry";
import { measure } from "./measure";

export interface Style { color: string; width?: number; dash?: boolean; fill?: boolean; size?: number; hidden?: boolean; z?: number }
export interface Drawing { id: string; stock_id: string; tf_scope: string; kind: string; points: Pt[]; style: Style; text?: string | null; locked: boolean; version: number }
export type XY = [number, number];
export interface Env { m: Mapper; W: number; H: number; candles: ChartCandle[]; xy: (p: Pt) => XY | null; images: Map<string, HTMLImageElement>; redraw: () => void }
export interface Geom { segs: [number, number, number, number][]; boxes: [number, number, number, number][]; circles: [number, number, number][] }
export interface Tool {
  kind: string; label: string; group: string; key?: string;
  need: number;                 // points to place; 0 = drag (brushes); -1 = until double-click or Enter (path, polyline)
  text?: string;                // tools that carry text get this default and a text box when selected
  color?: string; width?: number;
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
  { kind: "trendline", label: "Trendline", group: "lines", key: "⌥T", need: 2,
    geom: (_d, _e, P) => (two(P) ? seg(G(), P[0], P[1]) : G()), render: (ctx, _d, _e, P) => { if (two(P)) line(ctx, P[0], P[1]); } },
  { kind: "ray", label: "Ray", group: "lines", need: 2,
    geom: (_d, e, P) => (two(P) ? seg(G(), P[0], extend(P[0], P[1], e.W, e.H)) : G()), render: (ctx, _d, e, P) => { if (two(P)) line(ctx, P[0], extend(P[0], P[1], e.W, e.H)); } },
  { kind: "info_line", label: "Info line", group: "lines", need: 2,
    geom: (_d, _e, P) => (two(P) ? seg(G(), P[0], P[1]) : G()),
    render: (ctx, d, e, P) => {
      if (!two(P)) return;
      line(ctx, P[0], P[1]);
      const [a, b] = d.points, dp = b.p - a.p, s = span(e, a.t, b.t);
      const ang = Math.atan2(-(P[1][1] - P[0][1]), P[1][0] - P[0][0]) * 180 / Math.PI;
      tag(ctx, [`${dp >= 0 ? "+" : ""}${fmt(dp)} (${dp >= 0 ? "+" : ""}${(dp / a.p * 100).toFixed(2)}%)`, `${s.bars} bars, ${s.days}d`, `${ang.toFixed(1)}°`], (P[0][0] + P[1][0]) / 2 + 8, (P[0][1] + P[1][1]) / 2 + 8, d.style.color, e.W, e.H);
    } },
  { kind: "extended_line", label: "Extended line", group: "lines", need: 2,
    geom: (_d, e, P) => (two(P) ? seg(G(), extend(P[1], P[0], e.W, e.H), extend(P[0], P[1], e.W, e.H)) : G()),
    render: (ctx, _d, e, P) => { if (two(P)) line(ctx, extend(P[1], P[0], e.W, e.H), extend(P[0], P[1], e.W, e.H)); } },
  { kind: "trend_angle", label: "Trend angle", group: "lines", need: 2,
    geom: (_d, _e, P) => (two(P) ? seg(G(), P[0], P[1]) : G()),
    render: (ctx, _d, _e, P) => {
      if (!two(P)) return;
      line(ctx, P[0], P[1]);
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
      if (q) { line(ctx, q[0], q[1]); ctx.fillStyle = rgba(d.style.color, 0.08); path(ctx, [P[0], P[1], q[1], q[0]], true); ctx.fill(); }
    } },
  { kind: "regression", label: "Regression trend", group: "channels", need: 2,
    geom: (d, e) => {
      const g = G(), r = regression(e.candles, d.points[0].t, d.points[1]?.t ?? d.points[0].t); if (!r) return g;
      for (const k of [-2, 0, 2]) { const a = e.xy({ t: r.start.t, p: r.start.p + k * r.sd }), b = e.xy({ t: r.end.t, p: r.end.p + k * r.sd }); if (a && b) seg(g, a, b); }
      return g;
    },
    render: (ctx, d, e) => {
      if (!d.points[1]) return;
      const r = regression(e.candles, d.points[0].t, d.points[1].t);
      if (r) for (const k of [-2, 0, 2]) {
        const a = e.xy({ t: r.start.t, p: r.start.p + k * r.sd }), b = e.xy({ t: r.end.t, p: r.end.p + k * r.sd });
        if (a && b) { ctx.globalAlpha = k === 0 ? 1 : 0.6; line(ctx, a, b); ctx.globalAlpha = 1; }
      }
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
      if (y !== null) { line(ctx, [P[0][0], y], [P[1][0], y]); ctx.fillStyle = rgba(d.style.color, 0.08); path(ctx, [P[0], P[1], [P[1][0], y], [P[0][0], y]], true); ctx.fill(); }
    } },
  { kind: "disjoint_channel", label: "Disjoint channel", group: "channels", need: 4,
    geom: (_d, _e, P) => { const g = G(); if (two(P)) seg(g, P[0], P[1]); if (P.length >= 4) seg(g, P[2], P[3]); return g; },
    render: (ctx, d, _e, P) => {
      if (two(P)) line(ctx, P[0], P[1]);
      if (P.length >= 4) { line(ctx, P[2], P[3]); ctx.fillStyle = rgba(d.style.color, 0.08); path(ctx, [P[0], P[1], P[3], P[2]], true); ctx.fill(); }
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
    geom: (_d, _e, P) => (two(P) ? seg(G(), P[0], P[1]) : G()), render: (ctx, _d, _e, P) => { if (two(P)) { line(ctx, P[0], P[1]); arrowHead(ctx, P[0], P[1]); } } },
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
    geom: (_d, _e, P) => poly(G(), P), render: (ctx, _d, _e, P) => { path(ctx, P); ctx.stroke(); } },
  { kind: "highlighter", label: "Highlighter", group: "brushes", need: 0, color: "#facc15", width: 12,
    geom: (_d, _e, P) => poly(G(), P),
    render: (ctx, d, _e, P) => { ctx.strokeStyle = rgba(d.style.color, 0.35); ctx.lineCap = "round"; ctx.lineJoin = "round"; path(ctx, P); ctx.stroke(); } },

  // Shapes
  { kind: "rect", label: "Rectangle", group: "shapes", key: "⌥⇧R", need: 2,
    geom: (_d, _e, P) => (two(P) ? poly(G(), [P[0], [P[1][0], P[0][1]], P[1], [P[0][0], P[1][1]]], true) : G()),
    render: (ctx, d, _e, P) => {
      if (!two(P)) return;
      ctx.fillStyle = rgba(d.style.color, 0.12); ctx.fillRect(P[0][0], P[0][1], P[1][0] - P[0][0], P[1][1] - P[0][1]);
      ctx.strokeRect(P[0][0], P[0][1], P[1][0] - P[0][0], P[1][1] - P[0][1]);
    } },
  { kind: "rotated_rect", label: "Rotated rectangle", group: "shapes", need: 3,
    geom: (_d, _e, P) => (P.length >= 3 ? poly(G(), rotated(P), true) : two(P) ? seg(G(), P[0], P[1]) : G()),
    render: (ctx, d, _e, P) => {
      if (P.length < 3) { if (two(P)) line(ctx, P[0], P[1]); return; }
      const q = rotated(P); ctx.fillStyle = rgba(d.style.color, 0.12); path(ctx, q, true); ctx.fill(); ctx.stroke();
    } },
  { kind: "path", label: "Path", group: "shapes", need: -1,
    geom: (_d, _e, P) => poly(G(), P), render: (ctx, _d, _e, P) => { path(ctx, P); ctx.stroke(); if (P.length >= 2) arrowHead(ctx, P[P.length - 2], P[P.length - 1]); } },
  { kind: "circle", label: "Circle", group: "shapes", need: 2,
    geom: (_d, _e, P) => { const g = G(); if (two(P)) g.circles.push([P[0][0], P[0][1], Math.hypot(P[1][0] - P[0][0], P[1][1] - P[0][1])]); return g; },
    render: (ctx, d, _e, P) => {
      if (!two(P)) return;
      ctx.beginPath(); ctx.arc(P[0][0], P[0][1], Math.hypot(P[1][0] - P[0][0], P[1][1] - P[0][1]), 0, Math.PI * 2);
      ctx.fillStyle = rgba(d.style.color, 0.1); ctx.fill(); ctx.stroke();
    } },
  { kind: "ellipse", label: "Ellipse", group: "shapes", need: 2,
    geom: (_d, _e, P) => (two(P) ? poly(G(), ellipsePts(P), true) : G()),
    render: (ctx, d, _e, P) => { if (!two(P)) return; path(ctx, ellipsePts(P), true); ctx.fillStyle = rgba(d.style.color, 0.1); ctx.fill(); ctx.stroke(); } },
  { kind: "polyline", label: "Polyline", group: "shapes", need: -1,
    geom: (_d, _e, P) => poly(G(), P, true),
    render: (ctx, d, _e, P) => { path(ctx, P, P.length > 2); if (P.length > 2) { ctx.fillStyle = rgba(d.style.color, 0.1); ctx.fill(); } ctx.stroke(); } },
  { kind: "triangle", label: "Triangle", group: "shapes", need: 3,
    geom: (_d, _e, P) => poly(G(), P, true),
    render: (ctx, d, _e, P) => { path(ctx, P, P.length > 2); if (P.length > 2) { ctx.fillStyle = rgba(d.style.color, 0.12); ctx.fill(); } ctx.stroke(); } },
  { kind: "arc", label: "Arc", group: "shapes", need: 3,
    geom: (_d, _e, P) => (P.length >= 3 ? poly(G(), quad(P[0], P[2], P[1])) : two(P) ? seg(G(), P[0], P[1]) : G()),
    render: (ctx, d, _e, P) => {
      if (P.length < 3) { if (two(P)) line(ctx, P[0], P[1]); return; }
      path(ctx, quad(P[0], P[2], P[1]), true); ctx.fillStyle = rgba(d.style.color, 0.12); ctx.fill(); ctx.stroke();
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
    render: (ctx, d, _e, P) => { ctx.font = `${d.style.size ?? 13}px sans-serif`; (d.text || "Text").split("\n").forEach((r, i) => label(ctx, r, P[0][0], P[0][1] + i * 16)); } },
  { kind: "note", label: "Note", group: "text", need: 1, text: "Note",
    geom: (_d, _e, P) => box(G(), P[0][0], P[0][1] - 60, 180, 60),
    render: (ctx, d, _e, P) => { ctx.beginPath(); ctx.arc(P[0][0], P[0][1], 3, 0, 7); ctx.fill(); line(ctx, P[0], [P[0][0] + 14, P[0][1] - 14]); bubble(ctx, d.text || "Note", P[0][0] + 14, P[0][1] - 14, d.style.color, false); } },
  { kind: "price_note", label: "Price note", group: "text", need: 1, text: "",
    geom: (_d, _e, P) => box(G(), P[0][0], P[0][1] - 40, 160, 40),
    render: (ctx, d, _e, P) => { ctx.beginPath(); ctx.arc(P[0][0], P[0][1], 3, 0, 7); ctx.fill(); line(ctx, P[0], [P[0][0] + 14, P[0][1] - 14]); bubble(ctx, `${fmt(d.points[0].p)}${d.text ? `\n${d.text}` : ""}`, P[0][0] + 14, P[0][1] - 14, d.style.color, false); } },
  { kind: "pin", label: "Pin", group: "text", need: 1, text: "",
    geom: (_d, _e, P) => box(G(), P[0][0] - 8, P[0][1] - 26, 16, 26),
    render: (ctx, d, _e, P) => {
      const [x, y] = P[0]; ctx.beginPath(); ctx.arc(x, y - 18, 7, 0, 7); ctx.fill(); line(ctx, [x, y - 11], [x, y]);
      if (d.text) bubble(ctx, d.text, x + 10, y - 22, d.style.color, false);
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
  { kind: "signpost", label: "Signpost", group: "text", need: 1, text: "Signpost",
    geom: (_d, _e, P) => box(seg(G(), P[0], [P[0][0], P[0][1] - 40]), P[0][0], P[0][1] - 64, 140, 24),
    render: (ctx, d, _e, P) => { const [x, y] = P[0]; line(ctx, [x, y], [x, y - 40]); bubble(ctx, d.text || "Signpost", x - 10, y - 40, d.style.color); } },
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
];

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

export const TOOLS: Record<string, Tool> = Object.fromEntries(T.map((t) => [t.kind, t]));
export const GROUP_ORDER: { id: string; label: string }[] = [
  { id: "lines", label: "Lines" }, { id: "channels", label: "Channels" }, { id: "fib", label: "Fibonacci" }, { id: "shapes", label: "Shapes" },
  { id: "brushes", label: "Brushes" }, { id: "arrows", label: "Arrows" }, { id: "text", label: "Text and notes" }, { id: "content", label: "Content" },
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

export const EMOJI = ["🚀", "🔥", "⭐", "✅", "❌", "⚠️", "💡", "📈", "📉", "🎯", "💰", "🏁", "👀", "🤔", "🐂", "🐻", "⬆️", "⬇️", "➡️", "⏳", "📌", "🔔", "💎", "🛑"];
