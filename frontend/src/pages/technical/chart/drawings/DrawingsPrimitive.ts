// Renders the user's drawings on the price pane (a Lightweight Charts series primitive), through the tool registry
// (tools.ts). Geometry comes from candle time and price through the Mapper; nothing is stored as pixels.
import type { IPrimitivePaneRenderer, IPrimitivePaneView, ISeriesPrimitive, ISeriesPrimitiveAxisView, SeriesAttachedParameter, Time } from "lightweight-charts";
import type { CanvasRenderingTarget2D } from "fancy-canvas";
import type { ChartCandle } from "../chartApi";
import type { Mapper } from "./geometry";
import { TOOLS, type Drawing, type Env, type XY } from "./tools";
import { dashOf, decorate, sectionsFor, strokeOf, styleX } from "./settings";
import { FREEHAND } from "./stroke";
import { isPinned } from "./workflow";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export { FIB_EXT, FIB_RET, regression } from "./tools";
export type { Drawing } from "./tools";
export type DrawKind = string;

export interface DrawState { drawings: Drawing[]; selected: string | null; draft: Drawing | null; candles: ChartCandle[]; mapper: Mapper | null; text: string;
  ripples: { x: number; y: number; at: number }[];
  /** under the pointer (its points show); also selected with ⌘ / Ctrl or in the object tree */
  hovered?: string | null; also?: string[] }

