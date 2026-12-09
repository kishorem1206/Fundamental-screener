// One chart's body (Technical Screener → Chart): candles from the stored tables through /api/technical/chart, every
// candle saying where it came from, the live refresh, replay cut-off, and the legend drawn over the chart (status
// line, OHLC, then whatever the cell adds: indicators, screener signals). The controls live in the shell (W1).
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { LIVE_POLL_MS, getCandles, getConstruct, isIndex, isIntraday, mergeSince, parseTf, type CandlesResponse, type ChartCandle, type ChartSettings, type ChartTf,
  type ConstructItem, type ConstructResponse, type ScaleState, type TypeOpts } from "./chartApi";
import { ChartView, type ChartHandle } from "./engine/ChartView";
import { useChartColors } from "./engine/colors";
import { CHART_TYPES, isConstructed, type ChartType } from "./engine/transforms";

/** The price-built items as candles (for the legend, the drawings' time mapping and replay). */
function asCandles(type: ChartType, items: ConstructItem[]): ChartCandle[] {
  return items.map((x) => {
    let o = x.o ?? 0, h = x.h ?? 0, l = x.l ?? 0, c = x.c ?? 0;
    if (type === "kagi") { o = x.from ?? 0; c = x.v ?? 0; h = Math.max(o, c); l = Math.min(o, c); }
    if (type === "pnf") { const top = (x.top ?? 0) + (x.box ?? 0); o = x.up ? x.bottom ?? 0 : top; c = x.up ? top : x.bottom ?? 0; h = top; l = x.bottom ?? 0; }
    return { t: x.t, o, h, l, c, v: null, done: !x.forming, partial: false, src: type };
  });
}
const OPT_LABEL: Record<string, string> = { box: "box", reversal: "reversal", lines: "lines", sessions: "sessions" };
const OPTS_FOR: Partial<Record<ChartType, (keyof TypeOpts)[]>> = { renko: ["box"], range: ["box"], kagi: ["reversal"], pnf: ["box", "reversal"], line_break: ["lines"], tpo: ["sessions"], svp: ["sessions"] };

const fmt = (x: number | null | undefined, d = 2) => (x === null || x === undefined ? "—" : x.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));
const fmtVol = (v: number | null) => (v === null ? "—" : v >= 1e7 ? `${(v / 1e7).toFixed(2)} Cr` : v >= 1e5 ? `${(v / 1e5).toFixed(2)} L` : v.toLocaleString("en-IN"));

/** Daylight's date: "7 Dec 2026", with the time on intraday charts. */
export function dayLabel(t: number, tf: ChartTf): string {
  const d = new Date(t * 1000);
  const day = d.toLocaleDateString("en-GB", { timeZone: "UTC", day: "numeric", month: "short", year: "numeric" });
  return isIntraday(tf) ? `${day} ${d.toLocaleTimeString("en-GB", { timeZone: "UTC", hour: "2-digit", minute: "2-digit", hour12: false })}` : day;
}

export function when(t: number, tf: ChartTf): string {
  const d = new Date(t * 1000);     // IST wall-clock time sent as UTC
  const day = d.toLocaleDateString("en-IN", { timeZone: "UTC", day: "2-digit", month: "short", year: "numeric" });
  return isIntraday(tf) ? `${day} ${d.toLocaleTimeString("en-IN", { timeZone: "UTC", hour: "2-digit", minute: "2-digit", hour12: false })}` : day;
}

