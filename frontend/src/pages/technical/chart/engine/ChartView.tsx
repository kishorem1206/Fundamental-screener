// The Lightweight Charts wrapper: one price series of the chosen type, a volume pane, crosshair readout, zoom and pan,
// and older history loaded when the user scrolls to the left edge. TradingView attribution stays visible (Apache-2.0).
// W1: the mouse wheel over a price axis stretches or squeezes that pane's prices around the pointer; scale modes
// (regular, percent, indexed to 100, log), invert, scale on the left, lock price-to-bar ratio, high/low lines, symbol
// label and countdown on the last price, the user's colours, grid, crosshair and watermark.
import { useEffect, useRef } from "react";
import {
  AreaSeries, BarSeries, BaselineSeries, CandlestickSeries, ColorType, CrosshairMode, HistogramSeries, LineSeries, LineStyle, LineType, createChart,
  createTextWatermark, type IChartApi, type IPriceLine, type ISeriesApi, type ITextWatermarkPluginApi, type SeriesType, type Time,
  type UTCTimestamp,
} from "lightweight-charts";
import { DEFAULT_SCALE, type ChartCandle, type ChartSettings, type ConstructItem, type ScaleState } from "../chartApi";
import { rgba } from "../drawings/tools";
import { alpha, type ChartColors } from "./colors";
import { makeView, type CustomKind } from "./customSeries";
import { heikinAshi, isConstructed, type ChartType } from "./transforms";

export interface ChartHandle { chart: IChartApi; main: ISeriesApi<SeriesType>; candles: ChartCandle[] }

interface Props {
  candles: ChartCandle[];
  resetKey: string;            // symbol + timeframe: a new key shows the latest candles; the same key keeps the view
  type: ChartType;
  colors: ChartColors;
  intraday: boolean;
  scale?: ScaleState;
  settings?: ChartSettings;
  title?: string;              // shown on the last-price label (symbol name, countdown)
  constructed?: ConstructItem[] | null;    // W2: the price-built types' items (Renko … session profiles)
  watermark?: string;
  onScaleChange?: (patch: Partial<ScaleState>) => void;
  onScaleMenu?: (x: number, y: number) => void;
  onNeedMore?: () => void;
  onHover?: (c: ChartCandle | null) => void;
  onUserHover?: (t: number | null) => void;   // the pointer on this chart only (for crosshair sync), never a crosshair set from code
  onReady?: (h: ChartHandle | null) => void;
  quietVolume?: boolean;       // Daylight: no volume axis labels and no pane divider (the volume reads as a band under the candles)
}

const t = (x: number) => x as UTCTimestamp;
export const CROSS_COLOR = "#9598a1";                     // the chart library's own crosshair grey
const CROSS_STYLE = { solid: LineStyle.Solid, dashed: LineStyle.LargeDashed, dotted: LineStyle.Dotted } as const;
const CROSS = { normal: CrosshairMode.Normal, magnet: CrosshairMode.Magnet, hidden: CrosshairMode.Hidden } as const;

function palette(k: ChartColors, s?: ChartSettings) {
  const sy = s?.symbol ?? {};
  return { up: sy.up || k.up, down: sy.down || k.down, wickUp: sy.wickUp || sy.up || k.up, wickDown: sy.wickDown || sy.down || k.down,
           borderUp: sy.borderUp || sy.up || k.up, borderDown: sy.borderDown || sy.down || k.down };
}

const CUSTOM: CustomKind[] = ["volume_candles", "hlc_area", "columns", "high_low", "kagi", "pnf", "tpo", "svp"];

