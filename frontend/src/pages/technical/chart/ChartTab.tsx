// Technical Screener → Chart. A layout of 1, 2 or 4 charts (layout/ChartCell.tsx), each with its own stock, timeframe,
// chart type, indicators and comparison. The working layout is kept in the browser; named layouts, indicator templates
// and drawings are saved per user. The active chart follows the Technical Screener's "open in chart" links.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { INTRADAY_TFS, isIndex, type CellState, type ChartCandle, type ChartTf, type IndicatorSpec, type LayoutState } from "./chartApi";
import { ChartCell, type CrosshairBus, type Side } from "./layout/ChartCell";
import { LayoutBar } from "./layout/LayoutBar";
import { loadPrefs, savePrefs, type PatternPrefs } from "./patterns/usePatterns";

const KEY = "chart_layout_v1";
const OLD_SPECS = "chart_indicators_v1";      // Phase 5's single-chart indicator list, carried into the first chart

function initial(symbol: string, tf: ChartTf): LayoutState {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) || "null") as LayoutState | null;
    if (saved && [1, 2, 4].includes(saved.grid) && saved.charts?.length === saved.grid) return saved;
  } catch { /* fall through */ }
  let specs: IndicatorSpec[] = [];
  try { specs = JSON.parse(localStorage.getItem(OLD_SPECS) || "[]"); } catch { /* none */ }
  return { grid: 1, sync: { symbol: false, tf: false, crosshair: true }, active: 0, charts: [{ symbol, tf, type: "candles", specs, compare: null }] };
}

const fmtAt = (t: number, tf: ChartTf) => new Date(t * 1000).toISOString().slice(0, INTRADAY_TFS.includes(tf) ? 16 : 10).replace("T", " ");

