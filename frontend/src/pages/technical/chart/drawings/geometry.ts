// Candle time ↔ pixel x and price ↔ pixel y for drawings. Times are interpolated between candles through the chart's
// logical index (and extrapolated past either end), so a drawing saved on one timeframe lands in the right place on
// any other: points are always candle time and price, never pixels.
import type { IChartApi, ISeriesApi, Logical, SeriesType } from "lightweight-charts";

export interface Pt { t: number; p: number }
export interface Mapper { toX(t: number): number | null; toY(p: number): number | null; fromX(x: number): number | null; /** also between candles (freehand strokes) */ fromXFine(x: number): number | null; fromY(y: number): number | null; snap(t: number): number; times: number[] }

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
  // Lightweight Charts gives x = 0 for a non-whole logical index (indexToCoordinate: `if (!isInteger(index)) return 0`),
  // so a time between two candles (a 1D drawing seen on 1W, a 5-minute one on 1H, a computed level) is placed between
  // the whole indexes either side (F1, 7 Dec 2026; before this it was drawn at the chart's left edge)
  const xOf = (l: number): number | null => {
    const ts = chart.timeScale(), lo = Math.floor(l);
    if (l === lo) return ts.logicalToCoordinate(l as Logical);
    const a = ts.logicalToCoordinate(lo as Logical), b = ts.logicalToCoordinate((lo + 1) as Logical);
    return a === null || b === null ? null : a + (b - a) * (l - lo);
  };
  return {
    times,
    toX: (t) => { const l = logicalOf(t); return l === null ? null : xOf(l); },
    toY: (p) => series.priceToCoordinate(p),
    fromX: (x) => { const l = chart.timeScale().coordinateToLogical(x); return l === null || !n ? null : timeOf(l as number); },
    // the library answers with whole candles only; the rest of the way is measured against that candle's own place
    fromXFine: (x) => {
      const ts = chart.timeScale(), l = ts.coordinateToLogical(x) as number | null; if (l === null || !n) return null;
      const a = ts.logicalToCoordinate(l as Logical), b = ts.logicalToCoordinate((l + 1) as Logical);
      return Math.round(timeOf(a === null || b === null || b === a ? l : l + (x - a) / (b - a)));
    },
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
