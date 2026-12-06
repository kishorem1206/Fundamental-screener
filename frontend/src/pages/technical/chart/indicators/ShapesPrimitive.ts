// Straight pieces from indicators (W5): Zig Zag legs, auto trendlines and fib levels, pivot levels, gaps, sessions.
// Each piece is candle time and price; drawn on the price pane in the indicator's colour, with its label at the end.
import type { IPrimitivePaneRenderer, IPrimitivePaneView, ISeriesPrimitive, SeriesAttachedParameter, Time } from "lightweight-charts";
import type { CanvasRenderingTarget2D } from "fancy-canvas";
import type { Segment } from "../chartApi";
import type { Mapper } from "../drawings/geometry";

export interface ShapeSet { color: string; width: number; segments: Segment[] }
interface State { sets: ShapeSet[]; mapper: Mapper | null }

class Renderer implements IPrimitivePaneRenderer {
  constructor(private s: State) {}
  draw(target: CanvasRenderingTarget2D) {
    target.useMediaCoordinateSpace(({ context: ctx }) => {
      const m = this.s.mapper;
      if (!m) return;
      for (const set of this.s.sets) {
        ctx.save();
        ctx.strokeStyle = set.color; ctx.fillStyle = set.color; ctx.lineWidth = set.width; ctx.font = "10px sans-serif";
        for (const g of set.segments) {
          const x0 = m.toX(g.t0), x1 = m.toX(g.t1), y0 = m.toY(g.p0), y1 = m.toY(g.p1);
          if (x0 === null || x1 === null || y0 === null || y1 === null) continue;
          ctx.setLineDash(g.dash ? [5, 4] : []);
          ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
          if (g.text) { ctx.textAlign = "right"; ctx.fillText(g.text, x1 - 2, y1 - 3); }
        }
        ctx.restore();
      }
    });
  }
}

class View implements IPrimitivePaneView {
  constructor(private s: State) {}
  zOrder() { return "normal" as const; }
  renderer() { return new Renderer(this.s); }
}

export class ShapesPrimitive implements ISeriesPrimitive<Time> {
  state: State = { sets: [], mapper: null };
  private request: (() => void) | null = null;
  private views = [new View(this.state)];
  attached(p: SeriesAttachedParameter<Time>) { this.request = p.requestUpdate; }
  detached() { this.request = null; }
  paneViews() { return this.views; }
  updateAllViews() { /* reads shared state */ }
  update(patch: Partial<State>) { Object.assign(this.state, patch); this.request?.(); }
}
