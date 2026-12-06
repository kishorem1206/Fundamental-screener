// Draws detected chart patterns on the price pane: the pattern's outline, its levels (neckline, zone) and a label with
// its name and status. Positions come from candle time and price through the drawings' Mapper.
import type { IPrimitivePaneRenderer, IPrimitivePaneView, ISeriesPrimitive, SeriesAttachedParameter, Time } from "lightweight-charts";
import type { CanvasRenderingTarget2D } from "fancy-canvas";
import type { ChartPattern } from "../chartApi";
import type { Mapper } from "../drawings/geometry";

export const PAT_COLOR = { bullish: "#22c55e", bearish: "#ef4444", neutral: "#f5b942" } as const;

interface State { patterns: ChartPattern[]; selected: string | null; mapper: Mapper | null }
export const patternKey = (p: ChartPattern) => `${p.id}@${p.points[0]?.[0] ?? p.lines[0]?.[0]?.[0] ?? p.levels[0]?.from ?? 0}`;

class Renderer implements IPrimitivePaneRenderer {
  constructor(private s: State) {}
  draw(target: CanvasRenderingTarget2D) {
    const m = this.s.mapper;
    if (!m) return;
    target.useMediaCoordinateSpace(({ context: ctx, mediaSize }) => {
      for (const p of this.s.patterns) {
        const sel = patternKey(p) === this.s.selected;
        const col = PAT_COLOR[p.direction] ?? PAT_COLOR.neutral;
        ctx.save();
        ctx.strokeStyle = col; ctx.fillStyle = col; ctx.lineWidth = sel ? 2.5 : 1.2; ctx.globalAlpha = sel ? 1 : this.s.selected ? 0.25 : 0.6;
        ctx.setLineDash(p.status === "forming" ? [5, 4] : []);
        let labelAt: [number, number] | null = null;
        for (const ln of p.lines) {
          const xy = ln.map(([t, pr]) => [m.toX(t), m.toY(pr)] as const).filter((q): q is readonly [number, number] => q[0] !== null && q[1] !== null);
          if (xy.length < 2) continue;
          ctx.beginPath(); xy.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y))); ctx.stroke();
          const top = xy.reduce((a, b) => (b[1] < a[1] ? b : a));
          if (!labelAt || top[1] < labelAt[1]) labelAt = [top[0], top[1]];
        }
        ctx.setLineDash([2, 3]);
        for (const lv of p.levels) {
          const x0 = m.toX(lv.from), y = m.toY(lv.price);
          if (x0 === null || y === null) continue;
          ctx.beginPath(); ctx.moveTo(Math.max(0, x0), y); ctx.lineTo(mediaSize.width, y); ctx.stroke();
          if (sel) { ctx.font = "10px sans-serif"; ctx.textAlign = "right"; ctx.fillText(lv.label, mediaSize.width - 4, y - 3); }
          if (!labelAt) labelAt = [Math.max(0, x0) + 4, y];
        }
        if (!labelAt && p.points.length) {
          const x = m.toX(p.points[0][0]), y = m.toY(p.points[0][1]);
          if (x !== null && y !== null) labelAt = [x, y];
        }
        if (labelAt && sel) {            // only the selected pattern is labelled; the panel names the rest
          ctx.setLineDash([]); ctx.font = sel ? "bold 11px sans-serif" : "11px sans-serif"; ctx.textAlign = "left";
          ctx.fillText(`${p.name} · ${p.status}${p.needs_manual_confirmation ? " · check by eye" : ""}`, labelAt[0] + 4, Math.max(12, labelAt[1] - 6));
        }
        ctx.restore();
      }
    });
  }
}

class View implements IPrimitivePaneView {
  constructor(private s: State) {}
  zOrder() { return "top" as const; }
  renderer() { return new Renderer(this.s); }
}

export class PatternsPrimitive implements ISeriesPrimitive<Time> {
  state: State = { patterns: [], selected: null, mapper: null };
  private request: (() => void) | null = null;
  private views = [new View(this.state)];
  attached(p: SeriesAttachedParameter<Time>) { this.request = p.requestUpdate; }
  detached() { this.request = null; }
  paneViews() { return this.views; }
  updateAllViews() { /* the view reads the shared state */ }
  update(patch: Partial<State>) { Object.assign(this.state, patch); this.request?.(); }
}
