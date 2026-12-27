// Technical Screener → Chart, laid out as the user's "Daylight" design (8 Dec 2026; daylight/). The whole page: the left
// menu, the top bar (stock, price, search, notifications, account), the tabs (the Technical Screener's, then the stock's
// pages, the rest under More), the chart panel (timeframes, Candles, Indicators, Compare, Alert, undo / redo / full
// screen / screenshot; the open-high-low-close line; the floating drawing bar; a layout of 1, 2 or 4 charts from
// layout/ChartCell.tsx; date ranges, go to date, Layouts, Replay, Adjusted / % / Log / Auto) and the right column (four
// cards; a panel picked under More slides over them). The working layout is kept in the browser; named layouts,
// settings, indicator templates and drawings are saved per user. The active chart follows "open in chart" links.
import { endWidth } from "../../../daylight/scrollStop";
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { DEFAULT_SCALE, getChartSettings, getQuotes, isIndex, isIntraday, normalizeTf, saveChartSettings, saveDrawStore, tfLabel, type CandlesResponse, type CellState, type ChartCandle,
  type ChartSettings, type ChartTf, type IndicatorSpec, type LayoutState, type Quote, type ScaleState, getCandles } from "./chartApi";
import type { Nav } from "./ChartWorkspace";
import { CHART_TYPES } from "./engine/transforms";
import { ChartCell, type Cmd, type CmdBus, type CrosshairBus, type Side } from "./layout/ChartCell";
import { LayoutsPill, ReplayBar, ReplayPill } from "./layout/LayoutBar";
import { loadPrefs, savePrefs, type PatternPrefs } from "./patterns/usePatterns";
import { loadEwPrefs, saveEwPrefs, type EwPrefs } from "./elliott/useElliott";
import { BottomBar, SIDES, type SideId, RANGES } from "./shell/Bars";
import { QuickSearch, SettingsDialog, type Command } from "./shell/Dialogs";
import { FavoritesBar } from "./shell/FavoritesBar";
import { LeftRail, RAIL_TOOLS } from "./shell/LeftRail";
import { readStore, type DrawStore } from "./drawings/workflow";
import { FilingsScreen, NewsScreen, SeasonalsScreen, TechnicalsScreen } from "./screens/StockScreens";
import { BondsScreen, CommunityScreen, EtfsScreen, OptionsScreen, VolatilityScreen } from "./screens/MarketScreens";
import { FinancialsScreen, ForecastScreen } from "./screens/FundamentalScreens";
import { BusinessScreen, QualityScreen } from "./screens/ResearchViews";
import { ScreenBox, ViewCtx } from "./screens/kit";

/** The stock's screens beside its chart (W11; W12 and W13 add more). Daylight phase 13 (user, 8 Dec 2026): the
 *  fundamentals (Financials, Business, Quality) come first in the tabs row and are no longer under More. */
export const SCREENS: { id: string; label: string }[] = [
  { id: "chart", label: "Chart" }, { id: "financials", label: "Financials" }, { id: "business", label: "Business" }, { id: "quality", label: "Quality" },
  { id: "technicals", label: "Technicals" }, { id: "seasonals", label: "Seasonals" }, { id: "news", label: "News" }, { id: "filings", label: "Filings" },
  { id: "options", label: "Options" }, { id: "volatility", label: "Volatility" }, { id: "bonds", label: "Bonds" }, { id: "etfs", label: "ETFs" },
  { id: "forecast", label: "Forecast" }, { id: "community", label: "Community" },
];
import { DEFAULT_PREFS, type DrawPrefs } from "./drawings/useDrawings";
import { BAR_INTERVALS, CandlesMenu, ScaleMenu, useIntervalFavs } from "./shell/Menus";
import type { Section } from "../../../app/TopBar";
import { openFno, useFnoName } from "../../../shared/components/FnoLink";
import { DlNav, DlTopBar, MoreMenu, PageNote, RightCards, useDaylightRoot, useNarrow, useWide } from "../../../daylight/Shell";
import { NavIcon, ToolIcon } from "../../../daylight/icons";
import { ToolsMore } from "./shell/ToolsMore";
import { RESEARCH_TABS } from "./panels/ResearchPanel";
import { SymbolSearch } from "./shell/SymbolSearch";
import type { DrawKind } from "./drawings/DrawingsPrimitive";
import { Dock, useSqueezed } from "../../../insights/Explain";
import { useExplain } from "../../../insights/useExplain";
import { isConstructed } from "./engine/transforms";
import { shownOn } from "./indicators/IndicatorSettings";

