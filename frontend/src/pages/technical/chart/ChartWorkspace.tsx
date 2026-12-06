// The chart workspace (Technical Screener → Chart). Candles come from the stored tables through
// /api/technical/chart; every candle says where it came from (NSE recorded, Yahoo, NSE live).
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../../../api";
import type { Stock } from "../../../types";
import { findStocks } from "../../../app/stockSearch";
import { CHART_TIMEFRAMES, INTRADAY_TFS, LIVE_POLL_MS, getCandles, getIndices, isIndex, mergeSince, type CandlesResponse, type ChartCandle, type ChartTf, type IndexInfo } from "./chartApi";
import { ChartView, type ChartHandle } from "./engine/ChartView";
import { useChartColors } from "./engine/colors";
import { CHART_TYPES, type ChartType } from "./engine/transforms";

let stockCache: Stock[] | null = null;

const fmt = (x: number | null | undefined, d = 2) => (x === null || x === undefined ? "—" : x.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));
const fmtVol = (v: number | null) => (v === null ? "unknown" : v >= 1e7 ? `${(v / 1e7).toFixed(2)} Cr` : v >= 1e5 ? `${(v / 1e5).toFixed(2)} L` : v.toLocaleString("en-IN"));

function when(t: number, tf: ChartTf): string {
  const d = new Date(t * 1000);     // IST wall-clock time sent as UTC
  const day = d.toLocaleDateString("en-IN", { timeZone: "UTC", day: "2-digit", month: "short", year: "numeric" });
  return INTRADAY_TFS.includes(tf) ? `${day} ${d.toLocaleTimeString("en-IN", { timeZone: "UTC", hour: "2-digit", minute: "2-digit", hour12: false })}` : day;
}

export interface WorkspaceProps {
  symbol: string; tf: ChartTf; onSymbol: (s: string) => void; onTf: (tf: ChartTf) => void; onHandle?: (h: ChartHandle | null) => void;
  toolbarExtra?: React.ReactNode; subToolbar?: React.ReactNode; sidePanel?: React.ReactNode;
  type?: ChartType; onType?: (t: ChartType) => void;            // controlled chart type (a saved layout restores it)
  replayT?: number | null;                                       // replay: only candles starting at or before this time
  onCandles?: (c: ChartCandle[]) => void;                        // every loaded candle (replay steps through them)
  onUserHover?: (t: number | null) => void;                      // crosshair sync
  compact?: boolean;                                             // a cell of a 2- or 4-chart layout
}

