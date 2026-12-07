// Technical Screener → Chart. The W1 shell: a top bar (symbol, compare, interval, chart type, indicators, layout and
// replay, undo/redo, quick search, settings, full screen, screenshot), the drawing rail on the left, a layout of 1, 2 or
// 4 charts (layout/ChartCell.tsx), side panels on the right with their icon strip, and the bottom bar (ranges, go to
// date, IST clock, ADJ, % / log / auto). The working layout is kept in the browser; named layouts, settings, indicator
// templates and drawings are saved per user. The active chart follows the Technical Screener's "open in chart" links.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { DEFAULT_SCALE, getChartSettings, isIndex, isIntraday, normalizeTf, saveChartSettings, tfLabel, type CellState, type ChartCandle,
  type ChartSettings, type ChartTf, type IndicatorSpec, type LayoutState, type ScaleState, getCandles } from "./chartApi";
import type { Nav } from "./ChartWorkspace";
import { CHART_TYPES } from "./engine/transforms";
import { ChartCell, type Cmd, type CmdBus, type CrosshairBus, type Side } from "./layout/ChartCell";
import { LayoutBar } from "./layout/LayoutBar";
import { loadPrefs, savePrefs, type PatternPrefs } from "./patterns/usePatterns";
import { BottomBar, RightStrip, type SideId, RANGES } from "./shell/Bars";
import { QuickSearch, SettingsDialog, type Command } from "./shell/Dialogs";
import { Icon } from "./shell/icons";
import { LeftRail, RAIL_TOOLS } from "./shell/LeftRail";
import { FilingsScreen, NewsScreen, SeasonalsScreen, TechnicalsScreen } from "./screens/StockScreens";
import { BondsScreen, CommunityScreen, EtfsScreen, OptionsScreen, VolatilityScreen } from "./screens/MarketScreens";
import { FinancialsScreen, ForecastScreen } from "./screens/FundamentalScreens";

/** The stock's screens beside its chart (W11; W12 and W13 add more). */
export const SCREENS: { id: string; label: string }[] = [
  { id: "chart", label: "Chart" }, { id: "technicals", label: "Technicals" }, { id: "seasonals", label: "Seasonals" }, { id: "news", label: "News" }, { id: "filings", label: "Filings" },
  { id: "options", label: "Options" }, { id: "volatility", label: "Volatility" }, { id: "bonds", label: "Bonds" }, { id: "etfs", label: "ETFs" }, { id: "community", label: "Community" },
  { id: "financials", label: "Financials" }, { id: "forecast", label: "Forecast" },
];
import { DEFAULT_PREFS, type DrawPrefs } from "./drawings/useDrawings";
import { ChartTypeMenu, IntervalMenu, ScaleMenu } from "./shell/Menus";
import { SymbolSearch } from "./shell/SymbolSearch";
import type { DrawKind } from "./drawings/DrawingsPrimitive";

const KEY = "chart_layout_v1";
const OLD_SPECS = "chart_indicators_v1";      // Phase 5's single-chart indicator list, carried into the first chart
const SETTINGS_KEY = "chart_settings_v1";

function initial(symbol: string, tf: ChartTf): LayoutState {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) || "null") as LayoutState | null;
    if (saved && [1, 2, 4].includes(saved.grid) && saved.charts?.length === saved.grid) return normalizeLayout(saved);
  } catch { /* fall through */ }
  let specs: IndicatorSpec[] = [];
  try { specs = JSON.parse(localStorage.getItem(OLD_SPECS) || "[]"); } catch { /* none */ }
  return { grid: 1, sync: { symbol: false, tf: false, crosshair: true }, active: 0, charts: [{ symbol, tf, type: "candles", specs, compare: null }] };
}
/** Layouts saved before the m/M notation ("15M" minutes, "3MO" months) read in the new notation. */
export const normalizeLayout = (l: LayoutState): LayoutState => ({ ...l, charts: l.charts.map((c) => ({ ...c, tf: normalizeTf(c.tf) })) });
const loadSettings = (): ChartSettings => { try { return JSON.parse(localStorage.getItem(SETTINGS_KEY) || "{}"); } catch { return {}; } };
const fmtAt = (t: number, tf: ChartTf) => new Date(t * 1000).toISOString().slice(0, isIntraday(tf) ? 16 : 10).replace("T", " ");
const UNDOABLE: (keyof CellState)[] = ["specs", "compare", "overlays", "type", "adj"];
type LogEntry = { kind: "drawing"; cell: number } | { kind: "layout"; before: LayoutState; after: LayoutState };
const iconBtn = (on = false) => ({ color: on ? "var(--accent-gold-bright)" : "var(--text-secondary)", background: on ? "rgba(var(--accent-gold-rgb),0.15)" : undefined });

