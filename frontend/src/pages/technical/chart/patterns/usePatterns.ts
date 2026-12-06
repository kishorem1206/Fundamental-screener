// Patterns on the chart while the Patterns panel is open: candlestick patterns as markers on their last candle, chart
// patterns drawn by PatternsPrimitive. Fetched from the server for the shown window; recomputed when a candle completes.
import { useEffect, useRef, useState } from "react";
import { createSeriesMarkers, type ISeriesMarkersPluginApi, type SeriesMarker, type Time, type UTCTimestamp } from "lightweight-charts";
import { getPatterns, type CandlePattern, type ChartTf, type PatternsResponse } from "../chartApi";
import type { ChartHandle } from "../engine/ChartView";
import { makeMapper } from "../drawings/geometry";
import { PAT_COLOR, PatternsPrimitive, patternKey } from "./PatternsPrimitive";

export interface PatternPrefs { candles: boolean; charts: boolean; hidden: string[] }
const KEY = "chart_patterns_v1";
export const loadPrefs = (): PatternPrefs => {
  try { return { candles: true, charts: true, hidden: ["doji"], ...JSON.parse(localStorage.getItem(KEY) || "{}") }; } catch { return { candles: true, charts: true, hidden: ["doji"] }; }
};
export const savePrefs = (p: PatternPrefs) => localStorage.setItem(KEY, JSON.stringify(p));

export const SHORT: Record<string, string> = {
  doji: "D", hammer: "H", inverted_hammer: "IH", shooting_star: "SS", hanging_man: "HM", bullish_engulfing: "BE", bearish_engulfing: "BE",
  piercing_line: "PL", dark_cloud_cover: "DC", morning_star: "MS", evening_star: "ES", three_white_soldiers: "3W", three_black_crows: "3B",
  harami: "Hr", tweezer_top: "TT", tweezer_bottom: "TB", marubozu: "M",
};
export const candleKey = (p: CandlePattern) => `c:${p.id}@${p.t}`;

export function usePatterns(handle: ChartHandle | null, symbol: string, tf: ChartTf, on: boolean, prefs: PatternPrefs, adj = false) {
  const prim = useRef(new PatternsPrimitive());
  const markers = useRef<ISeriesMarkersPluginApi<Time> | null>(null);
  const [data, setData] = useState<PatternsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const cands = handle?.candles ?? [];
  const lastDone = [...cands].reverse().find((c) => c.done)?.t ?? 0;

  useEffect(() => { setSelected(null); setData(null); }, [symbol, tf]);
  useEffect(() => {
    if (!on || !cands.length) return;
    let off = false;
    getPatterns(symbol, tf, cands.length, (cands[cands.length - 1]?.t ?? 0) + 1, adj).then((r) => { if (!off) { setData(r); setError(null); } }).catch((e: Error) => { if (!off) setError(e.message); });
    return () => { off = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [on, symbol, tf, cands.length, lastDone, adj]);

  // attach / detach the outline renderer and the marker plugin with the price series
  useEffect(() => {
    if (!handle || !on) return;
    const p = prim.current;
    handle.main.attachPrimitive(p);
    markers.current = createSeriesMarkers(handle.main, []);
    return () => {
      try { handle.main.detachPrimitive(p); } catch { /* series gone */ }
      try { markers.current?.detach(); } catch { /* ignore */ }
      markers.current = null;
    };
  }, [handle?.main, on]);

  const candles = (data?.candlestick ?? []).filter((p) => prefs.candles && !prefs.hidden.includes(p.id));
  const charts = (data?.chart ?? []).filter(() => prefs.charts);
  useEffect(() => {
    if (!handle || !on) return;
    prim.current.update({ patterns: charts, selected, mapper: makeMapper(handle.chart, handle.main, handle.candles.map((c) => c.t)) });
    const ms: SeriesMarker<Time>[] = candles.map((p) => {
      const sel = candleKey(p) === selected;
      return { time: p.t as UTCTimestamp, position: p.direction === "bullish" ? "belowBar" : "aboveBar",
               shape: p.direction === "bullish" ? "arrowUp" : p.direction === "bearish" ? "arrowDown" : "circle",
               color: PAT_COLOR[p.direction], text: sel ? p.name : SHORT[p.id] ?? p.id, size: sel ? 1.6 : 0.8 };
    });
    ms.sort((a, b) => (a.time as number) - (b.time as number));
    markers.current?.setMarkers(ms);
  });

  // a click on a candle with a pattern selects it
  useEffect(() => {
    if (!handle || !on) return;
    const fn = (param: { time?: Time }) => {
      if (param.time === undefined) return;
      const hit = candles.find((p) => p.t === (param.time as number));
      if (hit) setSelected(candleKey(hit));
    };
    handle.chart.subscribeClick(fn);
    return () => handle.chart.unsubscribeClick(fn);
  });

  const focus = (t0: number, t1: number) => {
    if (!handle) return;
    const times = handle.candles.map((c) => c.t);
    const a = times.findIndex((t) => t >= t0), b = times.findIndex((t) => t >= t1);
    if (a < 0) return;
    const end = b < 0 ? times.length - 1 : b;
    const pad = Math.max(20, Math.round((end - a) * 0.6));
    handle.chart.timeScale().setVisibleLogicalRange({ from: a - pad, to: end + pad });
  };
  return { data, error, candles, charts, selected, setSelected, focus, patternKey };
}
