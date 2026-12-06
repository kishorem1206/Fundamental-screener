// The measurement tool's numbers, from the candles themselves (not from pixel positions).
import type { ChartCandle } from "../chartApi";

export interface Measure {
  priceChange: number; pct: number;                     // between the two measured price levels
  closeChange: number | null; closePct: number | null;  // close of the first candle → close of the last candle
  bars: number; sessions: number; from: number; to: number;
  high: number | null; low: number | null; rangePct: number | null;
  drawdownPct: number | null; recoveryPct: number | null;
}

export function measure(cands: ChartCandle[], a: { t: number; p: number }, b: { t: number; p: number }): Measure {
  const [s, e] = a.t <= b.t ? [a, b] : [b, a];
  const inside = cands.filter((c) => c.t >= s.t && c.t <= e.t);
  const days = new Set(inside.map((c) => Math.floor(c.t / 86400)));
  let high: number | null = null, low: number | null = null, peak = -Infinity, dd = 0, trough = Infinity, rec = 0;
  for (const c of inside) {
    high = high === null ? c.h : Math.max(high, c.h);
    low = low === null ? c.l : Math.min(low, c.l);
    peak = Math.max(peak, c.h); dd = Math.min(dd, c.l / peak - 1);          // deepest fall from a running peak
    trough = Math.min(trough, c.l); rec = Math.max(rec, c.h / trough - 1);  // largest rise from a running low
  }
  const first = inside[0], last = inside[inside.length - 1];
  return {
    priceChange: b.p - a.p, pct: a.p ? (b.p / a.p - 1) * 100 : 0,
    closeChange: first && last ? last.c - first.c : null, closePct: first && last ? (last.c / first.c - 1) * 100 : null,
    bars: Math.max(0, inside.length - 1), sessions: days.size, from: s.t, to: e.t,
    high, low, rangePct: high !== null && low ? (high / low - 1) * 100 : null,
    drawdownPct: inside.length ? dd * 100 : null, recoveryPct: inside.length ? rec * 100 : null,
  };
}
