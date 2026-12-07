// Fills for an oscillator's pane (RSI): the band between the upper and lower levels, and gradients where the line
// goes above the upper level (overbought) or below the lower one (oversold). Attached to the oscillator's line series.
import type { IPrimitivePaneRenderer, IPrimitivePaneView, ISeriesApi, ISeriesPrimitive, SeriesAttachedParameter, SeriesType, Time, IChartApi, UTCTimestamp } from "lightweight-charts";
import type { CanvasRenderingTarget2D } from "fancy-canvas";

export interface BandFill { upper: number; lower: number; background: string | null; overbought: string | null; oversold: string | null; points: { t: number; v: number }[] }

function rgba(c: string, a: number) {
  const m = c.replace("#", "").match(/.{2}/g);
  return c.startsWith("#") && m && m.length >= 3 ? `rgba(${parseInt(m[0], 16)}, ${parseInt(m[1], 16)}, ${parseInt(m[2], 16)}, ${a})` : c;
}

class Renderer implements IPrimitivePaneRenderer {
  constructor(private p: BandFillPrimitive) {}
  draw(target: CanvasRenderingTarget2D) {
    const { chart, series, fill } = this.p;
    if (!chart || !series || !fill) return;
    target.useMediaCoordinateSpace(({ context: ctx, mediaSize }) => {
      const yU = series.priceToCoordinate(fill.upper), yL = series.priceToCoordinate(fill.lower);
      if (yU === null || yL === null) return;
      if (fill.background) { ctx.fillStyle = fill.background; ctx.fillRect(0, Math.min(yU, yL), mediaSize.width, Math.abs(yL - yU)); }
      const ts = chart.timeScale();
      const xy: [number, number][] = [];
      for (const p of fill.points) {
        const x = ts.timeToCoordinate(p.t as UTCTimestamp), y = series.priceToCoordinate(p.v);
        if (x !== null && y !== null) xy.push([x, y]);
      }
      const zone = (level: number, color: string | null, above: boolean) => {
        if (!color || xy.length < 2) return;
        const yl = series.priceToCoordinate(level);
        if (yl === null) return;
        const extreme = above ? Math.min(...xy.map((q) => q[1])) : Math.max(...xy.map((q) => q[1]));
        const g = ctx.createLinearGradient(0, yl, 0, extreme);
        g.addColorStop(0, rgba(color, 0)); g.addColorStop(1, rgba(color, 0.55));
        ctx.save();
        ctx.beginPath(); ctx.rect(0, above ? 0 : yl, mediaSize.width, above ? yl : mediaSize.height - yl); ctx.clip();   // only beyond the level
        ctx.beginPath(); ctx.moveTo(xy[0][0], yl);
        for (const [x, y] of xy) ctx.lineTo(x, y);
        ctx.lineTo(xy[xy.length - 1][0], yl); ctx.closePath();
        ctx.fillStyle = g; ctx.fill(); ctx.restore();
      };
      zone(fill.upper, fill.overbought, true);
      zone(fill.lower, fill.oversold, false);
    });
  }
}

class View implements IPrimitivePaneView {
  constructor(private p: BandFillPrimitive) {}
  zOrder() { return "bottom" as const; }
  renderer() { return new Renderer(this.p); }
}

export class BandFillPrimitive implements ISeriesPrimitive<Time> {
  chart: IChartApi | null = null;
  series: ISeriesApi<SeriesType> | null = null;
  private views = [new View(this)];
  constructor(public fill: BandFill) {}
  attached(p: SeriesAttachedParameter<Time>) { this.chart = p.chart as IChartApi; this.series = p.series as ISeriesApi<SeriesType>; }
  detached() { this.chart = null; this.series = null; }
  paneViews() { return this.views; }
  updateAllViews() { /* reads its own state */ }
}