/** Alt shortcuts from the tool registry ("⌥T", "⌥⇧R"). */
const SHORTCUT_TOOLS = RAIL_TOOLS.filter((t) => t.key?.startsWith("⌥")).map((t) => ({ id: t.id, shift: t.key!.includes("⇧"), code: `Key${t.key!.slice(-1)}` }));

export function ChartTab({ symbol, tf: tfIn, onSymbol, onTf }: { symbol: string; tf: ChartTf; onSymbol: (s: string) => void; onTf: (tf: ChartTf) => void }) {
  const tf = normalizeTf(tfIn);          // screener pages send their own codes ("15M"): read in the chart's notation
  const [layout, setLayoutState] = useState<LayoutState>(() => initial(symbol, tf));
  const layoutRef = useRef(layout);
  layoutRef.current = layout;
  const setLayout = useCallback((l: LayoutState) => { layoutRef.current = l; setLayoutState(l); }, []);
  useEffect(() => { localStorage.setItem(KEY, JSON.stringify(layout)); }, [layout]);
  const [side, setSide] = useState<Side>("mtf");
  const [prefs, setPrefsState] = useState<PatternPrefs>(loadPrefs);
  const setPrefs = (p: PatternPrefs) => { setPrefsState(p); savePrefs(p); };
  const [settings, setSettingsState] = useState<ChartSettings>(loadSettings);
  useEffect(() => { getChartSettings().then((r) => { if (r.updated_at) { setSettingsState(r.settings); localStorage.setItem(SETTINGS_KEY, JSON.stringify(r.settings)); } }).catch(() => {}); }, []);
  const setSettings = (s: ChartSettings) => { setSettingsState(s); localStorage.setItem(SETTINGS_KEY, JSON.stringify(s)); saveChartSettings(s).catch(() => {}); };
  const bus = useRef<CrosshairBus>(new Set()).current;
  const cmd = useRef<CmdBus>(new Set()).current;
  const send = (c: Cmd & { cell?: number }) => cmd.forEach((fn) => fn(c));
  const [barEl, setBarEl] = useState<HTMLDivElement | null>(null);
  const [subEl, setSubEl] = useState<HTMLDivElement | null>(null);
  const [sideEl, setSideEl] = useState<HTMLDivElement | null>(null);
  const rootRef = useRef<HTMLDivElement>(null);
  const [nav, setNav] = useState<Nav | null>(null);
  const [scaleMenu, setScaleMenu] = useState<{ x: number; y: number } | null>(null);
  const [showSettings, setShowSettings] = useState(false);
  const [showQuick, setShowQuick] = useState(false);
  const [seed, setSeed] = useState<{ text: string; n: number } | undefined>(undefined);
  const [tool, setToolState] = useState<DrawKind | null>(null);
  const [screen, setScreen] = useState("chart");
  const [drawCount, setDrawCount] = useState(0);
  const [drawPrefs, setDrawPrefsState] = useState<DrawPrefs>(() => {
    try { return { ...DEFAULT_PREFS, ...JSON.parse(localStorage.getItem("chart_draw_prefs_v1") ?? "{}") }; } catch { return DEFAULT_PREFS; }
  });
  const setDrawPrefs = (p: DrawPrefs) => { setDrawPrefsState(p); localStorage.setItem("chart_draw_prefs_v1", JSON.stringify(p)); };

  const active = layout.charts[layout.active] ?? layout.charts[0];
  const scale = active.scale ?? DEFAULT_SCALE;

  // ── undo / redo: drawings (per chart) and indicator, comparison, type and ADJ changes share one log ──
  const log = useRef<LogEntry[]>([]);
  const redoLog = useRef<LogEntry[]>([]);
  const [logN, setLogN] = useState(0);
  const push = (e: LogEntry) => { log.current.push(e); if (log.current.length > 200) log.current.shift(); redoLog.current = []; setLogN((n) => n + 1); };
  const onAction = useCallback((cell: number) => push({ kind: "drawing", cell }), []);   // eslint-disable-line react-hooks/exhaustive-deps
  const undo = () => {
    const e = log.current.pop(); if (!e) return;
    redoLog.current.push(e);
    if (e.kind === "drawing") send({ type: "undo", cell: e.cell }); else setLayout(e.before);
    setLogN((n) => n + 1);
  };
  const redo = () => {
    const e = redoLog.current.pop(); if (!e) return;
    log.current.push(e);
    if (e.kind === "drawing") send({ type: "redo", cell: e.cell }); else setLayout(e.after);
    setLogN((n) => n + 1);
  };
  void logN;

  // one chart's change; with sync on, the symbol or timeframe goes to every chart (indices stay daily)
  const change = useCallback((i: number, patch: Partial<CellState>) => {
    const l = layoutRef.current;
    const next: LayoutState = {
      ...l,
      charts: l.charts.map((c, j) => {
        if (j === i) return { ...c, ...patch };
        const n = { ...c };
        if (patch.symbol && l.sync.symbol) n.symbol = patch.symbol;
        if (patch.tf && l.sync.tf && !(isIndex(n.symbol) && isIntraday(patch.tf))) n.tf = patch.tf;
        return n;
      }),
    };
    setLayout(next);
    if (UNDOABLE.some((k) => k in patch)) push({ kind: "layout", before: l, after: next });
  }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  const changeActive = (p: Partial<CellState>) => change(layoutRef.current.active, p);

  // the Technical Screener's symbol and timeframe drive the active chart, and follow it. Both directions compare with
  // the last value synced, so only a real change crosses.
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

  const setGrid = (g: 1 | 2 | 4) => {
    const l = layoutRef.current;
    const charts = Array.from({ length: g }, (_, i) => l.charts[i] ?? { ...l.charts[l.active], specs: [...l.charts[l.active].specs] });
    setLayout({ ...l, grid: g, charts, active: Math.min(l.active, g - 1) });
  };
  const setSync = (k: keyof LayoutState["sync"], v: boolean) => {
    const l = layoutRef.current, src = l.charts[l.active];
    const charts = l.charts.map((c) => ({ ...c, ...(k === "symbol" && v ? { symbol: src.symbol } : {}),
      ...(k === "tf" && v && !(isIndex(c.symbol) && isIntraday(src.tf)) ? { tf: src.tf } : {}) }));
    setLayout({ ...l, sync: { ...l.sync, [k]: v }, charts });
  };

  // ── replay (W8): every chart in the layout follows one replay moment. Steps go by the active chart's candles, or by a
  // finer interval (e.g. a daily chart stepped every 5 minutes); the forming candle and the indicators are then built
  // by the server only from data up to that moment. Nothing after it is drawn or read.
  const [replayT, setReplayT] = useState<number | null>(null);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(2);
  const [picking, setPicking] = useState(false);
  const [stepTf, setStepTf] = useState<string>("chart");
  const [stepTimes, setStepTimes] = useState<number[] | null>(null);
  const [cands, setCands] = useState<ChartCandle[]>([]);
  const onCandles = useCallback((c: ChartCandle[]) => setCands(c), []);
  useEffect(() => {
    setStepTimes(null);
    if (stepTf === "chart") return;
    getCandles(active.symbol, stepTf, { limit: 5000 }).then((r) => setStepTimes(r.candles.map((c) => c.t))).catch(() => setStepTimes(null));
  }, [stepTf, active.symbol]);   // eslint-disable-line react-hooks/exhaustive-deps
  const times = useMemo(() => (stepTimes && stepTimes.length ? stepTimes : cands.map((c) => c.t)), [stepTimes, cands]);
  const idx = useMemo(() => {
    if (replayT === null) return -1;
    let k = -1;
    for (let j = times.length - 1; j >= 0; j--) if (times[j] <= replayT) { k = j; break; }
    return k;
  }, [times, replayT]);
  const step = useCallback((n: number) => setReplayT((t) => {
    if (t === null || !times.length) return t;
    let k = -1;
    for (let j = times.length - 1; j >= 0; j--) if (times[j] <= t) { k = j; break; }
    return times[Math.max(0, Math.min(times.length - 1, k + n))];
  }), [times]);
  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(() => step(1), 1000 / speed);
    return () => window.clearInterval(timer);
  }, [playing, speed, step]);
  useEffect(() => { if (playing && idx === times.length - 1) setPlaying(false); }, [playing, idx, times.length]);
  useEffect(() => { setPlaying(false); setPicking(false); setReplayT(null); }, [layout.active]);
  const onPick = useCallback((t: number) => { setReplayT(t); setPicking(false); }, []);
  const replay = {
    on: replayT !== null, playing, speed, picking, stepTf, setStepTf,
    at: replayT !== null ? `${fmtAt(replayT, stepTf === "chart" || !stepTimes ? active.tf : stepTf)} · ${times.length - 1 - idx} steps ahead` : null,
    atEnd: idx >= times.length - 1, atStart: idx <= 0,
    stepNote: stepTf !== "chart" && stepTimes !== null && stepTimes.length ? `5-minute history starts ${fmtAt(stepTimes[0], "1D")}` : null,
    start: () => { if (times.length > 1) setReplayT(times[Math.max(0, times.length - 101)]); },   // 100 steps back; Pick start to choose
    stop: () => { setReplayT(null); setPlaying(false); setPicking(false); },
    realtime: () => { setPlaying(false); setReplayT(null); send({ type: "reset" }); },
    step: (n: number) => { setPlaying(false); step(n); },
    toggle: () => setPlaying((p) => !p),
    setSpeed, pick: () => setPicking((p) => !p),
  };

  // ── tools, navigation, screen ──
  const setTool = (k: DrawKind | null) => { setToolState(k); send({ type: "tool", kind: k }); };
  const navN = useRef(0);
  const goRange = (r: (typeof RANGES)[number]) => {
    const want = isIndex(active.symbol) ? r.indexTf : r.tf;
    if (want !== active.tf) changeActive({ tf: want });
    setNav({ n: ++navN.current, kind: "range", ...r.nav });
  };
  const goTo = (iso: string) => setNav({ n: ++navN.current, kind: "goto", t: Date.UTC(Number(iso.slice(0, 4)), Number(iso.slice(5, 7)) - 1, Number(iso.slice(8, 10))) / 1000 });
  const fullscreen = () => { if (document.fullscreenElement) void document.exitFullscreen(); else void rootRef.current?.requestFullscreen(); };
  const onScale = (p: Partial<ScaleState>) => changeActive({ scale: { ...scale, ...p } });
  const openIndicators = () => (document.querySelector("[data-indicators-button]") as HTMLButtonElement | null)?.click();

  // ── keyboard shortcuts ──
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (el && (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.tagName === "SELECT" || el.isContentEditable)) return;
      const mod = e.metaKey || e.ctrlKey;
      if (mod && e.code === "KeyZ") { e.preventDefault(); if (e.shiftKey) redo(); else undo(); return; }
      if (e.ctrlKey && e.code === "KeyY") { e.preventDefault(); redo(); return; }
      if (mod && e.code === "KeyK") { e.preventDefault(); setShowQuick(true); return; }
      if (e.altKey && !mod) {
        const hit = SHORTCUT_TOOLS.find((k) => k.code === e.code && k.shift === e.shiftKey);
        if (hit) { e.preventDefault(); setTool(hit.id); return; }
        if (e.code === "KeyR") { e.preventDefault(); send({ type: "reset" }); return; }
        if (e.code === "KeyS") { e.preventDefault(); send({ type: "screenshot" }); return; }
        if (e.code === "KeyA") { e.preventDefault(); send({ type: "alert" }); return; }
        return;
      }
      if (mod) return;
      if (e.key === "/") { e.preventDefault(); openIndicators(); return; }
      if (e.shiftKey && e.code === "KeyF") { e.preventDefault(); fullscreen(); return; }
      if (!e.shiftKey && /^[a-zA-Z0-9]$/.test(e.key)) { e.preventDefault(); setSeed((x) => ({ text: e.key.toUpperCase(), n: (x?.n ?? 0) + 1 })); }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  });

  const commands: Command[] = useMemo(() => [
    ...RAIL_TOOLS.map((t) => ({ id: `tool:${t.id}`, label: t.label, group: `Drawing · ${t.group}`, keys: t.key, run: () => setTool(t.id) })),
    ...["5m", "15m", "30m", "1H", "4H", "1D", "1W", "1M", "3M", "12M"].map((x) => ({ id: `tf:${x}`, label: tfLabel(x), group: "Interval", run: () => changeActive({ tf: x }) })),
    ...CHART_TYPES.map((c) => ({ id: `type:${c.id}`, label: c.label, group: "Chart type", run: () => changeActive({ type: c.id }) })),
    ...(["watchlist", "hotlists", "mtf", "sector", "patterns", "objects", "data", "tester", "alerts", "calendar", "news", "notifications", "ai", "details", "help"] as SideId[]).map((s) => ({ id: `side:${s}`,
      label: { watchlist: "Watchlist", hotlists: "Hotlists", mtf: "Timeframes", sector: "Sector and peers", patterns: "Patterns", objects: "Object tree", data: "Data window", tester: "Strategy tester",
               alerts: "Alerts manager", calendar: "Calendar", news: "News", notifications: "Notifications", ai: "AI range", details: "Details", help: "Keyboard shortcuts" }[s], group: "Panel", run: () => setSide(s) })),
    ...RANGES.map((r) => ({ id: `range:${r.id}`, label: `Show ${r.label}`, group: "Range", run: () => goRange(r) })),
    { id: "a:undo", label: "Undo", group: "Action", keys: "⌘Z", run: undo }, { id: "a:redo", label: "Redo", group: "Action", keys: "⌘⇧Z", run: redo },
    { id: "a:shot", label: "Screenshot", group: "Action", keys: "⌥S", run: () => send({ type: "screenshot" }) },
    { id: "a:reset", label: "Reset chart view", group: "Action", keys: "⌥R", run: () => send({ type: "reset" }) },
    { id: "a:full", label: "Full screen", group: "Action", keys: "⇧F", run: fullscreen },
    { id: "a:settings", label: "Chart settings", group: "Action", run: () => setShowSettings(true) },
    { id: "a:indicators", label: "Indicators", group: "Action", keys: "/", run: openIndicators },
    { id: "a:adj", label: active.adj ? "Turn dividend adjustment off" : "Adjust for dividends (ADJ)", group: "Action", run: () => changeActive({ adj: !active.adj }) },
    { id: "a:log", label: "Logarithmic scale", group: "Scale", run: () => onScale({ mode: 1 }) }, { id: "a:pct", label: "Percent scale", group: "Scale", run: () => onScale({ mode: 2 }) },
    { id: "a:idx", label: "Indexed to 100", group: "Scale", run: () => onScale({ mode: 3 }) }, { id: "a:reg", label: "Regular scale", group: "Scale", run: () => onScale({ mode: 0 }) },
    { id: "a:inv", label: "Invert scale", group: "Scale", run: () => onScale({ invert: !scale.invert }) },
    ...([1, 2, 4] as const).map((g) => ({ id: `grid:${g}`, label: `${g} chart${g > 1 ? "s" : ""}`, group: "Layout", run: () => setGrid(g) })),
    ...SCREENS.map((x) => ({ id: `screen:${x.id}`, label: `Open ${x.label}`, group: "Screen", run: () => setScreen(x.id) })),
    { id: "a:alert", label: "Create alert", group: "Action", keys: "⌥A", run: () => send({ type: "alert" }) },
    { id: "a:replay", label: replay.on ? "Exit replay" : "Replay", group: "Action", run: replay.on ? replay.stop : replay.start },
  ], [active, scale, replay.on]);   // eslint-disable-line react-hooks/exhaustive-deps

  const cols = layout.grid === 1 ? "grid-cols-1" : "grid-cols-2";
  const rows = layout.grid === 4 ? "grid-rows-2" : "grid-rows-1";
  const isIdx = isIndex(active.symbol);
  return (
    <div ref={rootRef} className="flex flex-1 min-h-0 flex-col" style={{ background: "var(--bg-base)" }}>
      {/* top bar */}
      <div className="flex flex-wrap items-center gap-2 px-3 py-1.5 shrink-0" style={{ borderBottom: "1px solid var(--border-subtle)" }} role="toolbar" aria-label="Chart top bar">
        <SymbolSearch value={active.symbol} seed={seed} onPick={(s) => changeActive({ symbol: s })} placeholder={(isIdx ? active.symbol.slice(4) : active.symbol)} className="w-40" />
        <IntervalMenu tf={active.tf} onTf={(x) => changeActive({ tf: x })} indexOnly={isIdx} />
        <ChartTypeMenu type={active.type} onType={(x) => changeActive({ type: x })} />
        <span className="h-5" style={{ borderLeft: "1px solid var(--border-subtle)" }} />
        <div ref={setBarEl} className="flex flex-wrap items-center gap-2" aria-label="Active chart controls" />
        <button className="stage-pill flex items-center gap-1" onClick={() => send({ type: "alert" })} title="Create an alert on this chart" aria-label="Alert"><Icon.alert />Alert</button>
        <span className="h-5" style={{ borderLeft: "1px solid var(--border-subtle)" }} />
        <LayoutBar layout={layout} setGrid={setGrid} setSync={setSync} onLoad={(l) => { replay.stop(); setLayout(normalizeLayout(l)); }} replay={replay} />
        <span className="ml-auto flex items-center gap-1">
          <button className="p-1.5 rounded" style={iconBtn()} onClick={undo} disabled={!log.current.length} title="Undo (⌘Z)" aria-label="Undo"><Icon.undo /></button>
          <button className="p-1.5 rounded" style={iconBtn()} onClick={redo} disabled={!redoLog.current.length} title="Redo (⌘⇧Z)" aria-label="Redo"><Icon.redo /></button>
          <button className="p-1.5 rounded" style={iconBtn(showQuick)} onClick={() => setShowQuick(true)} title="Quick search (⌘K)" aria-label="Quick search"><Icon.search /></button>
          <button className="p-1.5 rounded" style={iconBtn(showSettings)} onClick={() => setShowSettings(true)} title="Chart settings" aria-label="Chart settings"><Icon.settings /></button>
          <button className="p-1.5 rounded" style={iconBtn()} onClick={fullscreen} title="Full screen (⇧F)" aria-label="Full screen"><Icon.full /></button>
          <button className="p-1.5 rounded" style={iconBtn()} onClick={() => send({ type: "screenshot" })} title="Screenshot (⌥S)" aria-label="Screenshot"><Icon.camera /></button>
        </span>
      </div>
      {/* a fixed-height row for the drawing hint and the selected drawing's settings: it never appears or collapses, so the
          chart below never jumps while drawing or selecting (a jump moved lines away from where they were clicked) */}
      <div ref={setSubEl} className="flex flex-nowrap items-center gap-2 px-3 h-9 shrink-0 overflow-x-auto overflow-y-hidden" style={{ borderBottom: "1px solid var(--border-subtle)" }} />
      {/* the stock's screens: the chart, or one of its other pages */}
      <div className="flex items-center gap-1 px-3 py-1 shrink-0 text-sm" role="tablist" aria-label="Stock screens" style={{ borderBottom: "1px solid var(--border-subtle)" }}>
        <span className="mr-2 font-medium">{active.symbol.replace(/^IDX:/, "")}</span>
        {SCREENS.map((x) => <button key={x.id} role="tab" aria-selected={screen === x.id} className="px-2 py-0.5 rounded"
                                    style={{ color: screen === x.id ? "var(--accent-gold-bright)" : "var(--text-secondary)", background: screen === x.id ? "rgba(var(--accent-gold-rgb),0.12)" : undefined }}
                                    onClick={() => setScreen(x.id)}>{x.label}</button>)}
      </div>
      {screen !== "chart" && (
        <div className="flex-1 min-h-0 overflow-auto" key={`${screen}|${active.symbol}`}>
          {screen === "technicals" && <TechnicalsScreen symbol={active.symbol} />}
          {screen === "seasonals" && <SeasonalsScreen symbol={active.symbol} />}
          {screen === "news" && <NewsScreen symbol={active.symbol} />}
          {screen === "filings" && <FilingsScreen symbol={active.symbol} />}
          {screen === "options" && <OptionsScreen symbol={active.symbol} />}
          {screen === "volatility" && <VolatilityScreen symbol={active.symbol} />}
          {screen === "bonds" && <BondsScreen symbol={active.symbol} />}
          {screen === "etfs" && <EtfsScreen symbol={active.symbol} />}
          {screen === "community" && <CommunityScreen symbol={active.symbol} />}
          {screen === "financials" && <FinancialsScreen symbol={active.symbol} />}
          {screen === "forecast" && <ForecastScreen symbol={active.symbol} />}
        </div>
      )}
      {/* rail · charts · side panel · icon strip (kept mounted while another screen shows) */}
      <div className="flex flex-1 min-h-0" style={screen !== "chart" ? { display: "none" } : undefined}>
        <LeftRail tool={tool} setTool={setTool} prefs={drawPrefs} setPrefs={setDrawPrefs} count={drawCount}
                  onRemove={(what) => send({ type: "remove", what })} onZoomOut={() => send({ type: "zoomOut" })} />
        <div className={`grid flex-1 min-h-0 min-w-0 ${cols} ${rows}`}>
          {layout.charts.map((cell, i) => (
            <ChartCell key={i} index={i} cell={cell} active={i === layout.active} grid={layout.grid}
                       onActivate={() => setLayout({ ...layoutRef.current, active: i })} onChange={(p) => change(i, p)}
                       side={side} setSide={setSide} prefs={prefs} setPrefs={setPrefs} barEl={barEl} subEl={subEl} sideEl={sideEl}
                       replayT={replayT} onCandles={onCandles} picking={picking} onPick={onPick}
                       bus={bus} syncCrosshair={layout.grid > 1 && layout.sync.crosshair} cmd={cmd} settings={settings}
                       onAction={onAction} nav={nav} onToolChange={setToolState} onScaleMenu={(x, y) => setScaleMenu({ x, y })}
                       drawPrefs={drawPrefs} onDrawCount={setDrawCount} onScreen={setScreen} onOpenSettings={() => setShowSettings(true)} />
          ))}
        </div>
        <div ref={setSideEl} className="flex min-h-0 flex-col [&>aside]:min-h-0 [&>aside]:flex-1" />
        <RightStrip side={side} setSide={setSide} />
      </div>
      <BottomBar onRange={goRange} onGoTo={goTo} adj={!!active.adj} setAdj={(v) => changeActive({ adj: v })} adjAllowed={!isIdx} scale={scale} onScale={onScale} />
      {scaleMenu && <ScaleMenu at={scaleMenu} scale={scale} onScale={onScale} settingsScales={settings.scales ?? {}} onClose={() => setScaleMenu(null)}
                               onSettingsScales={(p) => setSettings({ ...settings, scales: { ...(settings.scales ?? {}), ...p } })} />}
      {showSettings && <SettingsDialog settings={settings} onSave={setSettings} onClose={() => setShowSettings(false)} />}
      {showQuick && <QuickSearch commands={commands} onClose={() => setShowQuick(false)} />}
    </div>
  );
}
