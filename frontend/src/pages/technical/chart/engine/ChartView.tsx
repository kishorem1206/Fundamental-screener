// The Lightweight Charts wrapper: one price series of the chosen type, a volume pane, crosshair readout, zoom and pan,
// and older history loaded when the user scrolls to the left edge. TradingView attribution stays visible (Apache-2.0).
import { useEffect, useRef } from "react";
import {
  AreaSeries, BarSeries, BaselineSeries, CandlestickSeries, ColorType, CrosshairMode, HistogramSeries, LineSeries, createChart,
  type IChartApi, type ISeriesApi, type SeriesType, type Time, type UTCTimestamp,
} from "lightweight-charts";
import type { ChartCandle } from "../chartApi";
import { alpha, type ChartColors } from "./colors";
import { heikinAshi, type ChartType } from "./transforms";

export interface ChartHandle { chart: IChartApi; main: ISeriesApi<SeriesType>; candles: ChartCandle[] }

interface Props {
  candles: ChartCandle[];
  resetKey: string;            // symbol + timeframe: a new key shows the latest candles; the same key keeps the view
  type: ChartType;
  colors: ChartColors;
  intraday: boolean;
  onNeedMore?: () => void;
  onHover?: (c: ChartCandle | null) => void;
  onUserHover?: (t: number | null) => void;   // the pointer on this chart only (for crosshair sync), never a crosshair set from code
  onReady?: (h: ChartHandle | null) => void;
}

const t = (x: number) => x as UTCTimestamp;

function mainSeries(chart: IChartApi, type: ChartType, k: ChartColors): ISeriesApi<SeriesType> {
  const common = { priceLineVisible: true, lastValueVisible: true };
  switch (type) {
    case "bars": return chart.addSeries(BarSeries, { ...common, upColor: k.up, downColor: k.down, thinBars: false });
    case "line": return chart.addSeries(LineSeries, { ...common, color: k.line, lineWidth: 2 });
    case "area": return chart.addSeries(AreaSeries, { ...common, lineColor: k.line, topColor: alpha(k.line, 0.3), bottomColor: alpha(k.line, 0.02) });
    case "baseline": return chart.addSeries(BaselineSeries, { ...common, topLineColor: k.up, bottomLineColor: k.down,
      topFillColor1: alpha(k.up, 0.25), topFillColor2: alpha(k.up, 0.03), bottomFillColor1: alpha(k.down, 0.03), bottomFillColor2: alpha(k.down, 0.25) });
    default: return chart.addSeries(CandlestickSeries, { ...common, upColor: type === "hollow" ? "rgba(0,0,0,0)" : k.up, downColor: k.down,
      borderUpColor: k.up, borderDownColor: k.down, wickUpColor: k.up, wickDownColor: k.down, borderVisible: true });
  }
}

function seriesData(cands: ChartCandle[], type: ChartType, k: ChartColors) {
  const rows = type === "heikin" ? heikinAshi(cands) : cands;
  if (type === "line" || type === "area" || type === "baseline") return rows.map((c) => ({ time: t(c.t), value: c.c }));
  return rows.map((c) => {
    const up = c.c >= c.o, col = up ? k.up : k.down;
    const base = { time: t(c.t), open: c.o, high: c.h, low: c.l, close: c.c };
    if (!c.done) return { ...base, color: "rgba(0,0,0,0)", borderColor: k.accent, wickColor: k.accent };   // still forming
    if (c.partial) return { ...base, color: type === "hollow" && up ? "rgba(0,0,0,0)" : alpha(col, 0.45), borderColor: alpha(col, 0.6), wickColor: alpha(col, 0.6) };
    if (type === "hollow") return { ...base, color: up ? "rgba(0,0,0,0)" : col, borderColor: col, wickColor: col };
    return base;
  });
}

