// Draws the active indicators on the chart: overlays on the price pane, oscillators each in their own pane below the
// volume pane, with their guide levels. Values come from the server (the screeners' formulas); nothing is computed
// or stored in the browser.
import { useEffect, useRef, useState } from "react";
import { HistogramSeries, LineSeries, type IChartApi, type ISeriesApi, type SeriesType, type UTCTimestamp } from "lightweight-charts";
import { getIndicators, type ChartTf, type IndicatorSpec } from "../chartApi";
import type { ChartHandle } from "../engine/ChartView";
import { alpha } from "../engine/colors";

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

export function useIndicatorLayer(handle: ChartHandle | null, symbol: string, tf: ChartTf, specs: IndicatorSpec[], adj = false) {
  const added = useRef<{ chart: IChartApi; series: ISeriesApi<SeriesType>[] } | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [values, setValues] = useState<IndicatorValues>({});
  const count = handle?.candles.length ?? 0;
  const lastT = handle?.candles[count - 1]?.t ?? 0;
  const lastC = handle?.candles[count - 1]?.c ?? 0;
  const visible = specs.filter((s) => s.visible);
  const specKey = JSON.stringify(visible.map((s) => [s.key, s.id, s.params, s.color]));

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
    if (!handle || !count || !visible.length) { clear(); setErrors({}); setValues({}); return; }
    let off = false;
    const timer = window.setTimeout(() => {
      getIndicators(symbol, tf, visible, count, lastT + 1, adj).then((r) => {
        if (off) return;
        clear();
        const chart = handle.chart, made: ISeriesApi<SeriesType>[] = [];
        let pane = Math.max(2, chart.panes().length);
        for (const spec of visible) {
          const out = r.series[spec.key];
          if (!out) continue;
          const target = out.pane === "price" ? 0 : pane++;
          const names = Object.keys(out.lines);
          names.forEach((name, i) => {
            const s = chart.addSeries(LineSeries, { ...(target === 0 ? { priceScaleId: handle.main.options().priceScaleId } : {}), color: alpha(spec.color, SHADES[i % SHADES.length]), lineWidth: i === 0 ? 2 : 1,
              priceLineVisible: false, lastValueVisible: target !== 0, title: target === 0 ? "" : names.length === 1 ? spec.id.toUpperCase() : `${spec.id.toUpperCase()} ${name}` }, target);
            s.setData(withGaps(handle.candles.map((c) => c.t), out.lines[name]));
            if (i === 0) for (const lv of out.levels) s.createPriceLine({ price: lv, color: alpha(spec.color, 0.35), lineWidth: 1, lineStyle: 2, axisLabelVisible: false, title: "" });
            made.push(s);
          });
          for (const name of Object.keys(out.histogram)) {
            const s = chart.addSeries(HistogramSeries, { ...(target === 0 ? { priceScaleId: handle.main.options().priceScaleId } : {}), color: alpha(spec.color, 0.55), priceLineVisible: false, lastValueVisible: false }, target);
            s.setData(out.histogram[name].map((p) => ({ time: p.t as UTCTimestamp, value: p.v, color: alpha(p.v >= 0 ? spec.color : "rgb(239, 68, 68)", 0.55) })));
            made.push(s);
          }
        }
        const panes = chart.panes();
        for (let i = 2; i < panes.length; i++) panes[i].setStretchFactor(0.35);
        added.current = { chart, series: made };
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
  }, [handle?.chart, handle?.main, symbol, tf, specKey, count, lastT, lastC, adj]);

  useEffect(() => () => {
    const a = added.current;
    if (a) for (const s of a.series) { try { a.chart.removeSeries(s); } catch { /* ignore */ } }
  }, []);
  return { errors, values };
}
