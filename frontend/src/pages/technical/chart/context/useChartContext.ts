// What the app already knows about the stock, on its chart (W1): results (E), dividends (D), splits and bonuses (S) as
// markers under the candles, and the screeners' readings: the Trendline Pressure lines drawn on 1D/1W, the Stage and
// the Bollinger / RSI / MACD signals for this timeframe as legend chips. All read from stored tables.
import { useEffect, useMemo, useRef, useState } from "react";
import { createSeriesMarkers, type ISeriesMarkersPluginApi, type IPrimitivePaneRenderer, type IPrimitivePaneView, type ISeriesPrimitive,
  type SeriesAttachedParameter, type SeriesMarker, type Time, type UTCTimestamp } from "lightweight-charts";
import type { CanvasRenderingTarget2D } from "fancy-canvas";
import { getEvents, getSignals, isIntraday, normalizeTf, type ChartCandle, type ChartEvents, type ChartSettings, type ChartSignals, type ChartTf, type TrendlineSignal } from "../chartApi";
import type { ChartHandle } from "../engine/ChartView";
import { makeMapper, type Mapper } from "../drawings/geometry";

export interface EventItem { kind: "E" | "D" | "S"; date: string; text: string }
const COL = { E: "#38bdf8", D: "#22c55e", S: "#f5b942" } as const;
const dayEpoch = (iso: string) => Date.UTC(Number(iso.slice(0, 4)), Number(iso.slice(5, 7)) - 1, Number(iso.slice(8, 10))) / 1000;

/** The candle a calendar date belongs to: the last candle starting on or before it (the first of that day intraday). */
function candleFor(cands: ChartCandle[], iso: string, intraday: boolean): number | null {
  const d = dayEpoch(iso);
  if (intraday) { const c = cands.find((x) => x.t >= d && x.t < d + 86400); return c ? c.t : null; }
  let best: number | null = null;
  for (const c of cands) { if (c.t <= d) best = c.t; else break; }
  return best !== null && d - best < 40 * 86400 ? best : null;
}

class LinesRenderer implements IPrimitivePaneRenderer {
  constructor(private s: { lines: TrendlineSignal[]; mapper: Mapper | null }) {}
  draw(target: CanvasRenderingTarget2D) {
    const m = this.s.mapper;
    if (!m) return;
    target.useMediaCoordinateSpace(({ context: ctx }) => {
      for (const l of this.s.lines) {
        const x0 = m.toX(l.start.t), y0 = m.toY(l.start.p), x1 = m.toX(l.end.t), y1 = m.toY(l.end.p);
        if (x0 === null || y0 === null || x1 === null || y1 === null) continue;
        ctx.save();
        ctx.strokeStyle = l.state === "BROKEN" ? "rgba(34,197,94,0.8)" : "rgba(239,68,68,0.85)";
        ctx.lineWidth = l.lead ? 2 : 1.2; ctx.setLineDash(l.state === "CANDIDATE" ? [6, 4] : []);
        ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
        ctx.font = "10px sans-serif"; ctx.fillStyle = ctx.strokeStyle;
        ctx.fillText(`Trendline ${l.number} · ${l.state.toLowerCase()}`, x0 + 4, y0 - 6);
        ctx.restore();
      }
    });
  }
}
class LinesPrimitive implements ISeriesPrimitive<Time> {
  state: { lines: TrendlineSignal[]; mapper: Mapper | null } = { lines: [], mapper: null };
  private req: (() => void) | null = null;
  private views: IPrimitivePaneView[] = [{ zOrder: () => "normal" as const, renderer: () => new LinesRenderer(this.state) }];
  attached(p: SeriesAttachedParameter<Time>) { this.req = p.requestUpdate; }
  detached() { this.req = null; }
  paneViews() { return this.views; }
  update(patch: Partial<LinesPrimitive["state"]>) { Object.assign(this.state, patch); this.req?.(); }
}

