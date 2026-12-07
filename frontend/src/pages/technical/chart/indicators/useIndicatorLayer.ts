// Draws the active indicators on the chart: overlays on the price pane, oscillators each in their own pane below the
// volume pane, with their guide levels. Values come from the server (the screeners' formulas); nothing is computed
// or stored in the browser.
import { useEffect, useRef, useState } from "react";
import { HistogramSeries, LineSeries, createSeriesMarkers, type IChartApi, type ISeriesApi, type ISeriesMarkersPluginApi, type SeriesMarker, type SeriesType,
  type Time, type UTCTimestamp } from "lightweight-charts";
import { getIndicators, type ChartTf, type IndicatorSpec, type StrategyResult } from "../chartApi";
import { makeMapper } from "../drawings/geometry";
import type { ChartHandle } from "../engine/ChartView";
import { alpha } from "../engine/colors";
import { BandFillPrimitive } from "./BandFillPrimitive";
import { ShapesPrimitive, type ShapeSet } from "./ShapesPrimitive";
import { STYLES, bandColor, fillColor, histColors, lineColor, lookOf, rememberShape, shown, styleOf } from "./styles";

const SHADES = [1, 0.65, 0.4, 0.85, 0.5];

/** A line with gaps (Supertrend's two sides, pivots per session, the lagging line): every candle time gets a point, and
 *  the segments that would cross a gap are drawn transparent (a point's colour paints the segment ending at it), so
 *  the line breaks instead of being joined by a straight segment. Gap points carry the last value. */
function withGaps(times: number[], pts: { t: number; v: number }[]) {
  const byT = new Map(pts.map((p) => [p.t, p.v]));
  const first = pts.length ? pts[0].t : Infinity;
  const out: { time: UTCTimestamp; value: number; color?: string }[] = [];
  let last: number | null = null, gap = false;
  for (const t of times) {
    if (t < first) continue;
    const v = byT.get(t);
    if (v === undefined) {
      if (last !== null) out.push({ time: t as UTCTimestamp, value: last, color: "rgba(0,0,0,0)" });
      gap = true;
    } else {
      out.push(gap ? { time: t as UTCTimestamp, value: v, color: "rgba(0,0,0,0)" } : { time: t as UTCTimestamp, value: v });
      last = v; gap = false;
    }
  }
  return out;
}

export type IndicatorValues = Record<string, Record<string, Map<number, number>>>;   // spec key → line name → time → value
export type IndicatorTables = Record<string, [string, string][]>;                     // spec key → rows for the legend
export type IndicatorStrategies = Record<string, StrategyResult>;                     // W6: spec key → backtest