const AXIS_BLUE = "#2962FF";
/** The time and price range a selected drawing covers, shown on both axes; none for text fixed to the window. */
export function axisSpan(d: Drawing | undefined): { t: [number, number]; p: [number, number] } | null {
  if (!d || !d.points.length || isPinned(d.kind)) return null;
  const t = d.points.map((x) => x.t), p = d.points.map((x) => x.p);
  return { t: [Math.min(...t), Math.max(...t)], p: [Math.min(...p), Math.max(...p)] };
}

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
/** A drawing's points on screen: through time and price, or for text fixed to the window as fractions of the pane. */
export const screenPoints = (d: Drawing, e: Env): (XY | null)[] => (isPinned(d.kind) ? d.points.map((p) => [p.t * e.W, p.p * e.H] as XY) : d.points.map(e.xy));
/** The ruler's id: a measurement shown until the next click, never saved. */
export const RULER = "ruler";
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
        const raw = screenPoints(d, e);
        if (raw.some((p) => p === null) && d.kind !== "freehand" && d.kind !== "highlighter") continue;
        const P = raw.filter((p): p is XY => p !== null);
        const sel = d.id === this.s.selected || d.id === this.s.hovered || !!this.s.also?.includes(d.id) || (d0 === this.s.draft && d.id !== RULER);
        ctx.save();
        ctx.strokeStyle = strokeOf(d); ctx.fillStyle = d.style.color; ctx.lineWidth = d.style.width ?? tool.width ?? 1.5; ctx.font = `${d.style.size ?? 11}px sans-serif`;
        ctx.setLineDash(dashOf(d));                                  // solid, dashed or dotted (D2; the old `dash` flag reads as dashed)
        if (styleX(d).lineStyle === "dotted") ctx.lineCap = "round";
        // "Fill" off: shapes keep their outline only (the tools fill areas with fill / fillRect)
        const noFill = d.style.fill === false;
        const [f, fr] = [ctx.fill, ctx.fillRect];
        if (noFill) { ctx.fill = () => {}; ctx.fillRect = () => {}; }
        try { tool.render(ctx, d, e, P); } catch { /* a half-placed drawing */ }
        try { decorate(ctx, d, P, d.id === this.s.hovered ? { ...e, selected: d.id } : e, tool.text !== undefined); } catch { /* a half-placed drawing */ }   // ends, middle point, text (D2)
        if (noFill) { ctx.fill = f; ctx.fillRect = fr; }
        ctx.restore();
        if (sel) {
          ctx.save(); ctx.fillStyle = "#ffffff"; ctx.strokeStyle = AXIS_BLUE; ctx.lineWidth = d.id === this.s.selected ? 2 : 1.5;
          const handles = FREEHAND.has(d.kind) ? [P[0], P[P.length - 1]] : P;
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
const priceText = (p: number) => p.toLocaleString("en-IN", { maximumFractionDigits: 2, minimumFractionDigits: 2 });
class PriceLabel implements ISeriesPrimitiveAxisView {
  constructor(private y: number, private price: string, private color: string) {}
  coordinate() { return this.y; }
  text() { return this.price; }
  textColor() { return "#ffffff"; }
  backColor() { return this.color; }
  visible() { return true; }
  tickVisible() { return true; }
}

/** The selected drawing's range on the price or the time axis, as a blue band (TradingView). */
class AxisBand implements IPrimitivePaneView {
  constructor(private s: DrawState, private axis: "price" | "time") {}
  zOrder() { return "bottom" as const; }
  renderer(): IPrimitivePaneRenderer {
    return { draw: (target: CanvasRenderingTarget2D) => target.useMediaCoordinateSpace(({ context: ctx, mediaSize }) => {
      const m = this.s.mapper, r = m && axisSpan(this.s.drawings.find((d) => d.id === this.s.selected && !d.style.hidden));
      if (!m || !r) return;
      const [a, b] = this.axis === "price" ? [m.toY(r.p[1]), m.toY(r.p[0])] : [m.toX(r.t[0]), m.toX(r.t[1])];
      if (a === null || b === null || Math.abs(b - a) < 1) return;
      ctx.fillStyle = "rgba(41, 98, 255, 0.22)";
      if (this.axis === "price") ctx.fillRect(0, a, mediaSize.width, b - a); else ctx.fillRect(a, 0, b - a, mediaSize.height);
    }) };
  }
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
  private bands = { price: [new AxisBand(this.state, "price")], time: [new AxisBand(this.state, "time")] };
  priceAxisPaneViews() { return this.bands.price; }
  timeAxisPaneViews() { return this.bands.time; }
  private selected() { return this.state.drawings.find((d) => d.id === this.state.selected && !d.style.hidden); }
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
      pts.forEach((p, i) => { const y = m.toY(p.p); if (y !== null) out.push(new PriceLabel(y, priceText(p.p), pos ? POS_COLORS[i] : d.style.color)); });
    }
    const r = axisSpan(this.selected());
    if (r) for (const p of new Set(r.p)) { const y = m.toY(p); if (y !== null) out.push(new PriceLabel(y, priceText(p), AXIS_BLUE)); }
    return out;
  }
  /** A vertical line's (and crossline's) date on the time axis, on unless turned off (D4). */
  timeAxisViews() {
    const m = this.state.mapper;
    if (!m) return [];
    const c = this.state.candles, intraday = c.length > 1 && c[c.length - 1].t - c[c.length - 2].t < 86400;
    const out: PriceLabel[] = [];
    const dateText = (t: number) => {
      const day = new Date(t * 1000), txt = `${String(day.getUTCDate()).padStart(2, "0")} ${MONTHS[day.getUTCMonth()]} ${String(day.getUTCFullYear()).slice(2)}`;
      return intraday ? `${txt} ${day.toISOString().slice(11, 16)}` : txt;
    };
    const r = axisSpan(this.selected());
    if (r) for (const t of new Set(r.t)) { const x = m.toX(t); if (x !== null) out.push(new PriceLabel(x, dateText(t), AXIS_BLUE)); }
    for (const d of this.state.drawings) {
      if (d.style.hidden || (d.kind !== "vline" && d.kind !== "crossline") || styleX(d).timeLabel === false || !d.points[0]) continue;
      const x = m.toX(d.points[0].t);
      if (x === null) continue;
      out.push(new PriceLabel(x, dateText(d.points[0].t), d.style.color));
    }
    return out;
  }
  updateAllViews() { /* the view reads the shared state */ }
  update(patch: Partial<DrawState>) { Object.assign(this.state, patch); this.request?.(); }
}
