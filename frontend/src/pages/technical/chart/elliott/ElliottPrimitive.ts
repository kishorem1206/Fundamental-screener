// E4: the Elliott count on the chart's price pane, drawn in this order (later on top): the Fibonacci zone (a shaded
// band from the count's last point to the right edge), the first projection (dotted, "161.8% of W1 · ₹…"), the
// invalidation line (dashed, "count invalid below ₹…"), the alternates (dashed, faint, labels in brackets) and the
// primary count (solid, its wave labels; the running point, not yet a confirmed swing, marked "?"). Positions come
// from candle time and price through the drawings' Mapper; colours are theme tokens resolved for the canvas.
import type { IPrimitivePaneRenderer, IPrimitivePaneView, ISeriesPrimitive, SeriesAttachedParameter, Time } from "lightweight-charts";
import type { CanvasRenderingTarget2D } from "fancy-canvas";
import type { Mapper } from "../drawings/geometry";
import type { EwChartCount } from "./ewChart";
import { overlayLabels } from "./ewChart";

export interface EwColors { wave: string; alt: string; invalid: string; proj: string; zone: string; zoneEdge: string; bg: string }
export interface EwShow { alternates: boolean; zone: boolean; projection: boolean }
interface State { count: EwChartCount | null; mapper: Mapper | null; colors: EwColors | null; show: EwShow }

const inr = (v: number) => v.toLocaleString("en-IN", { maximumFractionDigits: 2, minimumFractionDigits: 2 });

class Renderer implements IPrimitivePaneRenderer {
  constructor(private s: State) {}
  draw(target: CanvasRenderingTarget2D) {
    const { count, mapper: m, colors: col, show } = this.s;
    const p = count?.primary;
    if (!m || !col || !p) return;
    target.useMediaCoordinateSpace(({ context: ctx, mediaSize }) => {
      const W = mediaSize.width;
      const last = p.points[p.points.length - 1];
      const x0 = last?.t != null ? m.toX(last.t) : null;
      const from = Math.max(0, Math.min(W, x0 ?? 0));
      ctx.save();
      ctx.font = "10px sans-serif";
      // zone
      if (show.zone && p.zone && "low" in p.zone) {
        const yA = m.toY(p.zone.high), yB = m.toY(p.zone.low);
        if (yA !== null && yB !== null) {
          ctx.fillStyle = col.zone; ctx.fillRect(from, yA, W - from, Math.max(1, yB - yA));
          ctx.strokeStyle = col.zoneEdge; ctx.lineWidth = 1; ctx.setLineDash([]);
          ctx.strokeRect(from + 0.5, yA + 0.5, W - from - 1, Math.max(1, yB - yA));
          ctx.fillStyle = col.proj; ctx.textAlign = "right";
          ctx.fillText(`zone ₹${inr(p.zone.low)}–${inr(p.zone.high)} · ${p.zone.single ? "single relationship" : `${p.zone.n} independent relationships`}`, W - 6, yA - 4);
        }
      }
      // first projection
      if (show.projection && p.projection) {
        const y = m.toY(p.projection.price);
        if (y !== null) {
          ctx.strokeStyle = col.proj; ctx.lineWidth = 1; ctx.setLineDash([2, 3]);
          ctx.beginPath(); ctx.moveTo(from, y); ctx.lineTo(W, y); ctx.stroke();
          ctx.fillStyle = col.proj; ctx.textAlign = "left";
          ctx.fillText(`${p.projection.label} · ₹${inr(p.projection.price)}`, from + 4, y - 3);
        }
      }
      // invalidation
      const inv = p.invalidation;
      if (inv) {
        const y = m.toY(inv.price);
        if (y !== null) {
          const xi = p.points[0]?.t != null ? Math.max(0, m.toX(p.points[0].t!) ?? 0) : 0;
          ctx.strokeStyle = col.invalid; ctx.lineWidth = 1.2; ctx.setLineDash([6, 4]);
          ctx.beginPath(); ctx.moveTo(xi, y); ctx.lineTo(W, y); ctx.stroke();
          ctx.fillStyle = col.invalid; ctx.textAlign = "left";
          ctx.fillText(`count invalid ${inv.side} ₹${inr(inv.price)}`, xi + 4, inv.side === "below" ? y + 12 : y - 4);
        }
      }
      // counts: alternates first, the primary on top
      const counts = [...(show.alternates ? (count.alternates ?? []).map((c, n) => ({ c, main: false, n })) : []), { c: p, main: true, n: 0 }];
      for (const { c, main, n } of counts) {
        const xy = c.points.map((q) => ({ q, x: q.t != null ? m.toX(q.t) : null, y: m.toY(q.price) }))
          .filter((v): v is { q: typeof v.q; x: number; y: number } => v.x !== null && v.y !== null);
        if (xy.length < 2 || xy.length !== c.points.length) continue;
        ctx.globalAlpha = main ? 1 : 0.5;
        ctx.strokeStyle = main ? col.wave : col.alt; ctx.lineWidth = main ? 1.8 : 1.1; ctx.setLineDash(main ? [] : [5, 4]);
        ctx.beginPath(); xy.forEach((v, i) => (i ? ctx.lineTo(v.x, v.y) : ctx.moveTo(v.x, v.y))); ctx.stroke();
        ctx.setLineDash([]);
        const labels = overlayLabels(c, main, main ? null : p, n);
        xy.forEach((v, i) => {
          const { text, stack } = labels[c.points.indexOf(v.q)];
          if (!text) return;
          const prev = xy[i - 1]?.y ?? xy[i + 1]?.y ?? v.y;
          const high = v.y <= prev;                   // a high is labelled above its point, a low below
          ctx.fillStyle = main ? col.wave : col.alt;
          ctx.beginPath(); ctx.arc(v.x, v.y, main ? 2.6 : 2, 0, Math.PI * 2); ctx.fill();
          ctx.font = main ? "bold 12px sans-serif" : "11px sans-serif"; ctx.textAlign = "center";
          const out = stack * 13;                     // stacked beyond the primary's label on the same candle
          ctx.fillText(text, v.x, high ? v.y - 7 - out : v.y + 15 + out);
        });
      }
      ctx.restore();
    });
  }
}

class View implements IPrimitivePaneView {
  constructor(private s: State) {}
  zOrder() { return "top" as const; }
  renderer() { return new Renderer(this.s); }
}

export class ElliottPrimitive implements ISeriesPrimitive<Time> {
  state: State = { count: null, mapper: null, colors: null, show: { alternates: true, zone: true, projection: true } };
  private request: (() => void) | null = null;
  private views = [new View(this.state)];
  attached(p: SeriesAttachedParameter<Time>) { this.request = p.requestUpdate; }
  detached() { this.request = null; }
  paneViews() { return this.views; }
  updateAllViews() { /* the view reads the shared state */ }
  update(patch: Partial<State>) { Object.assign(this.state, patch); this.request?.(); }
}
