// E4: the Elliott count on the chart while the Elliott panel is open, or always once pinned. Fetched for the chart's
// symbol and timeframe, again when a candle completes. Hidden in replay (the stored count uses later candles) and in
// the dividend-adjusted view (the count is read on split- and bonus-adjusted prices only), with a note saying so.
import { useEffect, useMemo, useRef, useState } from "react";
import type { ChartHandle } from "../engine/ChartView";
import { makeMapper } from "../drawings/geometry";
import { resolve, useChartColors } from "../engine/colors";
import { ElliottPrimitive, type EwColors, type EwShow } from "./ElliottPrimitive";
import { getChartElliott, type EwChartCount } from "./ewChart";

export interface EwPrefs extends EwShow { pinned: boolean }
const KEY = "chart_elliott_v1";
const DEFAULT: EwPrefs = { pinned: false, alternates: true, zone: true, projection: false };
export const loadEwPrefs = (): EwPrefs => { try { return { ...DEFAULT, ...JSON.parse(localStorage.getItem(KEY) || "{}") }; } catch { return DEFAULT; } };
export const saveEwPrefs = (p: EwPrefs) => localStorage.setItem(KEY, JSON.stringify(p));

export function useElliott(handle: ChartHandle | null, symbol: string, tf: string, want: boolean, prefs: EwPrefs,
                           block: { replay: boolean; adj: boolean; built: boolean }) {
  const prim = useRef(new ElliottPrimitive());
  const [data, setData] = useState<EwChartCount | null>(null);
  const [error, setError] = useState<string | null>(null);
  const lastDone = [...(handle?.candles ?? [])].reverse().find(c => c.done)?.t ?? 0;
  const stale = data?.primary && data.as_of_t !== lastDone;
  const hidden = stale ? "The chart and scan have different last completed candles. Refresh the scan."
    : block.replay ? "Replay: the Elliott count is hidden (it is read on candles after the replay date)."
    : block.adj ? "Adjusted view: the Elliott count is hidden (it is read on prices adjusted for splits and bonuses only)."
    : block.built ? "This chart type is built from price alone; the Elliott count needs candles." : null;
  const on = want && !hidden;
  const theme = useChartColors();
  const colors = useMemo<EwColors>(() => ({
    wave: resolve("var(--text)"), alt: resolve("var(--muted)"), invalid: resolve("var(--dn-t)"), proj: resolve("var(--text-muted)"),
    zone: resolve("rgba(var(--overlay-rgb), 0.10)"), zoneEdge: resolve("rgba(var(--overlay-rgb), 0.30)"), bg: theme.panel,
  }), [theme]);

  useEffect(() => { setData(null); setError(null); }, [symbol, tf]);
  useEffect(() => {
    if (!want) return;
    let off = false;
    getChartElliott(symbol, tf).then((r) => { if (!off) { setData(r); setError(null); } }).catch((e: Error) => { if (!off) setError(e.message); });
    return () => { off = true; };
  }, [want, symbol, tf, lastDone]);

  useEffect(() => {
    if (!handle || !on) return;
    const p = prim.current;
    handle.main.attachPrimitive(p);
    return () => { try { handle.main.detachPrimitive(p); } catch { /* series gone */ } };
  }, [handle?.main, on]);   // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!handle || !on) return;
    prim.current.update({ count: data?.available ? data : null, colors, show: { alternates: prefs.alternates, zone: prefs.zone, projection: prefs.projection },
                          mapper: makeMapper(handle.chart, handle.main, handle.candles.map((c) => c.t)) });
  });

  /** scroll the chart so the whole count is in view */
  const focus = () => {
    const pts = data?.primary?.points ?? [];
    if (!handle || pts.length < 2) return;
    const times = handle.candles.map((c) => c.t);
    const a = times.findIndex((t) => t >= (pts[0].t ?? 0));
    if (a < 0) return;
    const end = times.length - 1, pad = Math.max(10, Math.round((end - a) * 0.15));
    handle.chart.timeScale().setVisibleLogicalRange({ from: a - pad, to: end + pad });
  };
  return { data, error, hidden, on, focus };
}