export function ChartWorkspace({ symbol, tf, onSymbol, onTf, onHandle, toolbarExtra, subToolbar, sidePanel, type: typeProp, onType, replayT = null, onCandles, onUserHover, compact }: WorkspaceProps) {
  const colors = useChartColors();
  const [typeState, setTypeState] = useState<ChartType>("candles");
  const type = typeProp ?? typeState;
  const setType = (t: ChartType) => { setTypeState(t); onType?.(t); };
  const [meta, setMeta] = useState<CandlesResponse | null>(null);
  const [cands, setCands] = useState<ChartCandle[]>([]);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hover, setHover] = useState<ChartCandle | null>(null);
  const [stocks, setStocks] = useState<Stock[]>(stockCache ?? []);
  const [query, setQuery] = useState("");
  const [indices, setIndices] = useState<IndexInfo[]>([]);
  useEffect(() => { getIndices().then((r) => setIndices(r.indices)).catch(() => {}); }, []);
  const index = isIndex(symbol);
  const loadingMore = useRef(false);
  const candsRef = useRef<ChartCandle[]>([]);
  candsRef.current = cands;
  const reqId = useRef(0);
  const [loadedKey, setLoadedKey] = useState("");      // the symbol|tf the shown candles belong to (resets the view once)

  useEffect(() => {
    if (stockCache) return;
    api.getStocks(undefined, 5000).then(({ stocks: s }) => { stockCache = s; setStocks(s); }).catch(() => {});
  }, []);

  useEffect(() => {
    const id = ++reqId.current;
    setLoading(true); setError(null);
    setCands([]); setHasMore(false);                   // never draw the previous symbol's or timeframe's candles under the new key
    getCandles(symbol, tf, { limit: 1500 })
      .then((r) => { if (id !== reqId.current) return; setMeta(r); setCands(r.candles); setHasMore(r.has_more); setLoadedKey(`${symbol}|${tf}`); })
      .catch((e: Error) => { if (id === reqId.current) { setError(e.message); setCands([]); setMeta(null); } })
      .finally(() => { if (id === reqId.current) setLoading(false); });
  }, [symbol, tf]);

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
      getCandles(symbol, tf, { since: lastT })
        .then((r) => { if (id !== reqId.current) return; setCands((cur) => mergeSince(cur, r.candles)); setMeta((m) => (m ? { ...m, live: r.live } : m)); })
        .catch(() => {});
    }, LIVE_POLL_MS);
    return () => window.clearInterval(timer);
  }, [liveOn, symbol, tf]);

  const loadMore = useCallback(() => {
    if (!hasMore || loadingMore.current || !cands.length) return;
    loadingMore.current = true;
    const id = reqId.current;
    getCandles(symbol, tf, { limit: 1500, to: cands[0].t })
      .then((r) => { if (id !== reqId.current) return; setCands((cur) => [...r.candles.filter((c) => c.t < (cur[0]?.t ?? Infinity)), ...cur]); setHasMore(r.has_more); })
      .catch(() => {})
      .finally(() => { loadingMore.current = false; });
  }, [hasMore, cands, symbol, tf]);

  useEffect(() => { onCandles?.(cands); }, [cands, onCandles]);
  const shownCands = useMemo(() => (replayT === null ? cands : cands.filter((c) => c.t <= replayT)), [cands, replayT]);
  const matches = useMemo(() => (query ? findStocks(stocks, query, 8) : []), [stocks, query]);
  const idxMatches = useMemo(() => (query.length >= 2 ? indices.filter((i) => i.name.toLowerCase().includes(query.toLowerCase())).slice(0, 6) : []), [indices, query]);
  const last = shownCands[shownCands.length - 1] ?? null;
  const shown = hover ?? last;
  const prev = shown ? shownCands[shownCands.findIndex((c) => c.t === shown.t) - 1] : undefined;
  const chg = shown && prev ? ((shown.c - prev.c) / prev.c) * 100 : null;
  const srcSummary = meta ? Object.entries(meta.sources).map(([k, n]) => `${k} ${n}`).join(" · ") : "";

  return (
    <div className="flex flex-1 min-h-0 min-w-0 flex-col">
      <div className={`flex flex-wrap items-center gap-2 shrink-0 ${compact ? "px-2 py-1.5" : "px-6 py-3"}`} style={{ borderBottom: "1px solid var(--border-subtle)" }}>
        <div className="relative">
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder={`${index ? symbol.slice(4) : symbol} — search a stock or index`} aria-label="Search a stock"
                 onKeyDown={(e) => { if (e.key !== "Enter") return; const pick = matches[0]?.symbol ?? idxMatches[0]?.symbol; if (pick) { onSymbol(pick); setQuery(""); } }}
                 className={`px-3 py-1.5 rounded text-sm ${compact ? "w-36" : "w-56"}`} style={{ background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" }} />
          {(matches.length > 0 || idxMatches.length > 0) && (
            <div className="absolute z-30 mt-1 w-80 rounded shadow-lg overflow-hidden" style={{ background: "var(--bg-card)", border: "1px solid var(--border-subtle)" }}>
              {matches.map((s) => (
                <button key={s.id} className="w-full text-left px-3 py-1.5 text-sm hover:opacity-80" style={{ color: "var(--text-secondary)" }}
                        onClick={() => { onSymbol(s.symbol); setQuery(""); }}>
                  <span className="font-semibold" style={{ color: "var(--text-primary)" }}>{s.symbol}</span> · {s.company_name}
                </button>
              ))}
              {idxMatches.map((i) => (
                <button key={i.symbol} className="w-full text-left px-3 py-1.5 text-sm hover:opacity-80" style={{ color: "var(--text-secondary)" }}
                        onClick={() => { onSymbol(i.symbol); setQuery(""); }}>
                  <span className="font-semibold" style={{ color: "var(--text-primary)" }}>{i.name}</span> · NSE index{i.ohlc ? "" : " (close only)"}
                </button>
              ))}
            </div>
          )}
        </div>
        {compact ? (
          <select value={tf} onChange={(e) => onTf(e.target.value as ChartTf)} aria-label="Timeframe" className="px-2 py-1 rounded text-sm"
                  style={{ background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" }}>
            {CHART_TIMEFRAMES.map((x) => <option key={x} value={x} disabled={index && INTRADAY_TFS.includes(x)}>{x}</option>)}
          </select>
        ) : <div className="flex flex-wrap gap-1" role="group" aria-label="Timeframe">
          {CHART_TIMEFRAMES.map((x) => <button key={x} className="stage-pill" aria-pressed={x === tf} onClick={() => onTf(x)}
                                                disabled={index && INTRADAY_TFS.includes(x)} title={index && INTRADAY_TFS.includes(x) ? "NSE publishes indices once a day: no intraday candles" : undefined}>{x}</button>)}
        </div>}
        <select value={type} onChange={(e) => setType(e.target.value as ChartType)} aria-label="Chart type" className="px-2 py-1.5 rounded text-sm"
                style={{ background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" }}>
          {CHART_TYPES.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}
        </select>
        {toolbarExtra}
      </div>

      {subToolbar && <div className="flex flex-wrap items-center gap-2 px-6 py-2 shrink-0" style={{ borderBottom: "1px solid var(--border-subtle)" }}>{subToolbar}</div>}
      <div className={`flex flex-wrap items-baseline gap-x-4 gap-y-1 text-xs shrink-0 ${compact ? "px-2 py-1" : "px-6 py-2"}`} style={{ color: "var(--text-secondary)" }}>
        <span className="text-sm font-semibold" style={{ color: "var(--text-primary)" }}>{meta?.name ?? symbol}</span>
        <span>{meta?.symbol} · {tf}</span>
        {shown && <>
          <span>{when(shown.t, tf)}</span>
          <span>O {fmt(shown.o)} H {fmt(shown.h)} L {fmt(shown.l)} C {fmt(shown.c)}</span>
          {chg !== null && <span style={{ color: chg >= 0 ? "rgb(var(--tw-green-500))" : "rgb(var(--tw-red-500))" }}>{chg >= 0 ? "+" : ""}{chg.toFixed(2)}%</span>}
          <span>Vol {fmtVol(shown.v)}</span>
          <span title="Where this candle came from">{shown.src}{!shown.done ? " · forming" : ""}{shown.partial ? " · partial" : ""}</span>
        </>}
        {replayT !== null && <span style={{ color: "var(--accent-gold-bright)" }}>● Replay · {when(replayT, tf)}</span>}
        {meta && replayT === null && <span title={live?.updated_at ? `Live feed last read ${live.updated_at}` : "NSE live feed"}
                       style={{ color: liveOn ? "rgb(var(--tw-green-500))" : "var(--text-dim)" }}>
          ● {liveOn ? "Live · updates every minute" : live?.market_open ? "Live feed off" : "Market closed"}</span>}
        <span className="ml-auto" style={{ color: "var(--text-dim)" }} title="Candles in view by source">{srcSummary}{meta ? (meta.is_index ? " · as published by NSE" : " · split/bonus adjusted") : ""}</span>
      </div>

      {meta?.fetched_intraday && !("error" in meta.fetched_intraday) && <p className="px-6 pb-1 text-xs" style={{ color: "var(--text-dim)" }}>Intraday history fetched from Yahoo just now; NSE recording continues from the next minute.</p>}
      {meta?.fetched_intraday && "error" in meta.fetched_intraday && <p className="px-6 pb-1 text-xs" style={{ color: "var(--accent-red)" }}>Could not fetch intraday history from Yahoo; NSE recording starts from the next minute of trading.</p>}
      {meta && index && INTRADAY_TFS.includes(tf) && <p className="px-6 pb-1 text-xs" style={{ color: "var(--accent-red)" }}>NSE publishes indices once a day: choose 1D, 1W or 1M.</p>}
      {meta && !index && !meta.intraday && INTRADAY_TFS.includes(tf) && <p className="px-6 pb-1 text-xs" style={{ color: "var(--accent-red)" }}>No intraday candles for this stock.</p>}
      {error && <p className="px-6 py-2 text-sm" style={{ color: "var(--accent-red)" }}>{error}</p>}

      <div className="flex flex-1 min-h-0 min-w-0">
        <div className={`relative flex-1 min-h-0 min-w-0 ${compact ? "px-1 pb-1" : "px-2 pb-2"}`}>
          {loading && <div className="absolute top-2 left-6 z-10 text-xs" style={{ color: "var(--text-dim)" }}>Loading…</div>}
          <ChartView candles={shownCands} resetKey={loadedKey} type={type} colors={colors} intraday={INTRADAY_TFS.includes(tf)}
                     onNeedMore={loadMore} onHover={setHover} onUserHover={onUserHover} onReady={onHandle} />
        </div>
        {sidePanel}
      </div>
    </div>
  );
}