export function ChartTab({ symbol, tf, onSymbol, onTf }: { symbol: string; tf: ChartTf; onSymbol: (s: string) => void; onTf: (tf: ChartTf) => void }) {
  const [layout, setLayout] = useState<LayoutState>(() => initial(symbol, tf));
  useEffect(() => { localStorage.setItem(KEY, JSON.stringify(layout)); }, [layout]);
  const [side, setSide] = useState<Side>("mtf");
  const [prefs, setPrefsState] = useState<PatternPrefs>(loadPrefs);
  const setPrefs = (p: PatternPrefs) => { setPrefsState(p); savePrefs(p); };
  const bus = useRef<CrosshairBus>(new Set()).current;
  const [barEl, setBarEl] = useState<HTMLDivElement | null>(null);
  const [subEl, setSubEl] = useState<HTMLDivElement | null>(null);
  const [sideEl, setSideEl] = useState<HTMLDivElement | null>(null);

  const active = layout.charts[layout.active] ?? layout.charts[0];

  // one chart's change; with sync on, the symbol or timeframe goes to every chart (indices stay daily)
  const change = useCallback((i: number, patch: Partial<CellState>) => {
    setLayout((l) => ({
      ...l,
      charts: l.charts.map((c, j) => {
        if (j === i) return { ...c, ...patch };
        const next = { ...c };
        if (patch.symbol && l.sync.symbol) next.symbol = patch.symbol;
        if (patch.tf && l.sync.tf && !(isIndex(next.symbol) && INTRADAY_TFS.includes(patch.tf))) next.tf = patch.tf;
        return next;
      }),
    }));
  }, []);

  // the Technical Screener's symbol and timeframe drive the active chart, and follow it. Both directions compare with
  // the last value synced, so only a real change crosses (comparing with each other swapped them back and forth for
  // ever when they differed on the first render, e.g. after a page reload).
  const synced = useRef({ symbol, tf });
  useEffect(() => {
    if (symbol === synced.current.symbol && tf === synced.current.tf) return;
    synced.current = { symbol, tf };
    if (active.symbol !== symbol || active.tf !== tf) change(layout.active, { symbol, tf });
  }, [symbol, tf]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (active.symbol === synced.current.symbol && active.tf === synced.current.tf) return;
    synced.current = { symbol: active.symbol, tf: active.tf };
    if (active.symbol !== symbol) onSymbol(active.symbol);
    if (active.tf !== tf) onTf(active.tf);
  }, [active.symbol, active.tf]);   // eslint-disable-line react-hooks/exhaustive-deps

  const setGrid = (g: 1 | 2 | 4) => setLayout((l) => {
    const charts = Array.from({ length: g }, (_, i) => l.charts[i] ?? { ...l.charts[l.active], specs: [...l.charts[l.active].specs] });
    return { ...l, grid: g, charts, active: Math.min(l.active, g - 1) };
  });
  const setSync = (k: keyof LayoutState["sync"], v: boolean) => setLayout((l) => {
    const sync = { ...l.sync, [k]: v };
    const src = l.charts[l.active];
    const charts = l.charts.map((c) => ({ ...c, ...(k === "symbol" && v ? { symbol: src.symbol } : {}),
      ...(k === "tf" && v && !(isIndex(c.symbol) && INTRADAY_TFS.includes(src.tf)) ? { tf: src.tf } : {}) }));
    return { ...l, sync, charts };
  });

  // ── replay of the active chart: step through its loaded candles; nothing after the replay point is drawn or read ──
  const [replayT, setReplayT] = useState<number | null>(null);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(2);
  const [picking, setPicking] = useState(false);
  const [cands, setCands] = useState<ChartCandle[]>([]);
  const onCandles = useCallback((c: ChartCandle[]) => setCands(c), []);
  const idx = useMemo(() => (replayT === null ? -1 : cands.findIndex((c) => c.t === replayT)), [cands, replayT]);
  const step = useCallback((n: number) => setReplayT((t) => {
    if (t === null || !cands.length) return t;
    let k = cands.findIndex((c) => c.t >= t);
    if (k < 0) k = cands.length - 1;
    return cands[Math.max(0, Math.min(cands.length - 1, k + n))].t;
  }), [cands]);
  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(() => step(1), 1000 / speed);
    return () => window.clearInterval(timer);
  }, [playing, speed, step]);
  useEffect(() => { if (playing && idx === cands.length - 1) setPlaying(false); }, [playing, idx, cands.length]);
  useEffect(() => { setPlaying(false); setPicking(false); setReplayT(null); }, [layout.active]);
  const onPick = useCallback((t: number) => { setReplayT(t); setPicking(false); }, []);
  const replay = {
    on: replayT !== null, playing, speed, picking,
    at: replayT !== null ? `${fmtAt(replayT, active.tf)} · ${cands.length - 1 - idx} candles ahead` : null,
    atEnd: idx >= cands.length - 1, atStart: idx <= 0,
    start: () => { if (cands.length > 1) setReplayT(cands[Math.max(0, cands.length - 101)].t); },   // 100 candles back; Pick start to choose
    stop: () => { setReplayT(null); setPlaying(false); setPicking(false); },
    step: (n: number) => { setPlaying(false); step(n); },
    toggle: () => setPlaying((p) => !p),
    setSpeed, pick: () => setPicking((p) => !p),
  };

  const cols = layout.grid === 1 ? "grid-cols-1" : "grid-cols-2";
  const rows = layout.grid === 4 ? "grid-rows-2" : "grid-rows-1";
  return (
    <div className="flex flex-1 min-h-0 flex-col">
      <div className="flex flex-wrap items-center gap-2 px-6 py-2 shrink-0" style={{ borderBottom: "1px solid var(--border-subtle)" }}>
        <LayoutBar layout={layout} setGrid={setGrid} setSync={setSync} onLoad={(l) => { replay.stop(); setLayout(l); }} replay={replay} />
        <span className="mx-1 h-5" style={{ borderLeft: "1px solid var(--border-subtle)" }} />
        <div ref={setBarEl} className="flex flex-wrap items-center gap-2" aria-label="Active chart controls" />
      </div>
      <div ref={setSubEl} className="flex flex-wrap items-center gap-2 px-6 py-2 shrink-0" style={{ borderBottom: "1px solid var(--border-subtle)" }} />
      <div className="flex flex-1 min-h-0">
        <div className={`grid flex-1 min-h-0 min-w-0 ${cols} ${rows}`}>
          {layout.charts.map((cell, i) => (
            <ChartCell key={i} index={i} cell={cell} active={i === layout.active} grid={layout.grid}
                       onActivate={() => setLayout((l) => ({ ...l, active: i }))} onChange={(p) => change(i, p)}
                       side={side} setSide={setSide} prefs={prefs} setPrefs={setPrefs} barEl={barEl} subEl={subEl} sideEl={sideEl}
                       replayT={replayT} onCandles={onCandles} picking={picking} onPick={onPick}
                       bus={bus} syncCrosshair={layout.grid > 1 && layout.sync.crosshair} />
          ))}
        </div>
        <div ref={setSideEl} className="flex min-h-0 flex-col [&>aside]:min-h-0 [&>aside]:flex-1" />
      </div>
    </div>
  );
}
