// Chart types (W2). Time-based ones are drawn from the candles the server sends (Heikin Ashi computed here); the
// price-built ones (Renko, line break, Kagi, point & figure, range bars) and the session profiles (TPO, volume
// profile) come from /chart/{symbol}/construct. No new data is stored.
import type { ChartCandle } from "../chartApi";

export type ChartType = "candles" | "hollow" | "heikin" | "bars" | "line" | "area" | "baseline"
  | "volume_candles" | "line_markers" | "step" | "hlc_area" | "columns" | "high_low"
  | "renko" | "line_break" | "kagi" | "pnf" | "range" | "tpo" | "svp";
export interface ChartTypeInfo { id: ChartType; label: string; group: number; note?: string }
export const CHART_TYPES: ChartTypeInfo[] = [
  { id: "bars", label: "Bars", group: 0 }, { id: "candles", label: "Candles", group: 0 }, { id: "hollow", label: "Hollow candles", group: 0 },
  { id: "volume_candles", label: "Volume candles", group: 0, note: "Candle width follows volume" },
  { id: "line", label: "Line", group: 1 }, { id: "line_markers", label: "Line with markers", group: 1 }, { id: "step", label: "Step line", group: 1 },
  { id: "area", label: "Area", group: 2 }, { id: "hlc_area", label: "HLC area", group: 2 }, { id: "baseline", label: "Baseline", group: 2 },
  { id: "columns", label: "Columns", group: 3 }, { id: "high_low", label: "High-low", group: 3 },
  { id: "tpo", label: "Time price opportunity", group: 4, note: "Per session, from 5-minute candles: letters for each 30-minute period" },
  { id: "svp", label: "Session volume profile", group: 4, note: "Per session, from 5-minute candles (volume spread over each candle's range: approximate)" },
  { id: "heikin", label: "Heikin Ashi", group: 5 }, { id: "renko", label: "Renko", group: 5, note: "Box: ATR 14 unless set" },
  { id: "line_break", label: "Line break", group: 5, note: "3 lines unless set" }, { id: "kagi", label: "Kagi", group: 5, note: "Reversal: ATR 14 unless set" },
  { id: "pnf", label: "Point & figure", group: 5, note: "Box ATR 14, reversal 3 unless set" }, { id: "range", label: "Range", group: 5, note: "Bars of one range (ATR 14 unless set), from candles: approximate" },
];
/** Not built: needs trades inside each candle (bid/ask volume), which NSE's minute readings do not carry. */
export const NOT_BUILT = [{ label: "Volume footprint", why: "Needs bid and ask volume inside each candle; NSE's minute readings do not carry it." }];
/** Built from price moves or sessions, not one item per candle: indicators, comparisons and pattern markers are drawn
 *  on the time-based types only. */
export const CONSTRUCTED: ChartType[] = ["renko", "line_break", "kagi", "pnf", "range", "tpo", "svp"];
export const isConstructed = (t: ChartType) => CONSTRUCTED.includes(t);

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
