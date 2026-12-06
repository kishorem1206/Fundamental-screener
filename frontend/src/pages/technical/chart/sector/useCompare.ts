// Comparison with an NSE index: the index's close rebased onto the price pane (it starts where the stock's first loaded
// close is) and, in its own pane, the ratio line (stock ÷ index, rebased to 100) with the Market Structure page's
// RS-Ratio. Daily, weekly and monthly only: NSE publishes indices once a day.
import { useEffect, useRef, useState } from "react";
import { LineSeries, type IChartApi, type ISeriesApi, type SeriesType, type UTCTimestamp } from "lightweight-charts";
import { isStandardDaily, getCompare, type ChartTf, type CompareResponse } from "../chartApi";
import type { ChartHandle } from "../engine/ChartView";

const COLOR = "#38bdf8";

export function useCompare(handle: ChartHandle | null, symbol: string, tf: ChartTf, against: string | null) {
  const [data, setData] = useState<CompareResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const added = useRef<{ chart: IChartApi; series: ISeriesApi<SeriesType>[] } | null>(null);
  const daily = isStandardDaily(tf);       // the comparison lines up with 1D, 1W and 1M candles only
  const first = handle?.candles[0]?.t ?? 0;
  const lastT = handle?.candles[handle.candles.length - 1]?.t ?? 0;

  useEffect(() => {
    setData(null); setError(null);
    if (!against || !daily) return;
    let off = false;
    getCompare(symbol, against, tf).then((r) => { if (!off) setData(r); }).catch((e: Error) => { if (!off) setError(e.message); });
    return () => { off = true; };
  }, [symbol, tf, against, daily, lastT]);

  useEffect(() => {
    const clear = () => {
      const a = added.current;
      if (a) {
        for (const s of a.series) { try { a.chart.removeSeries(s); } catch { /* gone */ } }
        for (let i = a.chart.panes().length - 1; i >= 2; i--) { try { if (!a.chart.panes()[i].getSeries().length) a.chart.removePane(i); } catch { /* ignore */ } }
      }
      added.current = null;
    };
    clear();
    if (!handle || !data || !data.points.length || !against) return;
    const pts = data.points.filter((p) => p.t >= first && p.t <= lastT);   // replay: nothing after the last candle shown
    const base = pts[0];
    if (!base) return;
    const chart = handle.chart;
    const overlay = chart.addSeries(LineSeries, { priceScaleId: handle.main.options().priceScaleId, color: COLOR, lineWidth: 1, priceLineVisible: false, lastValueVisible: false, title: against }, 0);
    overlay.setData(pts.map((p) => ({ time: p.t as UTCTimestamp, value: (p.index / base.index) * base.close })));
    const pane = Math.max(2, chart.panes().length);
    const ratio = chart.addSeries(LineSeries, { color: COLOR, lineWidth: 2, priceLineVisible: false, title: `vs ${against} (=100 at start)` }, pane);
    ratio.setData(pts.map((p) => ({ time: p.t as UTCTimestamp, value: (p.ratio / base.ratio) * 100 })));
    ratio.createPriceLine({ price: 100, color: "rgba(148,163,184,0.5)", lineWidth: 1, lineStyle: 2, axisLabelVisible: false, title: "" });
    const rsr = chart.addSeries(LineSeries, { color: "rgba(245,185,66,0.8)", lineWidth: 1, priceLineVisible: false, title: "RS-Ratio" }, pane);
    rsr.setData(pts.filter((p) => p.rs_ratio !== null).map((p) => ({ time: p.t as UTCTimestamp, value: p.rs_ratio as number })));
    chart.panes()[pane]?.setStretchFactor(0.4);
    added.current = { chart, series: [overlay, ratio, rsr] };
    return clear;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [handle?.chart, handle?.main, data, first, lastT]);

  return { data, error, available: daily };
}

const OVERLAY_COLORS = ["#a78bfa", "#f472b6", "#34d399", "#fb923c", "#60a5fa"];

/** Extra comparison symbols (W1): each drawn on the price pane, starting at this chart's first close. No ratio pane. */
export function useOverlays(handle: ChartHandle | null, symbol: string, tf: ChartTf, overlays: string[]) {
  const [data, setData] = useState<Record<string, CompareResponse>>({});
  const added = useRef<{ chart: IChartApi; series: ISeriesApi<SeriesType>[] } | null>(null);
  const daily = isStandardDaily(tf);
  const key = overlays.join("|");
  const first = handle?.candles[0]?.t ?? 0;
  const lastT = handle?.candles[handle.candles.length - 1]?.t ?? 0;
  useEffect(() => {
    setData({});
    if (!overlays.length || !daily) return;
    let off = false;
    Promise.all(overlays.map((o) => getCompare(symbol, o, tf).then((r) => [o, r] as const).catch(() => null)))
      .then((rs) => { if (!off) setData(Object.fromEntries(rs.filter(Boolean) as [string, CompareResponse][])); });
    return () => { off = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [symbol, tf, key, daily]);
  useEffect(() => {
    const a = added.current;
    if (a) for (const s of a.series) { try { a.chart.removeSeries(s); } catch { /* gone */ } }
    added.current = null;
    if (!handle) return;
    const made: ISeriesApi<SeriesType>[] = [];
    overlays.forEach((o, i) => {
      const r = data[o];
      if (!r) return;
      const pts = r.points.filter((p) => p.t >= first && p.t <= lastT);
      const base = pts[0];
      if (!base) return;
      const s = handle.chart.addSeries(LineSeries, { priceScaleId: handle.main.options().priceScaleId, color: OVERLAY_COLORS[i % OVERLAY_COLORS.length], lineWidth: 1,
        priceLineVisible: false, lastValueVisible: true, title: r.against }, 0);
      s.setData(pts.map((p) => ({ time: p.t as UTCTimestamp, value: (p.index / base.index) * base.close })));
      made.push(s);
    });
    added.current = { chart: handle.chart, series: made };
    return () => { const b = added.current; if (b) for (const s of b.series) { try { b.chart.removeSeries(s); } catch { /* gone */ } } added.current = null; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [handle?.chart, handle?.main, data, first, lastT, key]);
  return { available: daily, colors: OVERLAY_COLORS };
}