export function useChartContext(handle: ChartHandle | null, symbol: string, tf: ChartTf, settings?: ChartSettings) {
  const [events, setEvents] = useState<ChartEvents | null>(null);
  const [signals, setSignals] = useState<ChartSignals | null>(null);
  useEffect(() => {
    let off = false;
    setEvents(null); setSignals(null);
    getEvents(symbol).then((e) => { if (!off) setEvents(e); }).catch(() => {});
    getSignals(symbol).then((s) => { if (!off) setSignals(s); }).catch(() => {});
    return () => { off = true; };
  }, [symbol]);

  const ev = settings?.events ?? {};
  const cands = handle?.candles ?? [];
  const intraday = isIntraday(tf);
  const byCandle = useMemo(() => {
    const out = new Map<number, EventItem[]>();
    if (!events || !cands.length) return out;
    const add = (kind: EventItem["kind"], date: string, text: string) => {
      const t = candleFor(cands, date, intraday);
      if (t === null) return;
      out.set(t, [...(out.get(t) ?? []), { kind, date, text }]);
    };
    if (ev.earnings !== false) for (const e of events.earnings) if (!e.upcoming) add("E", e.date, `Results${e.quarter ? ` ${e.quarter}` : ""}: ${e.purpose}`);
    if (ev.dividends !== false) for (const d of events.dividends) add("D", d.date, `Dividend${d.amount ? ` ₹${d.amount}` : ""} (ex-date)`);
    if (ev.splits !== false) for (const s of events.splits) add("S", s.date, `${s.type === "BONUS" ? "Bonus" : "Split"}: ${s.purpose}`);
    return out;
  }, [events, cands, intraday, ev.earnings, ev.dividends, ev.splits]);
  const next = events?.earnings.find((e) => e.upcoming) ?? null;

  const plugin = useRef<ISeriesMarkersPluginApi<Time> | null>(null);
  useEffect(() => {
    if (!handle) return;
    plugin.current = createSeriesMarkers(handle.main, [], { zOrder: "aboveSeries" });
    return () => { try { plugin.current?.detach(); } catch { /* gone */ } plugin.current = null; };
  }, [handle?.main]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const ms: SeriesMarker<Time>[] = [];
    for (const [t, items] of [...byCandle.entries()].sort((a, b) => a[0] - b[0])) {
      for (const k of ["E", "D", "S"] as const) if (items.some((i) => i.kind === k)) ms.push({ time: t as UTCTimestamp, position: "belowBar", shape: "circle", color: COL[k], text: k, size: 0.6 });
    }
    plugin.current?.setMarkers(ms);
  }, [byCandle, handle?.main]);

  // the Trendline Pressure lines on their own timeframe
  const lines = useMemo(() => (settings?.events?.trendlines === false || !signals ? [] : signals.trendlines.filter((l) => normalizeTf(l.tf) === tf)), [signals, tf, settings?.events?.trendlines]);
  const prim = useRef(new LinesPrimitive());
  useEffect(() => {
    if (!handle) return;
    const p = prim.current;
    handle.main.attachPrimitive(p);
    return () => { try { handle.main.detachPrimitive(p); } catch { /* gone */ } };
  }, [handle?.main]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!handle) return;
    prim.current.update({ lines, mapper: makeMapper(handle.chart, handle.main, handle.candles.map((c) => c.t)) });
  }, [handle, handle?.candles, lines]);

  const chips = useMemo(() => {
    if (!signals) return [];
    const out: { text: string; dir: string; title: string }[] = [];
    if (signals.stage?.stage) out.push({ text: `Stage ${signals.stage.stage}${signals.stage.sub_stage ? ` ${signals.stage.sub_stage}` : ""}`, dir: signals.stage.stage === 2 ? "bullish" : signals.stage.stage === 4 ? "bearish" : "neutral",
      title: `Stage Screener, weekly, as of ${signals.stage.as_of}${signals.stage.weeks ? ` · ${signals.stage.weeks} weeks in stage` : ""}` });
    const bb = signals.bollinger.find((b) => normalizeTf(b.tf) === tf);
    if (bb && bb.signal !== "NEUTRAL") out.push({ text: `BB ${bb.signal.replace(/_/g, " ").toLowerCase()}`, dir: bb.direction, title: `Bollinger screener, ${tf}, as of ${bb.as_of}` });
    for (const m of signals.mtf.filter((x) => normalizeTf(x.tf) === tf)) out.push({ text: `${m.indicator} ${m.signal.replace(/_/g, " ").toLowerCase()}`, dir: m.direction, title: `${m.indicator} screener, ${tf}, as of ${m.as_of}` });
    return out;
  }, [signals, tf]);
  return { byCandle, next, chips, lines };
}