/** Seconds until the forming candle closes (intraday buckets from 09:15 IST, the daily candle at 15:30). */
export function secondsToClose(tf: ChartTf, now = new Date()): number | null {
  const p = parseTf(tf);
  if (!p || (p.kind !== "min" && !(p.kind === "day" && p.n === 1))) return null;
  const ist = new Date(now.getTime() + 330 * 60_000);            // IST wall clock in UTC fields
  const mins = ist.getUTCHours() * 60 + ist.getUTCMinutes() + ist.getUTCSeconds() / 60;
  const open = 9 * 60 + 15, close = 15 * 60 + 30;
  if (mins < open || mins >= close) return null;
  const end = p.kind === "day" ? close : Math.min(close, open + (Math.floor((mins - open) / p.n) + 1) * p.n);
  return Math.round((end - mins) * 60);
}
const mmss = (s: number) => `${s >= 3600 ? `${Math.floor(s / 3600)}:` : ""}${String(Math.floor((s % 3600) / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;

/** A request from the shell, applied once: go to a date, or show the last N sessions / days, the year so far, or all. */
export interface Nav { n: number; kind: "goto" | "range"; t?: number; sessions?: number; days?: number; ytd?: boolean; all?: boolean }

function rangeStart(nav: Nav, cs: ChartCandle[]): number {
  const last = cs[cs.length - 1].t;
  if (nav.kind === "goto" && nav.t !== undefined) return nav.t;
  if (nav.all) return -Infinity;
  if (nav.ytd) return Date.UTC(new Date(last * 1000).getUTCFullYear(), 0, 1) / 1000;
  if (nav.sessions) {
    const days = [...new Set(cs.map((c) => Math.floor(c.t / 86400)))];
    return days[Math.max(0, days.length - nav.sessions)] * 86400;
  }
  return last - (nav.days ?? 30) * 86400;
}

export interface WorkspaceProps {
  symbol: string; tf: ChartTf; onHandle?: (h: ChartHandle | null) => void;
  type: ChartType; adj?: boolean; scale?: ScaleState; settings?: ChartSettings;
  onScaleChange?: (patch: Partial<ScaleState>) => void; onScaleMenu?: (x: number, y: number) => void;
  replayT?: number | null;                                       // replay: only candles starting at or before this time
  onCandles?: (c: ChartCandle[]) => void;                        // every loaded candle (replay steps through them)
  onUserHover?: (t: number | null) => void;                      // crosshair sync
  onMeta?: (m: CandlesResponse | null) => void;
  nav?: Nav | null;
  legendExtra?: (t: number | null) => React.ReactNode;           // the cell's own legend rows, for the hovered candle
  compact?: boolean;
  typeOpts?: TypeOpts; onTypeOpts?: (o: TypeOpts) => void;     // W2: box, reversal, lines, sessions
  // Daylight: the open/high/low/close line goes into ohlcEl above the chart, the screener chips lead the legend, the
  // status moves to the page's top bar and the volume pane loses its axis labels
  daylight?: boolean; ohlcEl?: HTMLElement | null; legendTop?: ReactNode;
}

export function ChartWorkspace({ symbol, tf, onHandle, type, adj = false, scale, settings, onScaleChange, onScaleMenu, replayT = null,
                                 onCandles, onUserHover, onMeta, nav, legendExtra, compact, typeOpts = {}, onTypeOpts, daylight = false, ohlcEl, legendTop }: WorkspaceProps) {
  const colors = useChartColors();
  const [meta, setMeta] = useState<CandlesResponse | null>(null);
  const [cands, setCands] = useState<ChartCandle[]>([]);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hover, setHover] = useState<ChartCandle | null>(null);
  const index = isIndex(symbol);
  const loadingMore = useRef(false);
  const candsRef = useRef<ChartCandle[]>([]);
  candsRef.current = cands;
  const moreRef = useRef(hasMore);
  moreRef.current = hasMore;
  const reqId = useRef(0);
  const handleRef = useRef<ChartHandle | null>(null);
  const [loadedKey, setLoadedKey] = useState("");      // the symbol|tf|adj the shown candles belong to (resets the view once)

  useEffect(() => {
    const id = ++reqId.current;
    setLoading(true); setError(null);
    setCands([]); setHasMore(false);                   // never draw the previous symbol's or timeframe's candles under the new key
    getCandles(symbol, tf, { limit: 1500, adj })
      .then((r) => { if (id !== reqId.current) return; setMeta(r); setCands(r.candles); setHasMore(r.has_more); setLoadedKey(`${symbol}|${tf}|${adj}`); })
      .catch((e: Error) => { if (id === reqId.current) { setError(e.message); setCands([]); setMeta(null); } })
      .finally(() => { if (id === reqId.current) setLoading(false); });
  }, [symbol, tf, adj]);
  useEffect(() => { onMeta?.(meta); }, [meta]);   // eslint-disable-line react-hooks/exhaustive-deps

  // Live: while NSE is open and the backend's live feed runs, re-read the last candle every minute (the feed writes the
  // forming 5-minute bar and today's provisional daily row; the chart stores nothing).
  const live = meta?.live;
  const liveOn = !!(live?.running && live?.market_open);
  useEffect(() => {
    if (!liveOn) return;
    const id = reqId.current;
    const timer = window.setInterval(() => {
      const lastT = candsRef.current[candsRef.current.length - 1]?.t;
      if (lastT === undefined) return;
      getCandles(symbol, tf, { since: lastT, adj })
        .then((r) => { if (id !== reqId.current) return; setCands((cur) => mergeSince(cur, r.candles)); setMeta((m) => (m ? { ...m, live: r.live } : m)); })
        .catch(() => {});
    }, LIVE_POLL_MS);
    return () => window.clearInterval(timer);
  }, [liveOn, symbol, tf, adj]);

  const older = useCallback(async (): Promise<boolean> => {
    if (!moreRef.current || loadingMore.current || !candsRef.current.length) return false;
    loadingMore.current = true;
    const id = reqId.current;
    try {
      const r = await getCandles(symbol, tf, { limit: 1500, to: candsRef.current[0].t, adj });
      if (id !== reqId.current) return false;
      const merged = [...r.candles.filter((c) => c.t < (candsRef.current[0]?.t ?? Infinity)), ...candsRef.current];
      candsRef.current = merged; moreRef.current = r.has_more;
      setCands(merged); setHasMore(r.has_more);
      return r.candles.length > 0;
    } catch { return false; } finally { loadingMore.current = false; }
  }, [symbol, tf, adj]);
  const loadMore = useCallback(() => { void older(); }, [older]);

  // go to a date / show a range: load older history until the date is covered, then move the view
  const navDone = useRef(0);
  useEffect(() => {
    if (!nav || nav.n === navDone.current || !cands.length || loadedKey !== `${symbol}|${tf}|${adj}`) return;
    navDone.current = nav.n;
    let off = false;
    (async () => {
      for (let i = 0; i < 20 && candsRef.current.length && candsRef.current[0].t > rangeStart(nav, candsRef.current) && moreRef.current; i++) {
        if (!(await older()) || off) break;
      }
      const h = handleRef.current, cs = candsRef.current;
      if (off || !h || !cs.length) return;
      const from = rangeStart(nav, cs);
      const k = Math.max(0, cs.findIndex((c) => c.t >= from));
      window.setTimeout(() => {
        if (nav.kind === "goto") h.chart.timeScale().setVisibleLogicalRange({ from: k - 60, to: k + 60 });
        else h.chart.timeScale().setVisibleLogicalRange({ from: k, to: cs.length + 3 });
      }, 50);
    })();
    return () => { off = true; };
  }, [nav, cands.length, loadedKey, symbol, tf, adj, older]);

  // countdown to the forming candle's close, on the last-price label
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!liveOn || settings?.scales?.countdown === false) return;
    const t = window.setInterval(() => setTick((x) => x + 1), 1000);
    return () => window.clearInterval(t);
  }, [liveOn, settings?.scales?.countdown]);
  const shortSym = index ? symbol.slice(4) : (meta?.symbol ?? symbol);
  const left = liveOn && replayT === null && settings?.scales?.countdown !== false ? secondsToClose(tf) : null;
  // Daylight shows the symbol on the last-price label only when the user turned it on (the axis menu); the countdown stays
  const title = daylight ? (left !== null ? mmss(left) : settings?.scales?.symbolLabel === true ? shortSym : "")
    : left !== null ? `${shortSym}  ${mmss(left)}` : shortSym;
  void tick;

  // W2: price-built types come from the server, rebuilt when a candle changes
  const built = isConstructed(type);
  const [made, setMade] = useState<ConstructResponse | null>(null);
  const [madeErr, setMadeErr] = useState<string | null>(null);
  const optsKey = JSON.stringify(typeOpts);
  const lastC = cands[cands.length - 1];
  useEffect(() => {
    if (!built) { setMade(null); return; }
    let off = false;
    setMadeErr(null);
    getConstruct(symbol, type, tf, adj, typeOpts).then((r) => { if (!off) setMade(r); }).catch((e: Error) => { if (!off) { setMade(null); setMadeErr(e.message); } });
    return () => { off = true; };
  }, [built, symbol, type, tf, adj, optsKey, cands.length, lastC?.c]);   // eslint-disable-line react-hooks/exhaustive-deps
  const builtItems = useMemo(() => (made && made.type === type ? (replayT === null ? made.items : made.items.filter((x) => x.t <= replayT)) : []), [made, type, replayT]);

  useEffect(() => { onCandles?.(cands); }, [cands, onCandles]);
  // replay: the candles up to the replay moment, the last one as the server builds it from 5-minute candles up to then
  // (a daily candle mid-session), so no candle shows what happened after the replay moment (W8)
  const [forming, setForming] = useState<ChartCandle | null>(null);
  useEffect(() => {
    setForming(null);
    if (replayT === null || built) return;
    let off = false;
    const timer = window.setTimeout(() => {
      getCandles(symbol, tf, { limit: 2, upto: replayT, adj }).then((r) => { if (!off) setForming(r.candles[r.candles.length - 1] ?? null); }).catch(() => {});
    }, 60);
    return () => { off = true; window.clearTimeout(timer); };
  }, [replayT, symbol, tf, adj, built]);
  // follow the replay: keep the replay candle in view as it steps, unless the user has moved the chart away
  useEffect(() => {
    if (replayT === null) return;
    // follow only while the latest candle is in view (as TradingView): once the user drags back in time, the chart stays
    // where they put it and the replay carries on off-screen
    const id = window.setTimeout(() => {
      try {
        const h = handleRef.current;
        if (!h) return;
        const r = h.chart.timeScale().getVisibleLogicalRange(), n = h.candles.length;
        if (r && r.to >= n - 2 && r.from <= n - 2) h.chart.timeScale().scrollToRealTime();
      } catch { /* chart rebuilding */ }
    }, 80);
    return () => window.clearTimeout(id);
  }, [replayT]);
  const timeCands = useMemo(() => {
    if (replayT === null) return cands;
    const cut = cands.filter((c) => c.t <= replayT);
    const k = cut.length - 1;
    return k >= 0 && forming && forming.t === cut[k].t ? [...cut.slice(0, k), forming] : cut;
  }, [cands, replayT, forming]);
  const shownCands = useMemo(() => (built ? asCandles(type, builtItems) : timeCands), [built, type, builtItems, timeCands]);
  const last = shownCands[shownCands.length - 1] ?? null;
  const shown = hover ?? last;
  const prev = shown ? shownCands[shownCands.findIndex((c) => c.t === shown.t) - 1] : undefined;
  const chg = shown && prev ? shown.c - prev.c : null;
  const chgPct = shown && prev ? ((shown.c - prev.c) / prev.c) * 100 : null;
  // Volume MA 20, as drawn on the volume pane
  const volMa = useMemo(() => { if (!shown) return null; const i = shownCands.findIndex((c) => c.t === shown.t); if (i < 19) return null;
    let sum = 0; for (let j = i - 19; j <= i; j++) sum += shownCands[j].v ?? 0; return sum / 20; }, [shown, shownCands]);
  const st = settings?.status ?? {};
  const up = (chg ?? 0) >= 0;
  const valColor = up ? "rgb(var(--tw-green-500))" : "rgb(var(--tw-red-500))";
  const status = replayT !== null ? { txt: `Replay · ${when(replayT, tf)}`, color: "var(--accent-gold-bright)" }
    : liveOn ? { txt: "Live · every minute", color: "rgb(var(--tw-green-500))" }
    : { txt: live?.market_open ? "Live feed off" : "Market closed", color: "var(--text-dim)" };
  const onReady = (h: ChartHandle | null) => { handleRef.current = h; onHandle?.(h); };

  return (
    <div className="flex flex-1 min-h-0 min-w-0 flex-col">
      <div className={`relative flex-1 min-h-0 min-w-0 ${daylight && !compact ? "" : compact ? "px-1 pb-1" : "px-2 pb-2"}`}>
        <ChartView candles={shownCands} resetKey={built ? `${loadedKey}|${type}|${made ? "y" : "n"}` : loadedKey} type={type} constructed={built ? builtItems : null} colors={colors} intraday={isIntraday(tf)} scale={scale} settings={settings}
                   title={title} watermark={shortSym} onScaleChange={onScaleChange} onScaleMenu={onScaleMenu}
                   onNeedMore={loadMore} onHover={setHover} onUserHover={onUserHover} onReady={onReady} quietVolume={daylight} />
        {daylight && shown && st.ohlc !== false && (() => {
          const row = (
            <>
              <span className="mut" title={`Where this candle came from: ${shown.src}${!shown.done ? " · forming" : ""}${shown.partial ? " · partial" : ""}`}>{dayLabel(shown.t, tf)}</span>
              <span><span className="mut">Open</span> {fmt(shown.o)}</span><span><span className="mut">High</span> {fmt(shown.h)}</span>
              <span><span className="mut">Low</span> {fmt(shown.l)}</span><span><span className="mut">Close</span> {fmt(shown.c)}</span>
              {st.volume !== false && shown.v !== null && <span><span className="mut">Volume</span> {fmtVol(shown.v)}</span>}
              {st.volume !== false && volMa !== null && <span><span className="mut">20-{tf === "1D" ? "day" : "bar"} average</span> {fmtVol(Math.round(volMa))}</span>}
            </>
          );
          return ohlcEl ? createPortal(row, ohlcEl) : <div className="dl-ohlc r absolute left-0 top-0 z-10 pointer-events-none" style={{ padding: "4px 12px", height: "auto" }}>{row}</div>;
        })()}
        <div className={`absolute z-10 text-xs pointer-events-none max-w-[70%] ${daylight ? "" : "left-3 top-1"}`} aria-label="Legend"
             style={{ color: "var(--text-secondary)", ...(daylight ? { left: 12, top: ohlcEl ? 6 : 28 } : {}) }}>
          {daylight && legendTop}
          {!daylight && <div className="flex flex-wrap items-baseline gap-x-2">
            <span className="text-sm font-semibold" style={{ color: "var(--text-primary)" }}>{meta?.name ?? shortSym}</span>
            <span>· {tf} · NSE{meta?.is_index ? " index" : ""}</span>
            <span style={{ color: status.color }} data-snap="skip">● {status.txt}</span>
            {adj && !index && <span style={{ color: "var(--accent-gold-bright)" }} title="Prices before each ex-date reduced by the dividend (NSE amounts)">ADJ · dividends</span>}
          </div>}
          {!daylight && shown && st.ohlc !== false && (
            <div className="flex flex-wrap gap-x-2 tabular-nums">
              <span>{when(shown.t, tf)}</span>
              <span>O <b style={{ color: valColor }}>{fmt(shown.o)}</b></span><span>H <b style={{ color: valColor }}>{fmt(shown.h)}</b></span>
              <span>L <b style={{ color: valColor }}>{fmt(shown.l)}</b></span><span>C <b style={{ color: valColor }}>{fmt(shown.c)}</b></span>
              {st.change !== false && chg !== null && chgPct !== null && <span style={{ color: valColor }}>{up ? "+" : ""}{fmt(chg)} ({up ? "+" : ""}{chgPct.toFixed(2)}%)</span>}
              {st.volume !== false && <span>Vol <b>{fmtVol(shown.v)}</b>{volMa !== null && <span style={{ color: "var(--text-dim)" }}> · MA 20 <b style={{ color: "var(--text-primary)" }}>{fmtVol(Math.round(volMa))}</b></span>}</span>}
              <span title="Where this candle came from" style={{ color: "var(--text-dim)" }} data-snap="skip">{shown.src}{!shown.done ? " · forming" : ""}{shown.partial ? " · partial" : ""}</span>
            </div>
          )}
          {built && (
            <div className="flex flex-wrap items-center gap-2 pointer-events-auto" aria-label="Chart type settings">
              <span style={{ color: "var(--accent-gold-bright)" }}>{CHART_TYPES.find((c) => c.id === type)?.label}</span>
              {made && Object.entries(made.params).filter(([k, v]) => v !== null && k !== "period_minutes").map(([k, v]) => (
                <span key={k}>{k === "atr14" ? "ATR 14" : k} {typeof v === "number" ? v.toLocaleString("en-IN", { maximumFractionDigits: 2 }) : v}</span>
              ))}
              {(OPTS_FOR[type] ?? []).map((k) => (
                <label key={k} className="flex items-center gap-1">set {OPT_LABEL[k]}
                  <input key={`${type}-${k}-${typeOpts[k] ?? ""}`} defaultValue={typeOpts[k] ?? ""} placeholder="auto" aria-label={`${type} ${k}`} className="w-16 px-1 rounded"
                         style={{ background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" }}
                         onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }}
                         onBlur={(e) => { const v = e.target.value.trim(); onTypeOpts?.({ ...typeOpts, [k]: v === "" ? undefined : Number(v) }); }} />
                </label>
              ))}
              <span style={{ color: "var(--text-dim)" }}>{made?.source ? `from ${made.source}` : ""}{made?.note ? ` · ${made.note}` : ""} · indicators and comparisons show on time-based types</span>
              {madeErr && <span style={{ color: "var(--accent-red)" }}>{madeErr}</span>}
            </div>
          )}
          {legendExtra?.(hover ? hover.t : null)}
          {loading && <div style={{ color: "var(--text-dim)" }}>Loading…</div>}
          {error && <div style={{ color: "var(--accent-red)" }}>{error}</div>}
          {meta?.fetched_intraday && !("error" in meta.fetched_intraday) && <div style={{ color: "var(--text-dim)" }}>Intraday history fetched from Yahoo just now; NSE recording continues from the next minute.</div>}
          {meta?.fetched_intraday && "error" in meta.fetched_intraday && <div style={{ color: "var(--accent-red)" }}>Could not fetch intraday history from Yahoo; NSE recording starts from the next minute of trading.</div>}
          {meta && index && isIntraday(tf) && <div style={{ color: "var(--accent-red)" }}>NSE publishes indices once a day: choose a daily or longer interval.</div>}
          {meta && !index && !meta.intraday && isIntraday(tf) && <div style={{ color: "var(--accent-red)" }}>No intraday candles for this stock.</div>}
        </div>
      </div>
    </div>
  );
}