const KEY = "chart_layout_v1";
const OLD_SPECS = "chart_indicators_v1";      // Phase 5's single-chart indicator list, carried into the first chart
const SETTINGS_KEY = "chart_settings_v1";
const SUMMARY = "chart_summary_open_v1";     // the summary column on a wide screen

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
/** The stock pages in the tabs row, in order: as many as fit beside the Technical Screener's tabs, the rest under More.
 *  The three fundamentals always stay in the row. */
const TAB_ORDER = SCREENS.filter((x) => x.id !== "chart").map((x) => x.id);
/** Tabs that stay whatever the width; on a tablet the rest of the row is More, which says what is open. */
const always = () => (window.innerWidth < 1100 ? 0 : 3);

/** Alt shortcuts from the tool registry ("⌥T", "⌥⇧R"). */
const SHORTCUT_TOOLS = RAIL_TOOLS.filter((t) => t.key?.startsWith("⌥")).map((t) => ({ id: t.id, shift: t.key!.includes("⇧"), code: `Key${t.key!.slice(-1)}` }));

export function ChartTab({ symbol, tf: tfIn, onSymbol, onTf, tabs, onTab, onSection, initialSide }: {
  symbol: string; tf: ChartTf; onSymbol: (s: string) => void; onTf: (tf: ChartTf) => void;
  /** a panel to open with the chart ("Open in chart" from a screener page, e.g. the Elliott panel); `n` changes on each request */
  initialSide?: { side: Side; n: number };
  /** the Technical Screener's own tabs (RSI … Chart), shown first in the tab row */
  tabs: { id: string; label: string }[]; onTab: (id: string) => void;
  /** the app's pages, from the left menu */
  onSection: (s: Section) => void;
}) {
  useDaylightRoot();
  const wide = useWide();
  const tf = normalizeTf(tfIn);          // screener pages send their own codes ("15M"): read in the chart's notation
  const [layout, setLayoutState] = useState<LayoutState>(() => initial(symbol, tf));
  const layoutRef = useRef(layout);
  layoutRef.current = layout;
  const setLayout = useCallback((l: LayoutState) => { layoutRef.current = l; setLayoutState(l); }, []);
  useEffect(() => { localStorage.setItem(KEY, JSON.stringify(layout)); }, [layout]);
  const [side, setSideState] = useState<Side>(initialSide?.side ?? null);   // a panel over the right column; none shows the four cards
  useEffect(() => { if (initialSide?.side) setSideState(initialSide.side); }, [initialSide?.n]);   // eslint-disable-line react-hooks/exhaustive-deps
  const [researchTab, setResearchTab] = useState("snapshot");
  // a panel stands beside the chart; closing it gives the keyboard back to what opened it
  const openedBy = useRef<Element | null>(null);
  const setSide = (s: Side) => {
    if (s === "research" && side !== "research") setResearchTab("snapshot");
    if (s && !side) openedBy.current = document.activeElement;
    setSideState(s);
    if (!s && side) { const el = openedBy.current; window.setTimeout(() => ((el instanceof HTMLElement && el.isConnected && el !== document.body ? el : document.querySelector<HTMLElement>(":is(.dl-tabs, .dl-tabs-end) [aria-haspopup='menu']"))?.focus({ preventScroll: true })), 0); }
  };
  // the summary (score, readings, key figures, return against the Nifty 50): beside the chart on a wide screen until it is closed;
  // on a narrower one it waits behind its button, so the chart keeps the room
  const narrow = useNarrow(1280), phone = useNarrow(768);
  const [sumShut, setSumShut] = useState(() => localStorage.getItem(SUMMARY) === "0");
  const [sumOver, setSumOver] = useState(false);
  const summary = !side && (narrow ? sumOver : !sumShut);
  const [sumSeen, setSumSeen] = useState(false);
  useEffect(() => { if (summary) setSumSeen(true); }, [summary]);
  const toggleSummary = () => {
    const on = !summary;
    if (side) setSideState(null);
    if (narrow) setSumOver(on); else { setSumShut(!on); localStorage.setItem(SUMMARY, on ? "1" : "0"); }
  };
  const [draws, setDraws] = useState(false);               // on a phone the drawing tools are shown when asked for
  const [prefs, setPrefsState] = useState<PatternPrefs>(loadPrefs);
  const setPrefs = (p: PatternPrefs) => { setPrefsState(p); savePrefs(p); };
  const [ewPrefs, setEwPrefsState] = useState<EwPrefs>(loadEwPrefs);
  const setEwPrefs = (p: EwPrefs) => { setEwPrefsState(p); saveEwPrefs(p); };
  const [settings, setSettingsState] = useState<ChartSettings>(loadSettings);
  useEffect(() => { getChartSettings().then((r) => { if (r.updated_at) { if (r.settings.drawing) { storeRef.current = readStore(r.settings.drawing); setStoreState(storeRef.current); } setSettingsState(r.settings); localStorage.setItem(SETTINGS_KEY, JSON.stringify(r.settings)); } }).catch(() => {}); }, []);
  // drawing templates, last looks and favourites: shown at once, saved a moment after the last change
  const [store, setStoreState] = useState<DrawStore>(() => readStore(settings.drawing));
  const storeRef = useRef(store), storeTimer = useRef<number | undefined>(undefined);
  const setStore = useCallback((f: DrawStore | ((s: DrawStore) => DrawStore)) => {
    const next = typeof f === "function" ? f(storeRef.current) : f;
    if (next === storeRef.current) return;
    storeRef.current = next; setStoreState(next);
    const flush = () => { storeTimer.current = undefined; saveDrawStore(storeRef.current).catch(() => {}); };
    window.clearTimeout(storeTimer.current); storeTimer.current = window.setTimeout(flush, 700);
  }, []);
  useEffect(() => () => { if (storeTimer.current !== undefined) { window.clearTimeout(storeTimer.current); saveDrawStore(storeRef.current).catch(() => {}); } }, []);
  const setSettings = (s: ChartSettings) => { setSettingsState(s); localStorage.setItem(SETTINGS_KEY, JSON.stringify(s)); saveChartSettings(s).catch(() => {}); };
  const bus = useRef<CrosshairBus>(new Set()).current;
  const cmd = useRef<CmdBus>(new Set()).current;
  const send = (c: Cmd & { cell?: number }) => cmd.forEach((fn) => fn(c));
  const [barEl, setBarEl] = useState<HTMLDivElement | null>(null);
  const [ohlcEl, setOhlcEl] = useState<HTMLDivElement | null>(null);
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
  const [range, setRange] = useState<string | null>(null);       // the date range picked last (cleared by a new timeframe or stock)
  const [meta, setMeta] = useState<CandlesResponse | null>(null);
  const onMeta = useCallback((m: CandlesResponse | null) => setMeta(m), []);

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

  // ── Explain: what is in view, with the indicators and the panel beside it (backend/app/technical/explain_chart.py) ──
  const [view, setView] = useState<{ start: number; end: number } | null>(null);
  const squeezed = useSqueezed();
  const panel = side === "mtf" || side === "sector" || side === "patterns" || side === "elliott" ? side : ewPrefs.pinned ? "elliott" : null;
  useExplain(screen === "chart" && !isConstructed(active.type) ? "ta.chart" : null, view && {
    symbol: active.symbol, tf: active.tf, ...view, adj: !!active.adj && !isIndex(active.symbol), replay: replayT, heikin: active.type === "heikin", panel,
    drawn: drawPrefs.hideIndicators ? [] : active.specs.filter((s) => s.visible && shownOn(s, active.tf)).slice(0, 20).map((s) => ({ id: s.id, params: s.params })),
    ...(panel === "patterns" ? { candle_patterns: prefs.candles, chart_patterns: prefs.charts, hidden: prefs.hidden } : {}),
  });

  // ── tools, navigation, screen ──
  const setTool = (k: DrawKind | null) => { setToolState(k); send({ type: "tool", kind: k }); };
  const navN = useRef(0);
  const goRange = (r: (typeof RANGES)[number]) => {
    const want = isIndex(active.symbol) ? r.indexTf : r.tf;
    if (want !== active.tf) changeActive({ tf: want });
    setNav({ n: ++navN.current, kind: "range", ...r.nav });
    rangeTf.current = want; setRange(r.id);
  };
  // a timeframe or stock picked another way clears the range's highlight
  const rangeTf = useRef<string | null>(null);
  useEffect(() => { if (rangeTf.current !== active.tf) { setRange(null); rangeTf.current = null; } }, [active.tf]);
  useEffect(() => { setRange(null); rangeTf.current = null; }, [active.symbol]);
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
    ...SIDES.map((s) => ({ id: `side:${s.id}`, label: s.name, group: "Panel", run: () => setSide(s.id) })),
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
  const shortSym = isIdx ? active.symbol.slice(4) : active.symbol;

  // ── the top bar: the stock's name, its feed's state, and the last price against the day before ──
  const [quote, setQuote] = useState<Quote | null>(null);
  useEffect(() => {
    let off = false;
    setQuote(null);
    if (isIdx) return;
    const read = () => getQuotes([active.symbol]).then((r) => { if (!off) setQuote(r.quotes[active.symbol] ?? null); }).catch(() => {});
    read();
    const timer = window.setInterval(read, 60_000);
    return () => { off = true; window.clearInterval(timer); };
  }, [active.symbol, isIdx]);
  const lastC = cands[cands.length - 1], prevC = cands[cands.length - 2];
  const daily = !isIntraday(active.tf);
  const price = quote?.last ?? lastC?.c ?? null;
  const chg = quote ? quote.chg : daily && lastC && prevC ? lastC.c - prevC.c : null;
  const chgPct = quote ? quote.chg_pct : daily && lastC && prevC ? ((lastC.c - prevC.c) / prevC.c) * 100 : null;
  const liveOn = !!(meta?.live?.running && meta?.live?.market_open);
  const status = replay.on ? `replay, ${replay.at?.split(" · ")[0] ?? ""}` : liveOn ? "live, every minute" : meta?.live?.market_open ? "market open, live feed off" : "market closed";
  const name = meta?.name ?? shortSym;
  const priceDay = quote?.date ?? (lastC ? new Date(lastC.t * 1000).toISOString().slice(0, 10) : null);
  const asOf = priceDay ? `${liveOn ? "today" : "close"}, ${new Date(`${priceDay.slice(0, 10)}T00:00:00Z`).toLocaleDateString("en-GB", { timeZone: "UTC", day: "numeric", month: "short", year: "numeric" })}` : null;
  const sub = isIdx ? `${shortSym} index on NSE, ${status}` : `${shortSym} on NSE, ${status}`;

  // ── tabs: the Technical Screener's, then the stock's pages; More holds the rest, the panels and the research tabs ──
  const [fit, setFit] = useState(TAB_ORDER.length);
  const stockTabsRef = useRef<HTMLDivElement>(null);
  const [fitTick, setFitTick] = useState(0);
  useEffect(() => { const f = () => setFit(TAB_ORDER.length); window.addEventListener("resize", f); return () => window.removeEventListener("resize", f); }, []);
  useEffect(() => {   // the row also grows after first paint (web fonts, the labels settling): check again when it does
    const el = stockTabsRef.current; if (!el || typeof ResizeObserver === "undefined") return;
    const row = el.closest<HTMLElement>(".dl-tabs"); let had = 0;
    const ro = new ResizeObserver(() => { const w = row?.clientWidth ?? 0; if (w > had) setFit(TAB_ORDER.length); had = w; setFitTick((n) => n + 1); });      // more room: try them all again
    ro.observe(el); if (row) ro.observe(row); return () => ro.disconnect();
  }, []);
  useLayoutEffect(() => {   // drop the last tab into More until the row ends before the right column
    const el = stockTabsRef.current; if (!el) return;
    if (phone) return;                                      // the row moves sideways instead
    const limit = (el.closest(".dl-tabs")?.getBoundingClientRect().right ?? window.innerWidth) - 4;
    if (el.getBoundingClientRect().right > limit && fit > always()) setFit(fit - 1);
  }, [fit, wide, fitTick, phone]);
  useEffect(() => { if (phone) document.querySelector(".dl-tabs [data-now]")?.scrollIntoView({ block: "nearest", inline: "center" }); }, [phone, screen]);
  const shownScreens = TAB_ORDER.slice(0, Math.max(always(), fit));
  const hiddenScreens = SCREENS.filter((x) => x.id !== "chart" && !shownScreens.includes(x.id));
  const fnoName = useFnoName(isIdx ? name : shortSym) ?? null;
  const moreGroups = [
    { head: "F&O", items: fnoName ? [{ id: "fno", label: "Option chain", title: `Option chain of ${fnoName}, under F&O`, on: false, run: () => openFno(fnoName) }] : [] },
    { head: "Stock pages", items: hiddenScreens.map((x) => ({ id: `screen:${x.id}`, label: x.label, on: screen === x.id, run: () => setScreen(x.id) })) },
    { head: "Research", items: RESEARCH_TABS.filter((t) => t.id !== "business" && t.id !== "quality").map((t) => ({ id: `research:${t.id}`, label: t.label, on: side === "research" && researchTab === t.id,
                                                          run: () => { setResearchTab(t.id); setSideState("research"); } })) },
    { head: "Panels", items: SIDES.filter((x) => x.id !== "research").map((x) => ({ id: `side:${x.id}`, label: x.name, title: x.label, on: side === x.id, run: () => setSide(side === x.id ? null : x.id) })) },
  ];
  const underMore = hiddenScreens.find((x) => x.id === screen)?.label ?? (side ? SIDES.find((x) => x.id === side)?.name : undefined);     // what is open from More, named on the button
  const more = <MoreMenu groups={moreGroups} active={!!underMore} label={underMore} />;

  // ── the timeframe pill: the ten standard intervals and the user's own; any other one in use is added at the end ──
  const { favs } = useIntervalFavs();
  const tfs = favs.includes(active.tf) ? favs : [...favs, active.tf];

  return (
    <div ref={rootRef} className={`dl dl-chart-page${side ? " with-panel" : summary ? " with-summary" : ""}${phone && !draws ? " no-draw" : ""}`} data-page="daylight" data-panel={side ?? undefined}>
      <DlNav onSection={onSection} />
      <DlTopBar name={name} sub={sub} price={price} chg={chg} chgPct={chgPct} asOf={asOf} bellOn={side === "notifications"}
                onBell={() => setSide(side === "notifications" ? null : "notifications")} onAdmin={() => onSection("admin")} note={<PageNote />}
                search={<>
                  <NavIcon.search />
                  <SymbolSearch bare value={active.symbol} seed={seed} onPick={(s) => changeActive({ symbol: s })} placeholder={wide ? "Search any stock by name or symbol" : "Search a stock"} label="Search any stock by name or symbol" />
                  <button className="kbd" onClick={() => setShowQuick(true)} title="Quick search: tools, panels, intervals and actions (⌘K)" aria-label="Quick search">⌘K</button>
                </>} />

      <div className="dl-tabs r">
        <div className="dl-pill">
          <div className="dl-seg" role="tablist" aria-label="Technical Screener">
            {tabs.map((t) => <button key={t.id} role="tab" data-now={t.id === "chart" && screen === "chart" ? "" : undefined} aria-selected={t.id === "chart"}
                                     onClick={() => { if (t.id === "chart") setScreen("chart"); else onTab(t.id); }}>{t.label}</button>)}
          </div>
        </div>
        <div className="dl-pill" ref={stockTabsRef}>
          <div className="dl-seg" role={shownScreens.length ? "tablist" : undefined} aria-label={shownScreens.length ? "Stock screens" : undefined}>
            {shownScreens.map((id) => SCREENS.find((x) => x.id === id)!).map((x) => (
              <button key={x.id} role="tab" data-now={screen === x.id ? "" : undefined} aria-selected={screen === x.id} onClick={() => setScreen(screen === x.id ? "chart" : x.id)}>{x.label}</button>
            ))}
          </div>
          {!phone && <div className="dl-seg">{more}</div>}
        </div>
      </div>
      <div className="dl-tabs-end" ref={endWidth}>
        {phone && more}
        <button className="dl-btn dl-summary-go" aria-expanded={summary} onClick={toggleSummary} title="Combined score, every screen's reading, key figures and the return against the Nifty 50"><ToolIcon.summary /><span>Summary</span>{!narrow && summary && <i aria-hidden>✕</i>}</button>
      </div>

      <section className="dl-panel" aria-label={`${shortSym} chart`}>
        <div className="dl-toolbar r" role="toolbar" aria-label="Chart top bar">
          <div className="dl-pill tf">
            <div className="dl-seg blue" role="group" aria-label="Timeframe">
              {tfs.map((x) => {
                const minute = isIdx && isIntraday(x);
                return <button key={x} aria-pressed={x === active.tf} disabled={minute} onClick={() => changeActive({ tf: x })}
                               title={minute ? "NSE publishes indices once a day" : `${tfLabel(x)}${BAR_INTERVALS.includes(x) ? "" : " (your own)"}`}>{x}</button>;
              })}
            </div>
          </div>
          <CandlesMenu type={active.type} onType={(x) => changeActive({ type: x })} tf={active.tf} onTf={(x) => changeActive({ tf: x })} indexOnly={isIdx}
                       onSettings={() => setShowSettings(true)} />
          <div ref={setBarEl} className="r" style={{ gap: 8 }} aria-label="Active chart controls" />
          {phone && <button className="dl-chip draw" aria-pressed={draws} onClick={() => setDraws(!draws)} title="Show or hide the drawing tools"><ToolIcon.draw />Draw</button>}
          <button className="dl-chip t-alert" onClick={() => send({ type: "alert" })} title="Create an alert on this chart (⌥A)" aria-label="Alert"><ToolIcon.alert /><span className="lbl">Alert</span></button>
          <span className="r right">
            <button className="dl-ic t-undo" onClick={undo} disabled={!log.current.length} title="Undo (⌘Z)" aria-label="Undo"><ToolIcon.undo /></button>
            <button className="dl-ic t-undo" onClick={redo} disabled={!redoLog.current.length} title="Redo (⌘⇧Z)" aria-label="Redo"><ToolIcon.redo /></button>
            <button className="dl-ic t-view" onClick={fullscreen} title="Full screen (⇧F)" aria-label="Full screen"><ToolIcon.full /></button>
            <button className="dl-ic t-view" onClick={() => send({ type: "screenshot" })} title="Screenshot (⌥S)" aria-label="Screenshot"><ToolIcon.camera /></button>
            {/* what does not fit waits here, by name: the last ones go first (daylight/trading.css, by the toolbar's own width) */}
            <ToolsMore items={[
              { cls: "t-quick", label: "Quick search", keys: "⌘K", icon: <NavIcon.search />, run: () => setShowQuick(true) },
              { cls: "t-alert", label: "Create alert", keys: "⌥A", icon: <ToolIcon.alert />, run: () => send({ type: "alert" }) },
              { cls: "t-undo", label: "Undo", keys: "⌘Z", icon: <ToolIcon.undo />, disabled: !log.current.length, run: undo },
              { cls: "t-undo", label: "Redo", keys: "⌘⇧Z", icon: <ToolIcon.redo />, disabled: !redoLog.current.length, run: redo },
              { cls: "t-view", label: "Full screen", keys: "⇧F", icon: <ToolIcon.full />, run: fullscreen },
              { cls: "t-view", label: "Screenshot", keys: "⌥S", icon: <ToolIcon.camera />, run: () => send({ type: "screenshot" }) },
            ]} />
          </span>
        </div>
        <div ref={setOhlcEl} className="dl-ohlc r" role="group" tabIndex={phone ? 0 : undefined} aria-label="Open, high, low and close" />

        <ReplayBar replay={replay} />
        <div className="dl-plot">
        <div className="dl-canvas">
          <div className={`grid h-full w-full min-h-0 min-w-0 ${cols} ${rows}`}>
            {layout.charts.map((cell, i) => (
              <ChartCell key={i} index={i} cell={cell} active={i === layout.active} grid={layout.grid}
                         onActivate={() => setLayout({ ...layoutRef.current, active: i })} onChange={(p) => change(i, p)}
                         side={side} setSide={setSide} prefs={prefs} setPrefs={setPrefs} ewPrefs={ewPrefs} setEwPrefs={setEwPrefs} barEl={barEl} subEl={subEl} sideEl={sideEl}
                         replayT={replayT} onCandles={onCandles} picking={picking} onPick={onPick}
                         bus={bus} syncCrosshair={layout.grid > 1 && layout.sync.crosshair} cmd={cmd} settings={settings}
                         onAction={onAction} nav={nav} onToolChange={setToolState} onScaleMenu={(x, y) => setScaleMenu({ x, y })}
                         drawPrefs={drawPrefs} onDrawCount={setDrawCount} onScreen={setScreen} onOpenSettings={() => setShowSettings(true)} store={store} setStore={setStore}
                         daylight ohlcEl={ohlcEl} onMeta={onMeta} researchTab={researchTab} onView={setView} squeezed={squeezed} />
            ))}
          </div>
        </div>
        <LeftRail tool={tool} setTool={setTool} prefs={drawPrefs} setPrefs={setDrawPrefs} count={drawCount} store={store} setStore={setStore}
                  onRemove={(what) => send({ type: "remove", what })} onZoomOut={() => send({ type: "zoomOut" })} />
        {/* the drawing hint, floating over the chart */}
        <div className="dl-sub"><div ref={setSubEl} /></div>
        </div>
        <FavoritesBar store={store} tool={tool} setTool={setTool} />

        <BottomBar range={range} onRange={goRange} onGoTo={goTo} adj={!!active.adj} setAdj={(v) => changeActive({ adj: v })} adjAllowed={!isIdx} scale={scale} onScale={onScale}>
          <LayoutsPill layout={layout} setGrid={setGrid} setSync={setSync} onLoad={(l) => { replay.stop(); setLayout(normalizeLayout(l)); }} />
          <ReplayPill replay={replay} />
        </BottomBar>

        {/* the stock's other pages, over the chart (which stays mounted underneath) */}
        {screen !== "chart" && (
          <ViewCtx.Provider value={{ symbol: active.symbol, short: shortSym, back: () => setScreen("chart"),
                                     goTo: (iso) => { setScreen("chart"); goTo(iso); }, openResearch: (t) => { setResearchTab(t); setSideState("research"); } }}>
            <ScreenBox key={`${screen}|${active.symbol}`} id={`${screen}|${active.symbol}`} label={SCREENS.find((x) => x.id === screen)?.label}>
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
              {screen === "business" && <BusinessScreen symbol={active.symbol} />}
              {screen === "quality" && <QualityScreen symbol={active.symbol} />}
              {screen === "forecast" && <ForecastScreen symbol={active.symbol} />}
            </ScreenBox>
          </ViewCtx.Provider>
        )}
      </section>

      {(side || summary) && <div className="dl-right-shade" onClick={() => (side ? setSide(null) : setSumOver(false))} aria-hidden />}
      <aside className="dl-right" aria-label={side ? "Panel" : "Stock summary"}>
        {/* read once it is first shown, and kept: closing it or opening a panel does not read it again */}
        {(summary || sumSeen) && <>
          <div className="dl-right-head"><b>Summary</b><button className="dl-btn" onClick={toggleSummary}>Close</button></div>
          {replay.on && <p className="dl-right-note" role="note">Today's readings, not the replay date's.</p>}
          <RightCards symbol={active.symbol} isIdx={isIdx} />
        </>}
        <div ref={setSideEl} className="dl-side" />
      </aside>

      <Dock />

      {scaleMenu && <ScaleMenu at={scaleMenu} scale={scale} onScale={onScale} settingsScales={{ ...(settings.scales ?? {}), symbolLabel: settings.scales?.symbolLabel === true }} onClose={() => setScaleMenu(null)}
                               onSettingsScales={(p) => setSettings({ ...settings, scales: { ...(settings.scales ?? {}), ...p } })} />}
      {showSettings && <SettingsDialog settings={settings} onSave={setSettings} onClose={() => setShowSettings(false)} />}
      {showQuick && <QuickSearch commands={commands} onClose={() => setShowQuick(false)} />}
    </div>
  );
}
