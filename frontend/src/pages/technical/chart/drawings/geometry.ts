// Candle time ↔ pixel x and price ↔ pixel y for drawings. Times are interpolated between candles through the chart's
// logical index (and extrapolated past either end), so a drawing saved on one timeframe lands in the right place on
// any other: points are always candle time and price, never pixels.
import type { IChartApi, ISeriesApi, Logical, SeriesType } from "lightweight-charts";

export interface Pt { t: number; p: number }
export interface Mapper { toX(t: number): number | null; toY(p: number): number | null; fromX(x: number): number | null; fromY(y: number): number | null; snap(t: number): number; times: number[] }

export function makeMapper(chart: IChartApi, series: ISeriesApi<SeriesType>, times: number[]): Mapper {
  const n = times.length;
  const step0 = n > 1 ? times[1] - times[0] : 86400, stepN = n > 1 ? times[n - 1] - times[n - 2] : 86400;
  const logicalOf = (t: number): number | null => {
    if (!n) return null;
    if (t <= times[0]) return (t - times[0]) / step0;
    if (t >= times[n - 1]) return n - 1 + (t - times[n - 1]) / stepN;
    let lo = 0, hi = n - 1;
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (times[mid] <= t) lo = mid; else hi = mid; }
    return lo + (t - times[lo]) / (times[hi] - times[lo]);
  };
  const timeOf = (l: number): number => {
    if (l <= 0) return times[0] + l * step0;
    if (l >= n - 1) return times[n - 1] + (l - (n - 1)) * stepN;
    const i = Math.floor(l), f = l - i;
    return times[i] + f * (times[i + 1] - times[i]);
  };
  return {
    times,
    toX: (t) => { const l = logicalOf(t); return l === null ? null : chart.timeScale().logicalToCoordinate(l as Logical); },
    toY: (p) => series.priceToCoordinate(p),
    fromX: (x) => { const l = chart.timeScale().coordinateToLogical(x); return l === null || !n ? null : timeOf(l as number); },
    fromY: (y) => series.coordinateToPrice(y),
    snap: (t) => {                       // to the nearest candle inside the data; unchanged beyond it
      const l = logicalOf(t);
      if (l === null || l < 0 || l > n - 1) return t;
      return times[Math.round(l)];
    },
  };
}

export function distToSegment(px: number, py: number, x1: number, y1: number, x2: number, y2: number): number {
  const dx = x2 - x1, dy = y2 - y1, len = dx * dx + dy * dy;
  const k = len ? Math.max(0, Math.min(1, ((px - x1) * dx + (py - y1) * dy) / len)) : 0;
  return Math.hypot(px - (x1 + k * dx), py - (y1 + k * dy));
}