function mainSeries(chart: IChartApi, type: ChartType, k: ChartColors, s?: ChartSettings): ISeriesApi<SeriesType> {
  const p = palette(k, s);
  // a page colour for the last-price line and label (Daylight's blue), else the last candle's colour
  const common = { priceLineVisible: true, lastValueVisible: s?.scales?.lastValue !== false,
                   ...(k.priceLine ? { priceLineColor: k.priceLine, priceLineStyle: LineStyle.SparseDotted } : {}) };
  if ((CUSTOM as string[]).includes(type)) {
    return chart.addCustomSeries(makeView(type as CustomKind, { up: p.up, down: p.down, line: k.line, text: k.text, accent: k.accent }), { ...common }) as unknown as ISeriesApi<SeriesType>;
  }
  switch (type) {
    case "bars": return chart.addSeries(BarSeries, { ...common, upColor: p.up, downColor: p.down, thinBars: false });
    case "line": return chart.addSeries(LineSeries, { ...common, color: k.line, lineWidth: 2 });
    case "line_markers": return chart.addSeries(LineSeries, { ...common, color: k.line, lineWidth: 2, pointMarkersVisible: true, pointMarkersRadius: 2.5 });
    case "step": return chart.addSeries(LineSeries, { ...common, color: k.line, lineWidth: 2, lineType: LineType.WithSteps });
    case "area": return chart.addSeries(AreaSeries, { ...common, lineColor: k.line, topColor: alpha(k.line, 0.3), bottomColor: alpha(k.line, 0.02) });
    case "baseline": return chart.addSeries(BaselineSeries, { ...common, topLineColor: p.up, bottomLineColor: p.down,
      topFillColor1: alpha(p.up, 0.25), topFillColor2: alpha(p.up, 0.03), bottomFillColor1: alpha(p.down, 0.03), bottomFillColor2: alpha(p.down, 0.25) });
    default: return chart.addSeries(CandlestickSeries, { ...common, upColor: type === "hollow" ? "rgba(0,0,0,0)" : p.up, downColor: p.down,
      borderUpColor: p.borderUp, borderDownColor: p.borderDown, wickUpColor: p.wickUp, wickDownColor: p.wickDown, borderVisible: true });
  }
}

function seriesData(cands: ChartCandle[], type: ChartType, k: ChartColors, s?: ChartSettings, built?: ConstructItem[] | null) {
  if (isConstructed(type)) {
    const items = built ?? [];
    if (type === "kagi") return items.map((x) => ({ time: t(x.t), value: x.v, from: x.from, thick: x.thick }));
    if (type === "pnf") return items.map((x) => ({ time: t(x.t), top: x.top, bottom: x.bottom, box: x.box, up: x.up }));
    if (type === "tpo" || type === "svp") return items.map((x) => ({ time: t(x.t), o: x.o, h: x.h, l: x.l, c: x.c, row: x.row, poc: x.poc, vah: x.vah, val: x.val, rows: x.rows }));
    const p = palette(k, s);
    return items.map((x) => {      // renko, line break, range: candles
      const base = { time: t(x.t), open: x.o, high: x.h, low: x.l, close: x.c };
      return { ...base, color: x.up ? p.up : p.down, borderColor: x.up ? p.up : p.down, wickColor: x.up ? p.up : p.down };
    });
  }
  const rows = type === "heikin" ? heikinAshi(cands) : cands;
  if (type === "line" || type === "area" || type === "baseline" || type === "line_markers" || type === "step") return rows.map((c) => ({ time: t(c.t), value: c.c }));
  if (type === "volume_candles" || type === "hlc_area" || type === "columns" || type === "high_low")
    return rows.map((c, i) => ({ time: t(c.t), open: c.o, high: c.h, low: c.l, close: c.c, volume: c.v ?? 0, prev: i ? rows[i - 1].c : c.o, faint: false }));
  const p = palette(k, s);
  return rows.map((c) => {
    const up = c.c >= c.o, col = up ? p.up : p.down;
    const base = { time: t(c.t), open: c.o, high: c.h, low: c.l, close: c.c };
    // the forming (live) candle is coloured like any other, so it reads as live; the legend still says "forming"
    // every candle in full colour (user, 2026-12-07): a partial one is named in the legend instead of faded
    if (type === "hollow") return { ...base, color: up ? "rgba(0,0,0,0)" : col, borderColor: col, wickColor: col };
    return base;
  });
}

/** The pane under a y coordinate (panes are stacked top to bottom with a 1px separator). */
function paneAt(chart: IChartApi, y: number): { index: number; top: number } | null {
  let top = 0;
  const panes = chart.panes();
  for (let i = 0; i < panes.length; i++) {
    const h = panes[i].getHeight();
    if (y >= top && y < top + h) return { index: i, top };
    top += h + 1;
  }
  return null;
}

