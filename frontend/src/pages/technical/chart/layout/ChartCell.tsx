// One chart of the layout: its candles, indicators, drawings, comparison, patterns, events and screener signals. The
// active cell puts its own controls in the shell's bars and its side panel beside the grid (portals), and answers the
// shell's commands (tool, undo, redo, screenshot, reset), so every chart keeps its own state.
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import type { ISeriesApi, MouseEventParams, SeriesType, Time, UTCTimestamp } from "lightweight-charts";
import { ChartWorkspace, when, type Nav } from "../ChartWorkspace";
import { DEFAULT_SCALE, getCatalog, getSector, isIndex, isIntraday, type CandlesResponse, type CatalogItem, type CellState, type ChartCandle,
  type ChartSettings, type IndicatorSpec, type ScaleState, type SourceRef } from "../chartApi";
import { ToolIcon } from "../../../../daylight/icons";
import { useChartContext } from "../context/useChartContext";
import { isConstructed } from "../engine/transforms";
import { DrawingMenu } from "../drawings/DrawingMenu";
import { QuickBar, startColor } from "../drawings/QuickBar";
import { newGannStyle } from "../drawings/gann";
import { newLevelStyle } from "../drawings/levels";
import { dropTemplate, lookOf, patchStyle, saveTemplate, setLast, type DrawStore, type Look } from "../drawings/workflow";
import { DrawingSettings } from "../drawings/DrawingSettings";
import type { DrawKind } from "../drawings/DrawingsPrimitive";
import { ObjectTree } from "../drawings/ObjectTree";
import { NEED, useDrawings, type DrawPrefs } from "../drawings/useDrawings";
import type { RemoveWhat } from "../shell/LeftRail";
import { KIND_COLORS } from "../drawings/settings";
import { TOOLS, type Drawing } from "../drawings/tools";
import type { ChartHandle } from "../engine/ChartView";
import { AlertDialog } from "../alerts/AlertDialog";
import { AlertsPanel } from "../alerts/AlertsPanel";
import type { ChartAlert } from "../chartApi";
import { DataWindow } from "../indicators/DataWindow";
import { StrategyTester } from "../indicators/StrategyTester";
import { AIRangePanel } from "../panels/AIRangePanel";
import { DetailsPanel } from "../screens/FundamentalScreens";
import { ResearchPanel } from "../panels/ResearchPanel";
import { PlanPanel } from "../panels/PlanPanel";
import { ChartMenu } from "./ChartMenu";
import { snapshot } from "./snapshot";
import { useAuth } from "../../../../app/auth";
import { ItemToolbar } from "./ItemToolbar";
import { STYLES, lineColor, shown, styleOf } from "../indicators/styles";
import { CalendarPanel, HotlistsPanel, NewsPanel, NotificationsPanel, WatchlistPanel } from "../panels/MarketPanels";
import { IndicatorMenu } from "../indicators/IndicatorMenu";
import { IndicatorSettings, shownOn } from "../indicators/IndicatorSettings";
import { useIndicatorLayer } from "../indicators/useIndicatorLayer";
import { MtfPanel } from "../MtfPanel";
import { PatternsPanel } from "../patterns/PatternsPanel";
import { usePatterns, type PatternPrefs } from "../patterns/usePatterns";
import { ElliottPanel } from "../elliott/ElliottPanel";
import { useElliott, type EwPrefs } from "../elliott/useElliott";
import { SectorPanel } from "../sector/SectorPanel";
import { useCompare, useOverlays } from "../sector/useCompare";
import type { SideId } from "../shell/Bars";
import { CompareDialog, HelpPanel } from "../shell/Dialogs";
import { Icon } from "../shell/icons";

export type Side = SideId | null;
export interface CrosshairEvent { t: number | null; from: number }
export type CrosshairBus = Set<(e: CrosshairEvent) => void>;
export type Cmd = { type: "tool"; kind: DrawKind | null } | { type: "undo" } | { type: "redo" } | { type: "screenshot" } | { type: "reset" }
  | { type: "remove"; what: RemoveWhat } | { type: "zoomOut" } | { type: "alert" };
export type CmdBus = Set<(c: Cmd & { cell?: number }) => void>;

let catalogCache: CatalogItem[] | null = null;
function useCatalog() {
  const [c, setC] = useState<CatalogItem[]>(catalogCache ?? []);
  useEffect(() => { if (!catalogCache) getCatalog().then((r) => { catalogCache = r.indicators; setC(r.indicators); }).catch(() => {}); }, []);
  return c;
}

const DIR: Record<string, string> = { bullish: "rgb(var(--tw-green-500))", bearish: "rgb(var(--tw-red-500))", neutral: "var(--text-dim)" };
const EV: Record<string, string> = { E: "#38bdf8", D: "#22c55e", S: "#f5b942" };
const fmtV = (v: number | undefined) => (v === undefined ? "—" : Math.abs(v) >= 1000 ? v.toLocaleString("en-IN", { maximumFractionDigits: 2 }) : v.toFixed(2));

