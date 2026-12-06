// Chart types derived from the same candles. No new data: Heikin Ashi is computed from the OHLC sent by the server.
import type { ChartCandle } from "../chartApi";

export type ChartType = "candles" | "hollow" | "heikin" | "bars" | "line" | "area" | "baseline";
export const CHART_TYPES: { id: ChartType; label: string }[] = [
  { id: "candles", label: "Candles" }, { id: "hollow", label: "Hollow candles" }, { id: "heikin", label: "Heikin Ashi" },
  { id: "bars", label: "OHLC bars" }, { id: "line", label: "Line" }, { id: "area", label: "Area" }, { id: "baseline", label: "Baseline" },
];

/** Heikin Ashi: close = mean of OHLC; open = mean of the previous HA open and close; high/low include both. */
export function heikinAshi(cands: ChartCandle[]): ChartCandle[] {
  const out: ChartCandle[] = [];
  for (const c of cands) {
    const hc = (c.o + c.h + c.l + c.c) / 4;
    const prev = out[out.length - 1];
    const ho = prev ? (prev.o + prev.c) / 2 : (c.o + c.c) / 2;
    out.push({ ...c, o: ho, c: hc, h: Math.max(c.h, ho, hc), l: Math.min(c.l, ho, hc) });
  }
  return out;
}
