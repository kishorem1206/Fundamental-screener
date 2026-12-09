// Renders the user's drawings on the price pane (a Lightweight Charts series primitive), through the tool registry
// (tools.ts). Geometry comes from candle time and price through the Mapper; nothing is stored as pixels.
import type { IPrimitivePaneRenderer, IPrimitivePaneView, ISeriesPrimitive, ISeriesPrimitiveAxisView, SeriesAttachedParameter, Time } from "lightweight-charts";
import type { CanvasRenderingTarget2D } from "fancy-canvas";
import type { ChartCandle } from "../chartApi";
import type { Mapper } from "./geometry";
import { TOOLS, type Drawing, type Env, type XY } from "./tools";
import { dashOf, decorate, sectionsFor, strokeOf, styleX } from "./settings";

export { FIB_EXT, FIB_RET, regression } from "./tools";
export type { Drawing } from "./tools";
export type DrawKind = string;

export interface DrawState { drawings: Drawing[]; selected: string | null; draft: Drawing | null; candles: ChartCandle[]; mapper: Mapper | null; text: string;
  ripples: { x: number; y: number; at: number }[] }

/** #000–#3a3a3a and the like, in hex or rgb(): a colour that would vanish on the dark page. */
export function isNearBlack(c: string | undefined): boolean {
  if (!c) return false;
  let r: number, g: number, b: number;
  const h = c.trim().match(/^#([0-9a-f]{3}|[0-9a-f]{6})([0-9a-f]{2})?$/i);
  if (h) { const x = h[1].length === 3 ? h[1].split("").map((ch) => ch + ch).join("") : h[1]; [r, g, b] = [0, 2, 4].map((i) => parseInt(x.slice(i, i + 2), 16)); }
  else { const m = c.match(/rgba?\(\s*(\d+)[,\s]+(\d+)[,\s]+(\d+)/i); if (!m) return false; [r, g, b] = [m[1], m[2], m[3]].map(Number); }
  return 0.2126 * r + 0.7152 * g + 0.0722 * b < 60;
}

export function envFor(s: DrawState, W: number, H: number, redraw: () => void): Env | null {
  const m = s.mapper;
  if (!m) return null;
  return { m, W, H, candles: s.candles, images: IMAGES, redraw, selected: s.selected,
           xy: (p) => { const x = m.toX(p.t), y = m.toY(p.p); return x === null || y === null ? null : [x, y]; } };
}
const IMAGES = new Map<string, HTMLImageElement>();

class Renderer implements IPrimitivePaneRenderer {
  constructor(private s: DrawState, private redraw: () => void) {}
  draw(target: CanvasRenderingTarget2D) {
    target.useMediaCoordinateSpace(({ context: ctx, mediaSize }) => {
      const e = envFor(this.s, mediaSize.width, mediaSize.height, this.redraw);
      if (!e) return;
      const all = [...this.s.drawings].sort((a, b) => (a.style.z ?? 0) - (b.style.z ?? 0));
      if (this.s.draft) all.push(this.s.draft);
      // the dark page draws a drawing saved in black or near-black in its light ink (--chart-dark-ink); the saved colour is
      // untouched (user, 8 Dec 2026)
      const ink = getComputedStyle(document.documentElement).getPropertyValue("--chart-dark-ink").trim();
      for (const d0 of all) {
        const d = ink && ink !== "none" && isNearBlack(d0.style.color) ? { ...d0, style: { ...d0.style, color: ink } } : d0;
        if (d.style.hidden) continue;
        const tool = TOOLS[d.kind] ?? (d.kind === "zoom" ? TOOLS.rect : undefined);   // the zoom box draws as a rectangle
        if (!tool) continue;
        const raw = d.points.map(e.xy);
        if (raw.some((p) => p === null) && d.kind !== "freehand" && d.kind !== "highlighter") continue;
        const P = raw.filter((p): p is XY => p !== null);
        const sel = d.id === this.s.selected || d0 === this.s.draft;
        ctx.save();
        ctx.strokeStyle = strokeOf(d); ctx.fillStyle = d.style.color; ctx.lineWidth = d.style.width ?? tool.width ?? 1.5; ctx.font = `${d.style.size ?? 11}px sans-serif`;
        ctx.setLineDash(dashOf(d));                                  // solid, dashed or dotted (D2; the old `dash` flag reads as dashed)
        if (styleX(d).lineStyle === "dotted") ctx.lineCap = "round";
        // "Fill" off: shapes keep their outline only (the tools fill areas with fill / fillRect)
        const noFill = d.style.fill === false;
        const [f, fr] = [ctx.fill, ctx.fillRect];
        if (noFill) { ctx.fill = () => {}; ctx.fillRect = () => {}; }
        try { tool.render(ctx, d, e, P); } catch { /* a half-placed drawing */ }
        try { decorate(ctx, d, P, e, tool.text !== undefined); } catch { /* a half-placed drawing */ }   // ends, middle point, text (D2)
        if (noFill) { ctx.fill = f; ctx.fillRect = fr; }
        ctx.restore();
        if (sel) {
          ctx.save(); ctx.fillStyle = "#ffffff"; ctx.strokeStyle = d.style.color; ctx.lineWidth = 1.5;
          const handles = d.kind === "freehand" || d.kind === "highlighter" ? [P[0], P[P.length - 1]] : P;
          for (const p of handles) if (p) { ctx.beginPath(); ctx.arc(p[0], p[1], 4.5, 0, Math.PI * 2); ctx.fill(); ctx.stroke(); }
          ctx.restore();
        }
      }
      // demonstration pointer: a fading ring where the user clicked
      const now = performance.now();
      this.s.ripples = this.s.ripples.filter((r) => now - r.at < 700);
      for (const r of this.s.ripples) {
        const k = (now - r.at) / 700;
        ctx.save(); ctx.strokeStyle = `rgba(245, 185, 66, ${1 - k})`; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(r.x, r.y, 6 + 24 * k, 0, Math.PI * 2); ctx.stroke(); ctx.restore();
      }
      if (this.s.ripples.length) requestAnimationFrame(this.redraw);
    });
  }
}

/** The points' prices on the price axis, for drawings with "price labels" on (D2). */
class PriceLabel implements ISeriesPrimitiveAxisView {
  constructor(private y: number, private price: string, private color: string) {}
  coordinate() { return this.y; }
  text() { return this.price; }
  textColor() { return "#ffffff"; }
  backColor() { return this.color; }
  visible() { return true; }
  tickVisible() { return true; }
}

class View implements IPrimitivePaneView {
  constructor(private s: DrawState, private redraw: () => void) {}
  zOrder() { return "top" as const; }
  renderer() { return new Renderer(this.s, this.redraw); }
}

export class DrawingsPrimitive implements ISeriesPrimitive<Time> {
  state: DrawState = { drawings: [], selected: null, draft: null, candles: [], mapper: null, text: "", ripples: [] };
  private request: (() => void) | null = null;
  private views = [new View(this.state, () => this.request?.())];
  attached(p: SeriesAttachedParameter<Time>) { this.request = p.requestUpdate; }
  detached() { this.request = null; }
  paneViews() { return this.views; }
  priceAxisViews() {
    const m = this.state.mapper;
    if (!m) return [];
    const out: PriceLabel[] = [];
    for (const d of this.state.drawings) {
      // price labels: as set; a crossline shows its price by default (TradingView)
      const pos = d.kind === "long_position" || d.kind === "short_position";   // positions: entry, target and stop, on by default (TradingView)
      if (d.style.hidden || !(styleX(d).priceLabels ?? (d.kind === "crossline" || pos)) || !sectionsFor(d.kind).has("priceLabels")) continue;
      const pts = d.kind === "hline" || d.kind === "horizontal_ray" || d.kind === "crossline" ? d.points.slice(0, 1) : d.points.slice(0, pos ? 3 : 2);
      const POS_COLORS = ["#787B86", "#089981", "#F23645"];                 // entry, target, stop (TradingView)
      pts.forEach((p, i) => { const y = m.toY(p.p); if (y !== null) out.push(new PriceLabel(y, p.p.toLocaleString("en-IN", { maximumFractionDigits: 2, minimumFractionDigits: 2 }), pos ? POS_COLORS[i] : d.style.color)); });
    }
    return out;
  }
  /** A vertical line's (and crossline's) date on the time axis, on unless turned off (D4). */
  timeAxisViews() {
    const m = this.state.mapper;
    if (!m) return [];
    const c = this.state.candles, intraday = c.length > 1 && c[c.length - 1].t - c[c.length - 2].t < 86400;
    const out: PriceLabel[] = [];
    for (const d of this.state.drawings) {
      if (d.style.hidden || (d.kind !== "vline" && d.kind !== "crossline") || styleX(d).timeLabel === false || !d.points[0]) continue;
      const x = m.toX(d.points[0].t);
      if (x === null) continue;
      const iso = new Date(d.points[0].t * 1000).toISOString();
      const txt = new Date(d.points[0].t * 1000).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "2-digit", timeZone: "UTC" }) + (intraday ? ` ${iso.slice(11, 16)}` : "");
      out.push(new PriceLabel(x, txt, d.style.color));
    }
    return out;
  }
  updateAllViews() { /* the view reads the shared state */ }
  update(patch: Partial<DrawState>) { Object.assign(this.state, patch); this.request?.(); }
}