function IndicatorRow({ spec, label, values, table, t, onChange, onRemove, onSettings, showValues, locked, labelOf }: {
  spec: IndicatorSpec; label: string; values?: Record<string, Map<number, number>>; table?: [string, string][]; t: number | null;
  onChange: (s: IndicatorSpec) => void; onRemove: () => void; onSettings: () => void; showValues: boolean; locked?: boolean; labelOf: (id: string) => string;
}) {
  // the legend shows the inputs that say what is drawn (as TradingView: "RSI 14 close", "MACD close 12 26 9")
  const LEGEND_SKIP = ["upper", "middle", "lower", "ma_type", "ma_length", "osc_ma", "signal_ma", "code", "name", "pane"];
  const params = spec.id === "script" ? "" : Object.entries(spec.params).filter(([k]) => !STYLES[spec.id] || !LEGEND_SKIP.includes(k))
    .map(([, v]) => (typeof v === "object" ? `on ${labelOf((v as SourceRef).study)}` : String(v))).join(STYLES[spec.id] ? " " : ", ");
  const valueAt = (m: Map<number, number>) => (t !== null ? m.get(t) : [...m.values()].pop());
  return (
    <div className="flex flex-wrap items-center gap-1 pointer-events-auto group" aria-label={`Indicator ${label}`}>
      <span style={{ color: spec.visible ? "var(--text-primary)" : "var(--text-dim)" }}>{label}{params ? ` ${params}` : ""}</span>
      {showValues && spec.visible && styleOf(spec).statusValues !== false && values && Object.entries(values).filter(([n]) => shown(spec, n)).slice(0, 4)
        .map(([n, m]) => <span key={n} className="tabular-nums" style={{ color: lineColor(spec, n) ?? spec.color }}>{fmtV(valueAt(m))}</span>)}
      {showValues && spec.visible && table && <span className="tabular-nums" style={{ color: spec.color }}>{table.slice(0, 8).map(([k, v]) => `${k} ${v}`).join(" · ")}</span>}
      {!locked && <span className="flex gap-0.5 opacity-60 group-hover:opacity-100">
        <button aria-label={spec.visible ? `Hide ${label}` : `Show ${label}`} title={spec.visible ? "Hide" : "Show"} onClick={() => onChange({ ...spec, visible: !spec.visible })} className="scale-75">{spec.visible ? <Icon.eye /> : <Icon.eyeOff />}</button>
        <button aria-label={`Settings for ${label}`} title="Settings" onClick={onSettings} className="scale-75"><Icon.settings /></button>
        <button aria-label={`Remove ${label}`} title="Remove" onClick={onRemove} className="scale-75"><Icon.close /></button>
      </span>}
    </div>
  );
}


interface Props {
  index: number; cell: CellState; active: boolean; grid: number;
  onActivate: () => void; onChange: (patch: Partial<CellState>) => void;
  side: Side; setSide: (s: Side) => void; prefs: PatternPrefs; setPrefs: (p: PatternPrefs) => void;
  ewPrefs: EwPrefs; setEwPrefs: (p: EwPrefs) => void;
  barEl: HTMLElement | null; subEl: HTMLElement | null; sideEl: HTMLElement | null;
  replayT: number | null; onCandles: (c: ChartCandle[]) => void; picking: boolean; onPick: (t: number) => void;
  bus: CrosshairBus; syncCrosshair: boolean; cmd: CmdBus; settings: ChartSettings;
  onAction: (cell: number) => void; nav: Nav | null; onToolChange: (t: DrawKind | null) => void;
  onScaleMenu: (x: number, y: number) => void; drawPrefs: DrawPrefs; onDrawCount: (n: number) => void; onScreen?: (s: string) => void;
  onOpenSettings?: () => void; store: DrawStore; setStore: (f: (s: DrawStore) => DrawStore) => void;
  // Daylight: chip-styled controls, the chips at the head of the legend, the OHLC line above the chart, the meta for the top bar
  daylight?: boolean; ohlcEl?: HTMLElement | null; onMeta?: (m: CandlesResponse | null) => void; researchTab?: string;
  /** Explain: the times of the first and last candle in view, and whether its panel makes the chart narrower */
  onView?: (v: { start: number; end: number } | null) => void; squeezed?: boolean;
}

/** The look a tool has before the user changes it. */
const defaultLook = (kind: string): Look => ({ color: KIND_COLORS[kind] ?? startColor(kind), width: TOOLS[kind]?.width ?? 1.5, ...(newLevelStyle(kind) ?? newGannStyle(kind) ?? {}) });