export function useIndicatorLayer(handle: ChartHandle | null, symbol: string, tf: ChartTf, specs: IndicatorSpec[], adj = false, upto: number | null = null) {
  const added = useRef<{ chart: IChartApi; series: ISeriesApi<SeriesType>[] } | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [values, setValues] = useState<IndicatorValues>({});
  const [tables, setTables] = useState<IndicatorTables>({});
  const [strategies, setStrategies] = useState<IndicatorStrategies>({});
  const shapes = useRef(new ShapesPrimitive());
  const marks = useRef<ISeriesMarkersPluginApi<Time> | null>(null);
  const owner = useRef(new Map<ISeriesApi<SeriesType>, string>());          // series → the indicator (spec key) drawing it
  // segments and markers (W5) live on the price series
  useEffect(() => {
    if (!handle) return;
    const p = shapes.current;
    handle.main.attachPrimitive(p);
    marks.current = createSeriesMarkers(handle.main, [], { zOrder: "aboveSeries" });
    return () => { try { handle.main.detachPrimitive(p); marks.current?.detach(); } catch { /* series gone */ } marks.current = null; };
  }, [handle?.main]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (handle) shapes.current.update({ mapper: makeMapper(handle.chart, handle.main, handle.candles.map((c) => c.t)) }); }, [handle, handle?.candles]);
  const count = handle?.candles.length ?? 0;
  const lastT = handle?.candles[count - 1]?.t ?? 0;
  const lastC = handle?.candles[count - 1]?.c ?? 0;
  const visible = specs.filter((s) => s.visible);
  const specKey = JSON.stringify(visible.map((s) => [s.key, s.id, s.params, s.color, s.width, styleOf(s)]));

  useEffect(() => {
    const clear = () => {
      const a = added.current;
      if (a) {
        for (const s of a.series) { try { a.chart.removeSeries(s); } catch { /* chart already gone */ } }
        // only panes left empty: the comparison pane (Phase 9) may sit below the price and volume panes too
        for (let i = a.chart.panes().length - 1; i >= 2; i--) { try { if (!a.chart.panes()[i].getSeries().length) a.chart.removePane(i); } catch { /* ignore */ } }
      }
      added.current = null;
    };
    const clearShapes = () => { shapes.current.update({ sets: [] }); marks.current?.setMarkers([]); };
    if (!handle || !count || !visible.length) { clear(); clearShapes(); setErrors({}); setValues({}); setTables({}); setStrategies({}); return; }
    let off = false;
    const timer = window.setTimeout(() => {
      getIndicators(symbol, tf, visible, count, lastT + 1, adj, upto).then((r) => {
        if (off) return;
        clear();
        const chart = handle.chart, made: ISeriesApi<SeriesType>[] = [];
        owner.current = new Map();
        let pane = Math.max(2, chart.panes().length);
        for (const spec of visible) {
          const out = r.series[spec.key];
          if (!out) continue;
          const target = out.pane === "price" ? 0 : pane++;
          const onPrice = target === 0 ? { priceScaleId: handle.main.options().priceScaleId } : {};
          const st = styleOf(spec), labels = st.priceLabels !== false && target !== 0;
          rememberShape(spec.key, { lines: Object.keys(out.lines), hist: Object.keys(out.histogram), levels: out.levels, own: target !== 0 });
          // histograms first (behind the lines): four colours by sign and direction where the indicator defines them
          for (const name of Object.keys(out.histogram)) {
            if (!shown(spec, name)) continue;
            const hc = histColors(spec, name);
            const s = chart.addSeries(HistogramSeries, { ...onPrice, color: alpha(spec.color, 0.55), priceLineVisible: false, lastValueVisible: false }, target);
            const pts = out.histogram[name];
            s.setData(pts.map((p, k) => {
              const prev = k ? pts[k - 1].v : p.v;
              const c = hc ? hc[p.v >= 0 ? (p.v >= prev ? 0 : 1) : (p.v >= prev ? 2 : 3)] : alpha(p.v >= 0 ? spec.color : "rgb(239, 68, 68)", 0.55);
              return { time: p.t as UTCTimestamp, value: p.v, color: c };
            }));
            made.push(s); owner.current.set(s, spec.key);
          }
          const names = Object.keys(out.lines);
          let first: ISeriesApi<SeriesType> | null = null;
          names.forEach((name, i) => {
            if (!shown(spec, name)) return;
            const styled = lineColor(spec, name);
            const w = (styled ? (i === 0 ? spec.width ?? 1 : 1) : i === 0 ? spec.width ?? 2 : 1) as 1 | 2 | 3 | 4;
            const label = STYLES[spec.id]?.lines?.[name]?.label;
            const s = chart.addSeries(LineSeries, { ...onPrice, color: styled ?? alpha(spec.color, SHADES[i % SHADES.length]), lineWidth: w,
              priceLineVisible: false, lastValueVisible: labels, title: target === 0 ? "" : label ?? (names.length === 1 ? spec.id.toUpperCase() : `${spec.id.toUpperCase()} ${name}`) }, target);
            s.setData(withGaps(handle.candles.map((c) => c.t), out.lines[name]));
            if (!first) first = s;
            made.push(s); owner.current.set(s, spec.key);
          });
          // bands (guide levels) on the first line; their colours where the indicator defines them
          if (first) {
            out.levels.forEach((lv, k) => {
              if (!shown(spec, `band:${k}`)) return;
              (first as ISeriesApi<SeriesType>).createPriceLine({ price: lv, color: bandColor(spec, k) ?? alpha(spec.color, 0.35), lineWidth: 1, lineStyle: 2, axisLabelVisible: false, title: "" });
            });
            // RSI-style fills: the band between the outer levels, and gradients beyond them
            const fills = lookOf(spec).fills;
            if (fills && out.levels.length >= 2 && out.lines[names[0]]) {
              const f = (n: string) => (shown(spec, `fill:${n}`) ? fillColor(spec, n) : null);
              const prim = new BandFillPrimitive({ upper: Math.max(...out.levels), lower: Math.min(...out.levels), background: f("background"),
                                                   overbought: f("overbought"), oversold: f("oversold"), points: out.lines[names[0]] });
              (first as ISeriesApi<SeriesType>).attachPrimitive(prim);
            }
          }
        }
        const panes = chart.panes();
        for (let i = 2; i < panes.length; i++) panes[i].setStretchFactor(0.35);
        added.current = { chart, series: made };
        // W5: segments, markers, tables
        const sets: ShapeSet[] = [], ms: SeriesMarker<Time>[] = [], tbl: IndicatorTables = {}, strat: IndicatorStrategies = {};
        for (const spec of visible) {
          const out = r.series[spec.key];
          if (!out) continue;
          if (out.segments?.length || out.profiles?.length) sets.push({ color: spec.color, width: spec.width ?? 1.5, segments: out.segments ?? [], profiles: out.profiles, key: spec.key });
          if (out.strategy) strat[spec.key] = out.strategy;
          for (const m of out.markers ?? []) ms.push({ time: m.t as UTCTimestamp, position: m.pos === "above" ? "aboveBar" : "belowBar", shape: m.dir === "up" ? "arrowUp" : m.dir === "down" ? "arrowDown" : "circle",
                                                       color: m.dir === "up" ? "#22c55e" : m.dir === "down" ? "#ef4444" : spec.color, text: m.text, size: m.dir ? 1 : 0.5 });
          if (out.table?.length) tbl[spec.key] = out.table;
        }
        shapes.current.update({ sets });
        marks.current?.setMarkers(ms.sort((a, b) => (a.time as number) - (b.time as number)));
        setTables(tbl); setStrategies(strat);
        setErrors(r.errors);
        const vals: IndicatorValues = {};
        for (const [key, out] of Object.entries(r.series)) {
          vals[key] = {};
          for (const [name, pts] of [...Object.entries(out.lines), ...Object.entries(out.histogram)]) vals[key][name] = new Map(pts.map((p) => [p.t, p.v]));
        }
        setValues(vals);
      }).catch((e: Error) => { if (!off) setErrors({ _: e.message }); });
    }, 150);
    return () => { off = true; window.clearTimeout(timer); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [handle?.chart, handle?.main, symbol, tf, specKey, count, lastT, lastC, adj, upto]);

  useEffect(() => () => {
    const a = added.current;
    if (a) for (const s of a.series) { try { a.chart.removeSeries(s); } catch { /* ignore */ } }
  }, []);
  /** The indicator under the pointer: its line or histogram series, or one of its drawn pieces. */
  const indicatorAt = (series: ISeriesApi<SeriesType> | undefined, x: number, y: number): string | null =>
    (series && owner.current.get(series)) || shapes.current.hit(x, y);
  return { errors, values, tables, strategies, indicatorAt };
}