export function ChartView({ candles, resetKey, type, colors, intraday, onNeedMore, onHover, onUserHover, onReady }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const mainRef = useRef<ISeriesApi<SeriesType> | null>(null);
  const volRef = useRef<ISeriesApi<"Histogram"> | null>(null);
  const dataRef = useRef<ChartCandle[]>(candles);
  const keyRef = useRef<string | null>(null);
  const moreRef = useRef(onNeedMore);
  const hoverRef = useRef(onHover);
  const userHoverRef = useRef(onUserHover);
  userHoverRef.current = onUserHover;
  moreRef.current = onNeedMore;
  hoverRef.current = onHover;
  dataRef.current = candles;

  // the chart itself: created once
  useEffect(() => {
    if (!box.current) return;
    const chart = createChart(box.current, {
      autoSize: true,
      layout: { background: { type: ColorType.Solid, color: "rgba(0,0,0,0)" }, textColor: colors.text, attributionLogo: true,
                panes: { separatorColor: colors.border, enableResize: true } },
      grid: { vertLines: { color: colors.grid }, horzLines: { color: colors.grid } },
      crosshair: { mode: CrosshairMode.Normal },
      rightPriceScale: { borderColor: colors.border },
      timeScale: { borderColor: colors.border, rightOffset: 6, timeVisible: intraday, secondsVisible: false },
    });
    chartRef.current = chart;
    chart.subscribeCrosshairMove((p) => {
      const tm = p.time as number | undefined;
      hoverRef.current?.(tm === undefined ? null : dataRef.current.find((c) => c.t === tm) ?? null);
      if (p.sourceEvent) userHoverRef.current?.(tm ?? null);
      else if (p.point === undefined) userHoverRef.current?.(null);
    });
    chart.timeScale().subscribeVisibleLogicalRangeChange((r) => { if (r && r.from < 15) moreRef.current?.(); });
    return () => { onReady?.(null); chart.remove(); chartRef.current = null; mainRef.current = null; volRef.current = null; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // theme and time-axis options
  useEffect(() => {
    chartRef.current?.applyOptions({
      layout: { textColor: colors.text, panes: { separatorColor: colors.border } },
      grid: { vertLines: { color: colors.grid }, horzLines: { color: colors.grid } },
      rightPriceScale: { borderColor: colors.border }, timeScale: { borderColor: colors.border, timeVisible: intraday },
    });
  }, [colors, intraday]);

  // the price series: rebuilt when the chart type or theme changes
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;
    if (mainRef.current) chart.removeSeries(mainRef.current);
    if (volRef.current) chart.removeSeries(volRef.current);
    mainRef.current = mainSeries(chart, type, colors);
    volRef.current = chart.addSeries(HistogramSeries, { priceFormat: { type: "volume" }, priceLineVisible: false, lastValueVisible: false }, 1);
    const panes = chart.panes();
    if (panes[1]) panes[1].setStretchFactor(0.22);
    if (panes[0]) panes[0].setStretchFactor(1);
    onReady?.({ chart, main: mainRef.current, candles: dataRef.current });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [type, colors]);

  // the data: replaced when candles change, keeping the visible range when older history is prepended
  useEffect(() => {
    const chart = chartRef.current, main = mainRef.current, vol = volRef.current;
    if (!chart || !main || !vol) return;
    const range = chart.timeScale().getVisibleRange();
    main.setData(seriesData(candles, type, colors) as never);
    vol.setData(candles.map((c) => ({ time: t(c.t), value: c.v ?? 0, color: alpha(c.c >= c.o ? colors.up : colors.down, c.done ? 0.45 : 0.2) })));
    if (!candles.length) { onReady?.({ chart, main, candles }); return; }
    if (keyRef.current !== resetKey) {
      keyRef.current = resetKey;
      chart.timeScale().setVisibleLogicalRange({ from: Math.max(0, candles.length - 150), to: candles.length + 5 });
    } else if (range) chart.timeScale().setVisibleRange(range);
    onReady?.({ chart, main, candles });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [candles, type, colors, resetKey]);

  return <div ref={box} className="w-full h-full" />;
}