/** Simple moving average of volume over n bars (from the n-th bar on). */
export function volumeMa(candles: ChartCandle[], n: number): [number, number][] {
  const out: [number, number][] = [];
  let sum = 0;
  candles.forEach((c, i) => { sum += c.v ?? 0; if (i >= n) sum -= candles[i - n].v ?? 0; if (i >= n - 1) out.push([c.t, sum / n]); });
  return out;
}
export function ChartView({ candles, resetKey, type, colors, intraday, scale = DEFAULT_SCALE, settings, title, watermark, constructed, onScaleChange,
                            onScaleMenu, onNeedMore, onHover, onUserHover, onReady, quietVolume = false }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const mainRef = useRef<ISeriesApi<SeriesType> | null>(null);
  const volRef = useRef<ISeriesApi<"Histogram"> | null>(null);
  const volMaRef = useRef<ISeriesApi<"Line"> | null>(null);
  const dataRef = useRef<ChartCandle[]>(candles);
  const keyRef = useRef<string | null>(null);
  const moreRef = useRef(onNeedMore);
  const hoverRef = useRef(onHover);
  const userHoverRef = useRef(onUserHover);
  const scaleRef = useRef(scale);
  const scaleCb = useRef(onScaleChange);
  const menuCb = useRef(onScaleMenu);
  const ratioRef = useRef<number | null>(null);
  const hlRef = useRef<IPriceLine[]>([]);
  const markRef = useRef<ITextWatermarkPluginApi<Time> | null>(null);
  userHoverRef.current = onUserHover;
  moreRef.current = onNeedMore;
  hoverRef.current = onHover;
  dataRef.current = candles;
  scaleRef.current = scale;
  scaleCb.current = onScaleChange;
  menuCb.current = onScaleMenu;

  // the chart itself: created once
  useEffect(() => {
    if (!box.current) return;
    const el = box.current;
    const chart = createChart(el, {
      autoSize: true,
      layout: { background: { type: ColorType.Solid, color: "rgba(0,0,0,0)" }, textColor: colors.text, attributionLogo: true,
                panes: { separatorColor: colors.border, enableResize: true } },
      grid: { vertLines: { color: colors.grid }, horzLines: { color: colors.grid } },
      crosshair: { mode: CrosshairMode.Normal },
      rightPriceScale: { borderColor: colors.border },
      leftPriceScale: { borderColor: colors.border, visible: false },
      timeScale: { borderColor: colors.border, rightOffset: 6, timeVisible: intraday, secondsVisible: false },
      handleScale: { axisPressedMouseMove: { time: true, price: true }, axisDoubleClickReset: { time: true, price: true }, mouseWheel: true, pinch: true },
    });
    chartRef.current = chart;
    chart.subscribeCrosshairMove((p) => {
      const tm = p.time as number | undefined;
      hoverRef.current?.(tm === undefined ? null : dataRef.current.find((c) => c.t === tm) ?? null);
      if (p.sourceEvent) userHoverRef.current?.(tm ?? null);
      else if (p.point === undefined) userHoverRef.current?.(null);
    });
    chart.timeScale().subscribeVisibleLogicalRangeChange((r) => {
      if (r && r.from < 15) moreRef.current?.();
      // lock price to bar ratio: the price span follows the number of bars shown
      const main = mainRef.current;
      if (!r || !main || !scaleRef.current.lockRatio) { ratioRef.current = null; return; }
      const ps = main.priceScale(), vr = ps.getVisibleRange();
      if (!vr) return;
      const bars = r.to - r.from, span = vr.to - vr.from;
      if (ratioRef.current === null) { ratioRef.current = span / bars; return; }
      const mid = (vr.from + vr.to) / 2, want = ratioRef.current * bars;
      ps.setAutoScale(false);
      ps.setVisibleRange({ from: mid - want / 2, to: mid + want / 2 });
    });

    // the price axes: wheel = stretch/squeeze around the pointer; right click = the scale menu
    const axisAt = (e: MouseEvent) => {
      const r = el.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
      const left = chart.priceScale("left").width(), right = chart.priceScale("right").width();
      const onAxis = (left > 0 && x <= left) || (right > 0 && x >= r.width - right);
      return onAxis ? { x, y } : null;
    };
    const wheel = (e: WheelEvent) => {
      const at = axisAt(e);
      if (!at) return;
      const pane = paneAt(chart, at.y);
      if (!pane) return;
      const series = chart.panes()[pane.index]?.getSeries()[0];
      if (!series) return;
      e.preventDefault(); e.stopPropagation();
      const ps = series.priceScale(), vr = ps.getVisibleRange();
      const anchor = series.coordinateToPrice(at.y - pane.top);
      if (!vr || anchor === null) return;
      const k = Math.exp(Math.max(-0.5, Math.min(0.5, e.deltaY * 0.0015)));   // wheel down widens the range (squeezes candles)
      const log = scaleRef.current.mode === 1 && pane.index === 0 && vr.from > 0 && (anchor as number) > 0;
      const f = (v: number) => (log ? Math.log(v) : v), g = (v: number) => (log ? Math.exp(v) : v);
      const a = f(anchor as number);
      ps.setAutoScale(false);
      ps.setVisibleRange({ from: g(a - (a - f(vr.from)) * k), to: g(a + (f(vr.to) - a) * k) });
      if (pane.index === 0) { ratioRef.current = null; scaleCb.current?.({ auto: false }); }
    };
    const menu = (e: MouseEvent) => {
      if (!axisAt(e) || !menuCb.current) return;
      e.preventDefault();
      menuCb.current(e.clientX, e.clientY);
    };
    el.addEventListener("wheel", wheel, { capture: true, passive: false });
    el.addEventListener("contextmenu", menu, true);
    return () => {
      el.removeEventListener("wheel", wheel, true); el.removeEventListener("contextmenu", menu, true);
      onReady?.(null); chart.remove(); chartRef.current = null; mainRef.current = null; volRef.current = null; volMaRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // theme, the user's canvas settings and the time axis
  const cv = settings?.canvas ?? {};
  const cross = { color: rgba(cv.crosshairColor || CROSS_COLOR, cv.crosshairOpacity ?? 1), width: (cv.crosshairWidth ?? 1) as 1 | 2 | 3 | 4, style: CROSS_STYLE[cv.crosshairStyle ?? "dashed"] };
  useEffect(() => {
    chartRef.current?.applyOptions({
      layout: { textColor: colors.text, panes: { separatorColor: quietVolume ? "rgba(0,0,0,0)" : colors.border },
                background: { type: ColorType.Solid, color: cv.background || "rgba(0,0,0,0)" } },
      grid: { vertLines: { color: colors.grid, visible: cv.gridVert !== false }, horzLines: { color: colors.grid, visible: cv.gridHorz !== false } },
      crosshair: { mode: CROSS[cv.crosshair ?? "normal"], vertLine: cross, horzLine: cross },
      rightPriceScale: { borderColor: colors.border }, leftPriceScale: { borderColor: colors.border },
      timeScale: { borderColor: colors.border, timeVisible: intraday },
      // Daylight prints prices the Indian way, with separators (1,339.00), and credits TradingView in the page's note
      // (the stock pill) instead of the logo on the chart, as the library's licence allows
      ...(quietVolume ? { layout: { attributionLogo: false, textColor: colors.text, panes: { separatorColor: "rgba(0,0,0,0)" },
                                    background: { type: ColorType.Solid, color: cv.background || "rgba(0,0,0,0)" } },
                          localization: { priceFormatter: (p: number) => p.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) } } : {}),
    });
  }, [colors, intraday, cv.background, cv.gridVert, cv.gridHorz, cv.crosshair, cross.color, cross.width, cross.style, quietVolume]);

  // the price series: rebuilt when the chart type, theme or symbol colours change
  const symKey = JSON.stringify(settings?.symbol ?? {}) + String(settings?.scales?.lastValue);
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;
    if (mainRef.current) chart.removeSeries(mainRef.current);
    if (volRef.current) chart.removeSeries(volRef.current);
    if (volMaRef.current) { chart.removeSeries(volMaRef.current); volMaRef.current = null; }
    hlRef.current = [];
    mainRef.current = mainSeries(chart, type, colors, settings);
    mainRef.current.applyOptions({ priceScaleId: scaleRef.current.left ? "left" : "right" });
    // Daylight: the volume pane's axis prints nothing (the legend's line above the chart gives the volume)
    const volFormat = quietVolume ? { type: "custom" as const, formatter: () => "" } : { type: "volume" as const };
    // (an overlay scale of its own: no axis at all, so the price axis keeps its width)
    const volScale = quietVolume ? { priceScaleId: "volume" } : {};
    volRef.current = chart.addSeries(HistogramSeries, { priceFormat: volFormat, priceLineVisible: false, lastValueVisible: false, ...volScale }, 1);
    // TradingView's Volume MA: 20 bars, on the volume pane
    volMaRef.current = chart.addSeries(LineSeries, { color: colors.volMa, lineWidth: 1, priceFormat: volFormat, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false, ...volScale }, 1);
    const panes = chart.panes();
    if (panes[1]) panes[1].setStretchFactor(0.22);
    if (panes[0]) panes[0].setStretchFactor(1);
    onReady?.({ chart, main: mainRef.current, candles: dataRef.current });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [type, colors, symKey, quietVolume]);

  // the scale: mode, invert, auto, side. Every series on the price pane shares the main series' scale.
  useEffect(() => {
    const chart = chartRef.current, main = mainRef.current;
    if (!chart || !main) return;
    const side = scale.left ? "left" : "right";
    chart.applyOptions({ leftPriceScale: { visible: scale.left }, rightPriceScale: { visible: !scale.left } });
    for (const s of chart.panes()[0]?.getSeries() ?? []) s.applyOptions({ priceScaleId: side });
    chart.priceScale(side, 0).applyOptions({ mode: scale.mode, invertScale: scale.invert, ...(scale.auto ? { autoScale: true } : {}) });
    if (!scale.lockRatio) ratioRef.current = null;
  }, [scale.mode, scale.invert, scale.auto, scale.left, scale.lockRatio, type, symKey]);

  // the last-price label: symbol name and countdown
  useEffect(() => { mainRef.current?.applyOptions({ title: settings?.scales?.symbolLabel === false ? "" : title ?? "" }); }, [title, settings?.scales?.symbolLabel, type, symKey]);

  // watermark: the symbol, faint, in the price pane
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;
    markRef.current?.detach(); markRef.current = null;
    if (!watermark || !cv.watermark) return;
    const pane = chart.panes()[0];
    if (pane) markRef.current = createTextWatermark(pane, { horzAlign: "center", vertAlign: "center", lines: [{ text: watermark, color: alpha(colors.text, 0.12), fontSize: 56 }] });
    return () => { markRef.current?.detach(); markRef.current = null; };
  }, [watermark, cv.watermark, colors.text, type]);

  // the data: replaced when candles change, keeping the visible range when older history is prepended
  useEffect(() => {
    const chart = chartRef.current, main = mainRef.current, vol = volRef.current;
    if (!chart || !main || !vol) return;
    const range = chart.timeScale().getVisibleRange();
    main.setData(seriesData(candles, type, colors, settings, constructed) as never);
    vol.setData(isConstructed(type) ? [] : candles.map((c) => ({ time: t(c.t), value: c.v ?? 0, color: c.c >= c.o ? colors.volUp : colors.volDown })));
    volMaRef.current?.setData(isConstructed(type) ? [] : volumeMa(candles, 20).map(([tt, v]) => ({ time: t(tt), value: v })));
    if (!candles.length) { onReady?.({ chart, main, candles }); return; }
    if (keyRef.current !== resetKey) {
      keyRef.current = resetKey;
      chart.timeScale().setVisibleLogicalRange({ from: Math.max(0, candles.length - 150), to: candles.length + 5 });
      // a new stock or timeframe always fits its own prices: a stretched or dragged price axis from the previous one
      // would otherwise keep showing the old price range
      for (const side of ["left", "right"] as const) { try { chart.priceScale(side, 0).applyOptions({ autoScale: true }); } catch { /* no such scale */ } }
      ratioRef.current = null;
      if (!scale.auto || scale.lockRatio) scaleCb.current?.({ auto: true, lockRatio: false });
    } else if (range) chart.timeScale().setVisibleRange(range);
    onReady?.({ chart, main, candles });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [candles, type, colors, resetKey, symKey, constructed]);

  // high and low of the candles in view, as dashed price lines
  const showHL = !!settings?.scales?.highLow;
  useEffect(() => {
    const chart = chartRef.current, main = mainRef.current;
    if (!chart || !main) return;
    const clear = () => { for (const l of hlRef.current) { try { main.removePriceLine(l); } catch { /* series gone */ } } hlRef.current = []; };
    if (!showHL) { clear(); return; }
    const draw = () => {
      clear();
      const r = chart.timeScale().getVisibleLogicalRange(), cs = dataRef.current;
      if (!r || !cs.length) return;
      const inView = cs.slice(Math.max(0, Math.floor(r.from)), Math.min(cs.length, Math.ceil(r.to) + 1));
      if (!inView.length) return;
      const hi = Math.max(...inView.map((c) => c.h)), lo = Math.min(...inView.map((c) => c.l));
      hlRef.current = [main.createPriceLine({ price: hi, color: alpha(colors.up, 0.7), lineWidth: 1, lineStyle: 1, axisLabelVisible: true, title: "High" }),
                       main.createPriceLine({ price: lo, color: alpha(colors.down, 0.7), lineWidth: 1, lineStyle: 1, axisLabelVisible: true, title: "Low" })];
    };
    draw();
    chart.timeScale().subscribeVisibleLogicalRangeChange(draw);
    return () => { chart.timeScale().unsubscribeVisibleLogicalRangeChange(draw); clear(); };
  }, [showHL, candles, type, symKey, colors]);

  return <div ref={box} className="w-full h-full" />;
}
