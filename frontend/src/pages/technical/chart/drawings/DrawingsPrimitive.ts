// Renders the user's drawings on the price pane (a Lightweight Charts series primitive), through the tool registry
// (tools.ts). Geometry comes from candle time and price through the Mapper; nothing is stored as pixels.
import type { IPrimitivePaneRenderer, IPrimitivePaneView, ISeriesPrimitive, SeriesAttachedParameter, Time } from "lightweight-charts";
import type { CanvasRenderingTarget2D } from "fancy-canvas";
import type { ChartCandle } from "../chartApi";
import type { Mapper } from "./geometry";
import { TOOLS, type Drawing, type Env, type XY } from "./tools";

export { FIB_EXT, FIB_RET, regression } from "./tools";
export type { Drawing } from "./tools";
export type DrawKind = string;

export interface DrawState { drawings: Drawing[]; selected: string | null; draft: Drawing | null; candles: ChartCandle[]; mapper: Mapper | null; text: string;
  ripples: { x: number; y: number; at: number }[] }

export function envFor(s: DrawState, W: number, H: number, redraw: () => void): Env | null {
  const m = s.mapper;
  if (!m) return null;
  return { m, W, H, candles: s.candles, images: IMAGES, redraw,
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
      for (const d of all) {
        if (d.style.hidden) continue;
        const tool = TOOLS[d.kind] ?? (d.kind === "zoom" ? TOOLS.rect : undefined);   // the zoom box draws as a rectangle
        if (!tool) continue;
        const raw = d.points.map(e.xy);
        if (raw.some((p) => p === null) && d.kind !== "freehand" && d.kind !== "highlighter") continue;
        const P = raw.filter((p): p is XY => p !== null);
        const sel = d.id === this.s.selected || d === this.s.draft;
        ctx.save();
        ctx.strokeStyle = d.style.color; ctx.fillStyle = d.style.color; ctx.lineWidth = d.style.width ?? tool.width ?? 1.5; ctx.font = `${d.style.size ?? 11}px sans-serif`;
        if (d.style.dash) ctx.setLineDash([6, 4]);
        // "Fill" off: shapes keep their outline only (the tools fill areas with fill / fillRect)
        const noFill = d.style.fill === false;
        const [f, fr] = [ctx.fill, ctx.fillRect];
        if (noFill) { ctx.fill = () => {}; ctx.fillRect = () => {}; }
        try { tool.render(ctx, d, e, P); } catch { /* a half-placed drawing */ }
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
  updateAllViews() { /* the view reads the shared state */ }
  update(patch: Partial<DrawState>) { Object.assign(this.state, patch); this.request?.(); }
}
