// Straight pieces from indicators (W5): Zig Zag legs, auto trendlines and fib levels, pivot levels, gaps, sessions;
// and volume / TPO profiles (W6).
// Each piece is candle time and price; drawn on the price pane in the indicator's colour, with its label at the end.
import type { IPrimitivePaneRenderer, IPrimitivePaneView, ISeriesPrimitive, SeriesAttachedParameter, Time } from "lightweight-charts";
import type { CanvasRenderingTarget2D } from "fancy-canvas";
import type { Profile, Segment } from "../chartApi";
import type { Mapper } from "../drawings/geometry";

export interface ShapeSet { color: string; width: number; segments: Segment[]; profiles?: Profile[]; key?: string }
interface State { sets: ShapeSet[]; mapper: Mapper | null }

function rgba(c: string, a: number) {
  const m = c.replace("#", "").match(/.{2}/g);
  return c.startsWith("#") && m && m.length >= 3 ? `rgba(${parseInt(m[0], 16)}, ${parseInt(m[1], 16)}, ${parseInt(m[2], 16)}, ${a})` : c;
}
/** A profile: rows as bars growing right from its first candle, at most the profile's own width (a single-candle or
 *  whole-chart profile gets a quarter of the pane), POC in gold, the value area stronger. TPO rows show their letters. */
function drawProfile(ctx: CanvasRenderingContext2D, pr: Profile, color: string, m: Mapper, W: number) {
  const x0 = m.toX(pr.t0), x1 = m.toX(pr.t1);
  if (x0 === null || x1 === null) return;
  const span = x1 - x0;
  const width = span > 30 ? span : W * 0.25;
  const max = Math.max(...pr.rows.map((r) => r[2]), 1e-9);
  ctx.save();
  ctx.font = "9px monospace";
  for (const [p0, p1, v, letters] of pr.rows) {
    const yTop = m.toY(p1), yBot = m.toY(p0);
    if (yTop === null || yBot === null) continue;
    const mid = (p0 + p1) / 2, inVa = mid >= pr.val && mid <= pr.vah, poc = pr.poc >= p0 && pr.poc <= p1;
    const h = Math.max(1, yBot - yTop - 1);
    if (letters && h >= 8) {
      ctx.fillStyle = poc ? "#f5b942" : rgba(color, inVa ? 0.95 : 0.55);
      ctx.fillText(letters, x0 + 1, yBot - 1);
    } else {
      ctx.fillStyle = poc ? rgba("#f5b942", 0.75) : rgba(color, inVa ? 0.4 : 0.15);
      ctx.fillRect(x0, yTop + 0.5, (width * 0.9 * v) / max, h);
    }
  }
  const yp = m.toY(pr.poc);
  if (yp !== null) { ctx.strokeStyle = "#f5b942"; ctx.lineWidth = 1; ctx.setLineDash([]); ctx.beginPath(); ctx.moveTo(x0, yp); ctx.lineTo(x0 + width, yp); ctx.stroke(); }
  ctx.restore();
}

class Renderer implements IPrimitivePaneRenderer {
  constructor(private s: State) {}
  draw(target: CanvasRenderingTarget2D) {
    target.useMediaCoordinateSpace(({ context: ctx, mediaSize }) => {
      const m = this.s.mapper;
      if (!m) return;
      for (const set of this.s.sets) {
        ctx.save();
        ctx.strokeStyle = set.color; ctx.fillStyle = set.color; ctx.lineWidth = set.width; ctx.font = "10px sans-serif";
        for (const pr of set.profiles ?? []) drawProfile(ctx, pr, set.color, m, mediaSize.width);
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
  /** The indicator whose drawn piece (a segment) passes within 6 px of (x, y), if any. */
  hit(x: number, y: number): string | null {
    const m = this.state.mapper;
    if (!m) return null;
    for (const set of this.state.sets) {
      for (const g of set.segments) {
        const x0 = m.toX(g.t0), x1 = m.toX(g.t1), y0 = m.toY(g.p0), y1 = m.toY(g.p1);
        if (x0 === null || x1 === null || y0 === null || y1 === null) continue;
        const dx = x1 - x0, dy = y1 - y0, L = dx * dx + dy * dy;
        const k = L ? Math.max(0, Math.min(1, ((x - x0) * dx + (y - y0) * dy) / L)) : 0;
        if (Math.hypot(x - (x0 + k * dx), y - (y0 + k * dy)) < 6 && set.key) return set.key;
      }
    }
    return null;
  }
}