export function ChartCell({ index, cell, active, grid, onActivate, onChange, side, setSide, prefs, setPrefs, ewPrefs, setEwPrefs, barEl, subEl, sideEl,
                            replayT, onCandles, picking, onPick, bus, syncCrosshair, cmd, settings, onAction, nav, onToolChange, onScaleMenu, drawPrefs, onDrawCount, onScreen, onOpenSettings, store, setStore, daylight = false, ohlcEl, onMeta, researchTab, onView, squeezed }: Props) {
  const { symbol, tf, specs, compare } = cell;
  const adj = !!cell.adj && !isIndex(symbol);
  const scale = cell.scale ?? DEFAULT_SCALE;
  const overlays = cell.overlays ?? [];
  const [handle, setHandle] = useState<ChartHandle | null>(null);
  const built = isConstructed(cell.type);       // W2: price-built types draw no indicators, comparisons or markers
  // hidden by the Hide menu, or not shown on this interval (W5 visibility)
  const shownSpecs = built ? [] : specs.map((s) => (drawPrefs.hideIndicators || !shownOn(s, tf) ? { ...s, visible: false } : s));
  const author = useAuth().user.name ?? "";
  const { errors, values, tables, strategies, indicatorAt } = useIndicatorLayer(handle, symbol, tf, shownSpecs, adj, replayT);
  const [editing, setEditing] = useState<string | null>(null);
  const [alertFor, setAlertFor] = useState<{ initial?: ChartAlert; drawingId?: string } | null>(null);
  // an indicator picked on the chart (click or right-click on its line or drawn levels): its toolbar
  const [picked, setPicked] = useState<{ key: string; x: number; y: number } | null>(null);
  const [chartMenu, setChartMenu] = useState<{ x: number; y: number; price: number | null } | null>(null);
  const [alertPrice, setAlertPrice] = useState<number | null>(null);
  const [alertsN, setAlertsN] = useState(0);
  const replaying = replayT !== null;              // W8: every chart in the layout follows the replay
  const catalog = useCatalog();
  // "snap to indicators": the price-pane indicator values on the candle under the pointer
  const priceLines = (t: number) => specs.filter((s) => s.visible && catalog.find((c) => c.id === s.id)?.pane === "price")
    .flatMap((s) => Object.values(values[s.key] ?? {}).map((m) => m.get(t))).filter((v): v is number => v !== undefined);
  const dr = useDrawings(handle, symbol, tf, replaying ? replayT : null, () => onAction(index), isConstructed(cell.type), drawPrefs, priceLines,
                         store, (kind, look) => setStore((s) => setLast(s, kind, look)), active);
  useEffect(() => { if (active) onToolChange(dr.tool); }, [dr.tool, active]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (active) onDrawCount(dr.count); }, [dr.count, active]);   // eslint-disable-line react-hooks/exhaustive-deps
  const cmp = useCompare(handle, symbol, tf, built ? null : compare);
  const ov = useOverlays(handle, symbol, tf, built ? [] : overlays);
  const pat = usePatterns(handle, symbol, tf, active && side === "patterns" && !built, prefs, adj);
  const ew = useElliott(handle, symbol, tf, (active && side === "elliott") || ewPrefs.pinned, ewPrefs, { replay: replaying, adj, built });
  const ctx = useChartContext(handle, symbol, tf, built ? { ...settings, events: { earnings: false, dividends: false, splits: false, trendlines: false } } : settings);
  const intraday = isIntraday(tf);
  const [compareOpen, setCompareOpen] = useState(false);

  const [sectorIndex, setSectorIndex] = useState<string | null>(null);
  useEffect(() => { setSectorIndex(null); if (active && !isIndex(symbol)) getSector(symbol).then((r) => setSectorIndex(r.sector_index)).catch(() => {}); }, [symbol, active]);
  // an index has daily candles only: opening one on an intraday timeframe switches to 1D
  useEffect(() => { if (isIndex(symbol) && isIntraday(tf)) onChange({ tf: "1D" }); }, [symbol, tf]);   // eslint-disable-line react-hooks/exhaustive-deps

  // the shell's commands (for the active chart, or this one by number)
  useEffect(() => {
    const fn = (c: Cmd & { cell?: number }) => {
      if (c.cell !== undefined ? c.cell !== index : !active) return;
      if (c.type === "tool") dr.setTool(c.kind);
      else if (c.type === "undo") dr.undo();
      else if (c.type === "redo") dr.redo();
      else if (c.type === "remove") {
        if (c.what !== "indicators") dr.removeAll(drawPrefs.removeLocked);
        if (c.what !== "drawings" && !drawPrefs.lockIndicators) onChange({ specs: [] });
      } else if (c.type === "alert") {
        setAlertFor(dr.selected ? { drawingId: dr.selected.id } : {});
      } else if (c.type === "zoomOut" && handle) {
        if (dr.zoomBack()) return;                        // exactly where the last zoom-in started
        const ts = handle.chart.timeScale(), r = ts.getVisibleLogicalRange();
        if (r) { const w = r.to - r.from; ts.setVisibleLogicalRange({ from: r.from - w / 2, to: r.to + w / 2 }); }
      }
      else if (c.type === "reset" && handle) {
        handle.chart.timeScale().setVisibleLogicalRange({ from: Math.max(0, handle.candles.length - 150), to: handle.candles.length + 5 });
        onChange({ scale: { ...scale, auto: true, lockRatio: false } });
      } else if (c.type === "screenshot" && handle) snapshot(handle, symbol, tf, author);
    };
    cmd.add(fn);
    return () => { cmd.delete(fn); };
  });

  // picking an indicator on the chart: a click (or right-click) on one of its lines or drawn pieces
  const pickRefs = useRef({ indicatorAt, clickAt: dr.clickAt, tool: dr.tool });
  pickRefs.current = { indicatorAt, clickAt: dr.clickAt, tool: dr.tool };
  useEffect(() => {
    if (!handle) return;
    let hovered: ISeriesApi<SeriesType> | undefined;
    const move = (p: MouseEventParams<Time>) => { hovered = p.hoveredSeries as ISeriesApi<SeriesType> | undefined; };
    const click = (p: MouseEventParams<Time>) => {
      const r = pickRefs.current;
      if (r.tool || !p.point) return;
      if (r.clickAt && performance.now() - r.clickAt.at < 400) { setPicked(null); return; }   // a drawing took this click
      const key = r.indicatorAt(p.hoveredSeries as ISeriesApi<SeriesType> | undefined, p.point.x, p.point.y);
      setPicked(key ? { key, x: p.point.x, y: p.point.y } : null);
      if (key) dr.select(null);
    };
    const el = handle.chart.chartElement();
    const ctxMenu = (e: MouseEvent) => {
      if (e.defaultPrevented) return;                         // a drawing was right-clicked (useDrawings)
      const rect = el.getBoundingClientRect(), x = e.clientX - rect.left, y = e.clientY - rect.top;
      if (x > handle.chart.timeScale().width()) return;      // the price axis has its own menu
      const key = pickRefs.current.indicatorAt(hovered, x, y);
      e.preventDefault();
      if (key) { setPicked({ key, x, y }); dr.select(null); setChartMenu(null); return; }
      // empty chart: the chart menu, with the price under the pointer
      const price = y < (handle.chart.panes()[0]?.getHeight() ?? 0) ? handle.main.coordinateToPrice(y) : null;
      setPicked(null); setChartMenu({ x, y, price: price === null ? null : Math.round(Number(price) * 100) / 100 });
    };
    handle.chart.subscribeCrosshairMove(move);
    handle.chart.subscribeClick(click);
    el.addEventListener("contextmenu", ctxMenu);
    return () => { handle.chart.unsubscribeCrosshairMove(move); handle.chart.unsubscribeClick(click); el.removeEventListener("contextmenu", ctxMenu); };
  }, [handle]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!picked) return;
    const key = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.isContentEditable)) return;
      if ((e.key === "Delete" || e.key === "Backspace") && !drawPrefs.lockIndicators) { setSpecs(specs.filter((x) => x.key !== picked.key)); setPicked(null); }
      if (e.key === "Escape") setPicked(null);
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  });
  useEffect(() => { setPicked(null); }, [symbol, tf]);

  // the first and last candle in view, told a moment after the chart comes to rest
  useEffect(() => { if (active) onView?.(null); }, [symbol, tf, adj, active]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!handle || !active || !onView) return;
    const ts = handle.chart.timeScale(), cs = handle.candles;
    let timer = 0;
    const tell = () => {
      window.clearTimeout(timer);
      timer = window.setTimeout(() => {
        const r = ts.getVisibleLogicalRange();
        const from = r && cs[Math.max(0, Math.ceil(r.from))], to = r && cs[Math.min(cs.length - 1, Math.floor(r.to))];
        onView(from && to && from.t <= to.t ? { start: from.t, end: to.t } : null);
      }, 400);
    };
    tell();
    ts.subscribeVisibleLogicalRangeChange(tell);
    return () => { window.clearTimeout(timer); ts.unsubscribeVisibleLogicalRangeChange(tell); };
  }, [handle, active, onView]);
  // the Explain panel takes some of the width: the same candles stay in view
  const wasSqueezed = useRef(squeezed);
  useLayoutEffect(() => {
    if (wasSqueezed.current === squeezed) return;
    wasSqueezed.current = squeezed;
    const r = handle?.candles.length ? handle.chart.timeScale().getVisibleLogicalRange() : null;
    if (!r) return;
    const timer = window.setTimeout(() => { try { handle!.chart.timeScale().setVisibleLogicalRange(r); } catch { /* chart rebuilding */ } }, 120);
    return () => window.clearTimeout(timer);
  }, [squeezed]);   // eslint-disable-line react-hooks/exhaustive-deps

  // crosshair sync: another chart's pointer time, shown here on the candle that contains it
  useEffect(() => {
    if (!handle) return;
    const fn = (e: CrosshairEvent) => {
      if (e.from === index) return;
      const cs = handle.candles;
      let k = -1;
      if (e.t !== null) for (let j = cs.length - 1; j >= 0; j--) if (cs[j].t <= e.t) { k = j; break; }
      try {
        if (k < 0) handle.chart.clearCrosshairPosition();
        else handle.chart.setCrosshairPosition(cs[k].c, cs[k].t as UTCTimestamp, handle.main);
      } catch { /* chart rebuilding */ }
    };
    bus.add(fn);
    return () => { bus.delete(fn); };
  }, [handle, index, bus]);

  // replay: pick the starting candle by clicking the chart
  useEffect(() => {
    if (!handle || !picking || !active) return;
    const fn = (p: { time?: Time }) => { if (p.time !== undefined) onPick(p.time as number); };
    handle.chart.subscribeClick(fn);
    return () => handle.chart.unsubscribeClick(fn);
  }, [handle, picking, active, onPick]);

  const setSpecs = (s: IndicatorSpec[]) => onChange({ specs: s });
  const labelOf = (id: string) => catalog.find((c) => c.id === id)?.label ?? id.toUpperCase();
  const specLabel = (s: IndicatorSpec) => (s.id === "script" ? String(s.params.name ?? "My script") : labelOf(s.id));
  const showVals = settings.status?.indicatorValues !== false;
  const legendExtra = (t: number | null) => {
    const at = t ?? handle?.candles[handle.candles.length - 1]?.t ?? null;
    const evs = at !== null ? ctx.byCandle.get(at) ?? [] : [];
    return (
      <>
        {specs.map((s) => (
          <IndicatorRow key={s.key} spec={s} label={specLabel(s)} values={values[s.key]} table={tables[s.key]} t={t} showValues={showVals} locked={drawPrefs.lockIndicators}
                        labelOf={labelOf} onSettings={() => setEditing(s.key)}
                        onChange={(n) => setSpecs(specs.map((x) => (x.key === s.key ? n : x)))} onRemove={() => setSpecs(specs.filter((x) => x.key !== s.key))} />
        ))}
        {Object.entries(errors).map(([k, e]) => <div key={k} style={{ color: "var(--accent-red)" }}>{e}</div>)}
        {(compare || overlays.length > 0) && (
          <div className="flex flex-wrap gap-2">
            {compare && <span style={{ color: "#38bdf8" }}>vs {compare.replace(/^IDX:/, "")}{cmp.data?.latest && !replaying ? ` · ${cmp.data.latest.quadrant?.toLowerCase()} · RS ${cmp.data.latest.rs_ratio?.toFixed(1)}` : ""}</span>}
            {overlays.map((o, i) => <span key={o} style={{ color: ov.colors[i % ov.colors.length] }}>{o.replace(/^IDX:/, "")}</span>)}
            {!cmp.available && <span style={{ color: "var(--text-dim)" }}>(comparison on 1D, 1W, 1M only)</span>}
          </div>
        )}
        {!daylight && settings.status?.signals !== false && ctx.chips.length > 0 && (
          <div className="flex flex-wrap gap-1 mt-0.5" aria-label="Screener signals" data-snap="skip">
            {ctx.chips.map((c) => <span key={c.text} title={c.title} className="px-1 rounded pointer-events-auto" style={{ color: DIR[c.dir] ?? DIR.neutral, border: `1px solid ${DIR[c.dir] ?? DIR.neutral}` }}>{c.text}</span>)}
          </div>
        )}
        {evs.map((e) => <div key={e.kind + e.date} style={{ color: EV[e.kind] }}>{e.kind} · {e.date} · {e.text}</div>)}
        {ctx.next && <div style={{ color: "var(--text-dim)" }}>Next results: {ctx.next.date}</div>}
      </>
    );
  };

  // Daylight: the screener chips as white chips with a coloured dot, at the head of the legend
  const DOT: Record<string, string> = { bullish: "var(--dl-chip-bull)", bearish: "var(--dl-chip-bear)", neutral: "var(--dl-chip-neutral)" };
  const legendTop = daylight && settings.status?.signals !== false && ctx.chips.length > 0 ? (
    <div className="dl-chips r mb-1.5" aria-label="Screener signals" data-snap="skip">
      {ctx.chips.map((c) => (
        <span key={c.text} title={c.title} className="dl-chip" style={{ color: "var(--dl-text)" }}>
          <i style={{ background: c.text.startsWith("BB ") && c.dir === "neutral" ? "var(--dl-chip-info)" : DOT[c.dir] ?? DOT.neutral }} />{c.text.replace(/^(\w)/, (x) => x.toUpperCase())}
        </span>
      ))}
    </div>
  ) : null;

  const controls = active && barEl ? createPortal(daylight ? <>
    <IndicatorMenu specs={specs} onChange={setSpecs} errors={errors} intraday={intraday} buttonClassName="dl-chip" icon={<ToolIcon.indicators />} />
    <button className="dl-chip" onClick={() => setCompareOpen(true)} title="Compare with a stock or NSE index (the sector index is offered inside)" aria-label="Compare">
      <ToolIcon.compare /><span className="lbl">{compare ? `vs ${compare.replace(/^IDX:/, "")}${overlays.length ? ` +${overlays.length}` : ""}` : "Compare"}</span>
    </button>
  </> : <>
    <IndicatorMenu specs={specs} onChange={setSpecs} errors={errors} intraday={intraday} />
    <button className="stage-pill flex items-center gap-1" onClick={() => setCompareOpen(true)} title="Compare with a stock or NSE index" aria-label="Compare">
      <Icon.plus />{compare ? `vs ${compare.replace(/^IDX:/, "")}${overlays.length ? ` +${overlays.length}` : ""}` : "Compare"}
    </button>
    {sectorIndex && !compare && cmp.available && <button className="stage-pill text-xs" onClick={() => onChange({ compare: sectorIndex })} title="Compare with this stock's NSE sector index">vs {sectorIndex}</button>}
  </>, barEl) : null;

  const need = dr.tool ? NEED[dr.tool] : undefined;
  const sub = active && subEl && (dr.note || dr.tool) ? createPortal(<>
    {dr.tool && <span className="text-xs" style={{ color: "var(--text-dim)" }}>
      {dr.tool === "ruler" ? "Click two points to measure · the next click clears it" : dr.tool === "zoom" ? "Drag over the candles to zoom in" : need === 0 ? "Press and drag to draw" : need === -1 ? "Click each point · double-click or Enter to finish" : `Click ${need ?? 2} point${need === 1 ? "" : "s"}`} · Esc cancels{drawPrefs.stay ? " · stays in drawing mode" : ""}
    </span>}
    {dr.note && <button className="text-xs" style={{ color: "var(--accent-red)" }} onClick={dr.clearNote}>{dr.note} ✕</button>}
  </>, subEl) : null;

  // the quick menu: for the selected drawing, or before drawing for the tool just picked (its look is what it draws with)
  const many = (to: (d: Drawing) => Drawing) => dr.patchMany([dr.selected!.id, ...dr.also], to);
  const chartEl = handle?.chart.chartElement() ?? null;
  const templatesFor = (kind: string, look: Look, apply: (l: Look) => void) => ({
    templates: store.templates[kind] ?? {}, onApply: apply, onDefault: () => apply(defaultLook(kind)),
    onSave: (n: string) => setStore((s) => saveTemplate(s, kind, n, look)), onDelete: (n: string) => setStore((s) => dropTemplate(s, kind, n)),
  });
  let quick: JSX.Element | null = null;
  if (active && chartEl && dr.tool && TOOLS[dr.tool]) {
    const kind = dr.tool, look = { ...defaultLook(kind), ...store.last[kind] };
    const stand = { id: "", stock_id: "", tf_scope: "all", kind, points: [], style: look as unknown as Drawing["style"], text: null, locked: false, version: 0 } as Drawing;
    const learn = (l: Look) => setStore((s) => setLast(s, kind, l));
    quick = <QuickBar d={stand} drawing={false} quiet={dr.drafting} anchor={chartEl} setStyle={(p) => learn({ ...look, ...p })} templates={templatesFor(kind, look, learn)} />;
  } else if (active && chartEl && dr.selected && !dr.settingsFor) {
    const d = dr.selected;
    quick = <QuickBar key={d.id} d={d} drawing anchor={chartEl} count={1 + dr.also.length} lockAll={drawPrefs.lockAll} update={dr.also.length ? (p) => many((x) => ({ ...x, ...p })) : dr.update}
                      setStyle={(p) => (dr.also.length ? many((x) => patchStyle(x, p as Look)) : dr.update({ style: { ...d.style, ...p } }))}
                      templates={templatesFor(d.kind, lookOf(d), (l) => dr.applyLook(d, l))}
                      onSettings={() => dr.openSettings(d.id)} onAlert={() => setAlertFor({ drawingId: d.id })} onRemove={dr.remove} onOrder={(o) => dr.reorder(d.id, o)}
                      onClone={dr.clone} onCopy={dr.copy} onHide={() => many((x) => patchStyle(x, { hidden: true }))} />;
  }

  const today = replaying && (side === "mtf" || side === "sector")
    ? <p className="px-3 py-1 text-xs" style={{ color: "var(--accent-gold-bright)" }}>Replay: this panel shows today's reading, not the replay date's.</p> : null;
  const panel = side === "mtf" ? <MtfPanel symbol={symbol} tf={tf} onTf={(t) => onChange({ tf: t })} onClose={() => setSide(null)} />
    : side === "sector" ? <SectorPanel symbol={symbol} onSymbol={(s) => onChange({ symbol: s })} onClose={() => setSide(null)} />
    : side === "patterns" ? <PatternsPanel tf={tf} intraday={intraday} prefs={prefs} setPrefs={setPrefs} onClose={() => setSide(null)}
                                           all={pat.data?.candlestick ?? []} candles={pat.candles} charts={pat.charts} note={pat.data?.note ?? ""}
                                           error={pat.error} errors={pat.data?.errors} selected={pat.selected} select={pat.setSelected} focus={pat.focus} />
    : side === "elliott" ? <ElliottPanel symbol={symbol} tf={tf} onTf={(t) => onChange({ tf: t })} onClose={() => setSide(null)} data={ew.data} error={ew.error}
                                         hidden={ew.hidden} prefs={ewPrefs} setPrefs={setEwPrefs} focus={ew.focus} addDrawing={dr.addDrawing} />
    : side === "objects" ? <ObjectTree drawings={replaying ? dr.all : dr.everything} tf={tf} selected={dr.selected?.id ?? null} also={dr.also} select={dr.select} setAlso={dr.setAlso}
                                       patchMany={dr.patchMany} removeMany={dr.removeMany} orderAs={dr.orderAs} clone={dr.clone}
                                       onSettings={(id) => dr.openSettings(id)} lockAll={drawPrefs.lockAll}
                                       specs={specs} labelOf={labelOf} onSpecs={drawPrefs.lockIndicators ? undefined : setSpecs} onClose={() => setSide(null)} />
    : side === "watchlist" ? <WatchlistPanel symbol={symbol} onOpen={(x) => onChange({ symbol: x })} onClose={() => setSide(null)} />
    : side === "hotlists" ? <HotlistsPanel onOpen={(x) => onChange({ symbol: x })} onClose={() => setSide(null)} />
    : side === "calendar" ? <CalendarPanel symbol={symbol} onOpen={(x) => onChange({ symbol: x })} onClose={() => setSide(null)} />
    : side === "research" ? <ResearchPanel symbol={symbol} initialTab={researchTab} onClose={() => setSide(null)} />
    : side === "plan" ? <PlanPanel symbol={symbol} selected={dr.selected ?? null} addPosition={dr.addPosition} onClose={() => setSide(null)} />
    : side === "details" ? <DetailsPanel symbol={symbol} onOpen={(x) => onScreen?.(x)} onClose={() => setSide(null)} />
    : side === "ai" ? <AIRangePanel symbol={symbol} tf={tf} handle={handle} selected={dr.selected} onClose={() => setSide(null)} />
    : side === "news" ? <NewsPanel symbol={symbol} onClose={() => setSide(null)} />
    : side === "notifications" ? <NotificationsPanel onClose={() => setSide(null)} />
    : side === "alerts" ? <AlertsPanel refresh={alertsN} onEdit={(a) => setAlertFor({ initial: a })} onOpen={(sym) => onChange({ symbol: sym })} onClose={() => setSide(null)} />
    : side === "tester" ? <StrategyTester specs={shownSpecs} results={strategies} labelOf={labelOf} onClose={() => setSide(null)} />
    : side === "data" ? <DataWindow handle={handle} specs={shownSpecs} values={values} tables={tables} labelOf={labelOf} onClose={() => setSide(null)} />
    : side === "help" ? <HelpPanel onClose={() => setSide(null)} />
    : null;
  const sidePanel = active && sideEl && panel ? createPortal(<>{today}{panel}</>, sideEl) : null;

  return (
    <div className="flex min-h-0 min-w-0 flex-col" onPointerDownCapture={active ? undefined : onActivate} aria-label={`Chart ${index + 1}`}
         style={grid > 1 ? { outline: active ? "2px solid rgba(var(--accent-gold-rgb),0.6)" : "1px solid var(--border-subtle)", outlineOffset: -1 } : undefined}>
      <ChartWorkspace compact={grid > 1} symbol={symbol} tf={tf} onHandle={setHandle} type={cell.type} adj={adj} scale={scale} settings={settings}
                      onScaleChange={(p: Partial<ScaleState>) => onChange({ scale: { ...scale, ...p } })} onScaleMenu={onScaleMenu}
                      replayT={replayT} onCandles={active ? onCandles : undefined}
                      nav={active ? nav : null} legendExtra={legendExtra} typeOpts={cell.typeOpts} onTypeOpts={(o) => onChange({ typeOpts: o })}
                      onUserHover={syncCrosshair ? (t) => bus.forEach((fn) => fn({ t, from: index })) : undefined}
                      daylight={daylight} ohlcEl={active && grid === 1 ? ohlcEl : null} legendTop={legendTop} onMeta={active ? onMeta : undefined} />
      {controls}{sub}{sidePanel}
      {active && chartMenu && (
        <ChartMenu anchor={handle?.chart.chartElement() ?? null} at={chartMenu} symbol={symbol} drawings={dr.count} indicators={specs.length}
                   onClose={() => setChartMenu(null)}
                   onReset={() => { if (handle) { handle.chart.timeScale().setVisibleLogicalRange({ from: Math.max(0, handle.candles.length - 150), to: handle.candles.length + 5 }); onChange({ scale: { ...scale, auto: true, lockRatio: false } }); } }}
                   onAlert={(p) => { setAlertPrice(p); setAlertFor({}); }} onObjects={() => setSide("objects")} onData={() => setSide("data")}
                   onRemoveDrawings={() => dr.removeAll(drawPrefs.removeLocked)} onRemoveIndicators={() => { if (!drawPrefs.lockIndicators) setSpecs([]); }}
                   onSettings={() => onOpenSettings?.()} onPaste={dr.paste} canPaste={dr.canPaste()} />
      )}
      {active && picked && specs.find((x) => x.key === picked.key) && (() => {
        const sp = specs.find((x) => x.key === picked.key)!;
        const locked = drawPrefs.lockIndicators;
        return <ItemToolbar anchor={handle?.chart.chartElement() ?? null} x={picked.x} y={picked.y} title={specLabel(sp)} onClose={() => setPicked(null)} actions={[
          { label: "Settings", icon: Icon.settings, onClick: () => { setEditing(sp.key); setPicked(null); }, disabled: locked },
          { label: sp.visible ? "Hide" : "Show", icon: sp.visible ? Icon.eye : Icon.eyeOff, onClick: () => setSpecs(specs.map((x) => (x.key === sp.key ? { ...x, visible: !x.visible } : x))) },
          { label: "Remove indicator", icon: Icon.trash, danger: true, disabled: locked, onClick: () => { setSpecs(specs.filter((x) => x.key !== sp.key)); setPicked(null); } },
        ]} />;
      })()}
      {quick}
      {active && dr.selected && dr.menuAt && !dr.settingsFor && (
        <DrawingMenu d={dr.selected} at={dr.menuAt} anchor={handle?.chart.chartElement() ?? null} count={1 + dr.also.length} lockAll={drawPrefs.lockAll} onClose={dr.closeMenu}
                     onOrder={(o) => dr.reorder(dr.selected!.id, o)} onClone={dr.clone} onCopy={dr.copy} onLock={() => many((d) => ({ ...d, locked: !dr.selected!.locked }))} onHide={() => many((d) => patchStyle(d, { hidden: true }))}
                     onRemove={dr.remove} onTree={() => setSide("objects")} onSettings={() => dr.openSettings(dr.selected!.id)} />
      )}
      {handle && dr.paneLines.length > 0 && createPortal(
        <div aria-hidden className="pointer-events-none" data-pane-vlines style={{ position: "absolute", inset: 0, zIndex: 3 }}>
          {dr.paneLines.map((l, i) => <div key={i} data-pane-vline style={{ position: "absolute", left: l.x - l.width / 2, top: l.top, height: l.height, width: 0,
                                                                            borderLeft: `${l.width}px ${l.dash} ${l.color}` }} />)}
        </div>, handle.chart.chartElement())}
      {dr.settingsFor && (
        <DrawingSettings key={dr.settingsFor.id} drawing={dr.settingsFor} tf={tf} onPreview={dr.preview} screen={dr.screen}
                         onApply={(d) => dr.applySettings(d)} onCancel={() => dr.openSettings(null)} defaultLook={defaultLook(dr.settingsFor.kind)}
                         templates={{ templates: store.templates[dr.settingsFor.kind] ?? {}, onDelete: (n) => setStore((s) => dropTemplate(s, dr.settingsFor!.kind, n)),
                                      onSave: (n, look) => setStore((s) => saveTemplate(s, dr.settingsFor!.kind, n, look)) }} />
      )}
      {editing && specs.find((x) => x.key === editing) && (
        <IndicatorSettings spec={specs.find((x) => x.key === editing)!} item={catalog.find((c) => c.id === specs.find((x) => x.key === editing)!.id)}
                           others={specs.filter((x) => x.key !== editing)} labelOf={labelOf}
                           onChange={(n) => setSpecs(specs.map((x) => (x.key === n.key ? n : x)))} onClose={() => setEditing(null)} />
      )}
      {alertFor && <AlertDialog symbol={symbol} tf={tf} specs={shownSpecs.filter((x) => x.visible)} drawings={dr.all} labelOf={labelOf} lastClose={alertPrice ?? handle?.candles[handle.candles.length - 1]?.c}
                                initial={alertFor.initial} drawingId={alertFor.drawingId} onClose={() => { setAlertFor(null); setAlertPrice(null); }} onSaved={() => { setAlertsN((n) => n + 1); setSide("alerts"); }} />}
      {compareOpen && <CompareDialog primary={compare} overlays={overlays} onPrimary={(s) => onChange({ compare: s })} sectorIndex={daylight && cmp.available ? sectorIndex : null}
                                     onOverlays={(o) => onChange({ overlays: o })} onClose={() => setCompareOpen(false)} />}
    </div>
  );
}
