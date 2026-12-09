// What the app already knows about the stock, on its chart (W1): results (E), dividends (D), splits and bonuses (S) as
// markers under the candles, and the screeners' readings: the Trendline Pressure lines drawn on 1D/1W, the Stage and
// the Bollinger / RSI / MACD signals for this timeframe as legend chips. All read from stored tables.
import { useEffect, useMemo, useRef, useState } from "react";
import { createSeriesMarkers, type ISeriesMarkersPluginApi, type IPrimitivePaneRenderer, type IPrimitivePaneView, type ISeriesPrimitive,
  type SeriesAttachedParameter, type SeriesMarker, type Time, type UTCTimestamp } from "lightweight-charts";
import type { CanvasRenderingTarget2D } from "fancy-canvas";
import { getEvents, getSignals, isIntraday, normalizeTf, type ChartCandle, type ChartEvents, type ChartSettings, type ChartSignals, type ChartTf, type TrendlineSignal } from "../chartApi";
import type { ChartHandle } from "../engine/ChartView";
import { useChartColors } from "../engine/colors";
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

type LinesState = { lines: TrendlineSignal[]; mapper: Mapper | null; color: string | null };
class LinesRenderer implements IPrimitivePaneRenderer {
  constructor(private s: LinesState) {}
  draw(target: CanvasRenderingTarget2D) {
    const m = this.s.mapper;
    if (!m) return;
    target.useMediaCoordinateSpace(({ context: ctx }) => {
      for (const l of this.s.lines) {
        const x0 = m.toX(l.start.t), y0 = m.toY(l.start.p), x1 = m.toX(l.end.t), y1 = m.toY(l.end.p);
        if (x0 === null || y0 === null || x1 === null || y1 === null) continue;
        ctx.save();
        // a page colour (Daylight: one ink line, the state named in its tooltip-free legend) or red, green once broken
        ctx.strokeStyle = this.s.color ?? (l.state === "BROKEN" ? "rgba(34,197,94,0.8)" : "rgba(239,68,68,0.85)");
        ctx.lineWidth = this.s.color ? (l.lead ? 1.8 : 1.2) : l.lead ? 2 : 1.2; ctx.setLineDash(l.state === "CANDIDATE" ? [6, 4] : []);
        ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
        if (!this.s.color) {
          ctx.font = "10px sans-serif"; ctx.fillStyle = ctx.strokeStyle;
          ctx.fillText(`Trendline ${l.number} · ${l.state.toLowerCase()}`, x0 + 4, y0 - 6);
        }
        ctx.restore();
      }
    });
  }
}

/** Daylight's event markers: an outlined circle with the letter inside, under the candle's low. */
type Mark = { t: number; low: number; kinds: string[] };
type MarksState = { marks: Mark[]; mapper: Mapper | null; color: string; fill: string };
class MarksRenderer implements IPrimitivePaneRenderer {
  constructor(private s: MarksState) {}
  draw(target: CanvasRenderingTarget2D) {
    const m = this.s.mapper;
    if (!m) return;
    target.useMediaCoordinateSpace(({ context: ctx }) => {
      for (const k of this.s.marks) {
        const x = m.toX(k.t), y = m.toY(k.low);
        if (x === null || y === null) continue;
        k.kinds.forEach((letter, i) => {
          const cy = y + 14 + i * 20;
          ctx.save();
          ctx.beginPath(); ctx.arc(x, cy, 8, 0, Math.PI * 2);
          ctx.fillStyle = this.s.fill; ctx.fill();
          ctx.lineWidth = 1.3; ctx.strokeStyle = this.s.color; ctx.stroke();
          ctx.fillStyle = this.s.color; ctx.font = "600 10px Poppins, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
          ctx.fillText(letter, x, cy + 0.5);
          ctx.restore();
        });
      }
    });
  }
}
class MarksPrimitive implements ISeriesPrimitive<Time> {
  state: MarksState = { marks: [], mapper: null, color: "#0f86d0", fill: "#ffffff" };
  private req: (() => void) | null = null;
  private views: IPrimitivePaneView[] = [{ zOrder: () => "top" as const, renderer: () => new MarksRenderer(this.state) }];
  attached(p: SeriesAttachedParameter<Time>) { this.req = p.requestUpdate; }
  detached() { this.req = null; }
  paneViews() { return this.views; }
  update(patch: Partial<MarksState>) { Object.assign(this.state, patch); this.req?.(); }
}

class LinesPrimitive implements ISeriesPrimitive<Time> {
  state: LinesState = { lines: [], mapper: null, color: null };
  private req: (() => void) | null = null;
  private views: IPrimitivePaneView[] = [{ zOrder: () => "normal" as const, renderer: () => new LinesRenderer(this.state) }];
  attached(p: SeriesAttachedParameter<Time>) { this.req = p.requestUpdate; }
  detached() { this.req = null; }
  paneViews() { return this.views; }
  update(patch: Partial<LinesPrimitive["state"]>) { Object.assign(this.state, patch); this.req?.(); }
}

export function useChartContext(handle: ChartHandle | null, symbol: string, tf: ChartTf, settings?: ChartSettings) {
  const colors = useChartColors();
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
  // a page colour for the markers (Daylight) draws them as outlined circles; otherwise the library's markers, one colour each
  const marks = useRef(new MarksPrimitive());
  useEffect(() => {
    if (!handle || !colors.event) return;
    const p = marks.current;
    handle.main.attachPrimitive(p);
    return () => { try { handle.main.detachPrimitive(p); } catch { /* gone */ } };
  }, [handle?.main, colors.event]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const sorted = [...byCandle.entries()].sort((a, b) => a[0] - b[0]);
    if (colors.event) {
      plugin.current?.setMarkers([]);
      if (!handle) return;
      const low = new Map(handle.candles.map((c) => [c.t, c.l]));
      marks.current.update({ color: colors.event, fill: colors.panel, mapper: makeMapper(handle.chart, handle.main, handle.candles.map((c) => c.t)),
        marks: sorted.map(([t, items]) => ({ t, low: low.get(t) ?? 0, kinds: (["E", "D", "S"] as const).filter((k) => items.some((i) => i.kind === k)) })) });
      return;
    }
    const ms: SeriesMarker<Time>[] = [];
    for (const [t, items] of sorted) {
      for (const k of ["E", "D", "S"] as const) if (items.some((i) => i.kind === k)) ms.push({ time: t as UTCTimestamp, position: "belowBar", shape: "circle", color: COL[k], text: k, size: 0.6 });
    }
    plugin.current?.setMarkers(ms);
  }, [byCandle, handle, handle?.main, colors.event, colors.panel]);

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
    prim.current.update({ lines, color: colors.trendline, mapper: makeMapper(handle.chart, handle.main, handle.candles.map((c) => c.t)) });
  }, [handle, handle?.candles, lines, colors.trendline]);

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
