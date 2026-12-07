// One chart of the layout: its candles, indicators, drawings, comparison, patterns, events and screener signals. The
// active cell puts its own controls in the shell's bars and its side panel beside the grid (portals), and answers the
// shell's commands (tool, undo, redo, screenshot, reset), so every chart keeps its own state.
import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import type { Time, UTCTimestamp } from "lightweight-charts";
import { ChartWorkspace, when, type Nav } from "../ChartWorkspace";
import { DEFAULT_SCALE, getCatalog, getSector, isIndex, isIntraday, type CatalogItem, type CellState, type ChartCandle,
  type ChartSettings, type IndicatorSpec, type ScaleState, type SourceRef } from "../chartApi";
import { useChartContext } from "../context/useChartContext";
import { isConstructed } from "../engine/transforms";
import { DrawingBar } from "../drawings/DrawingBar";
import type { DrawKind } from "../drawings/DrawingsPrimitive";
import { ObjectTree } from "../drawings/ObjectTree";
import { NEED, useDrawings, type DrawPrefs } from "../drawings/useDrawings";
import type { RemoveWhat } from "../shell/LeftRail";
import type { ChartHandle } from "../engine/ChartView";
import { AlertDialog } from "../alerts/AlertDialog";
import { AlertsPanel } from "../alerts/AlertsPanel";
import type { ChartAlert } from "../chartApi";
import { DataWindow } from "../indicators/DataWindow";
import { StrategyTester } from "../indicators/StrategyTester";
import { AIRangePanel } from "../panels/AIRangePanel";
import { DetailsPanel } from "../screens/FundamentalScreens";
import { CalendarPanel, HotlistsPanel, NewsPanel, NotificationsPanel, WatchlistPanel } from "../panels/MarketPanels";
import { IndicatorMenu } from "../indicators/IndicatorMenu";
import { IndicatorSettings, shownOn } from "../indicators/IndicatorSettings";
import { useIndicatorLayer } from "../indicators/useIndicatorLayer";
import { MtfPanel } from "../MtfPanel";
import { PatternsPanel } from "../patterns/PatternsPanel";
import { usePatterns, type PatternPrefs } from "../patterns/usePatterns";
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
  const params = spec.id === "script" ? "" : Object.values(spec.params).map((v) => (typeof v === "object" ? `on ${labelOf((v as SourceRef).study)}` : String(v))).join(", ");
  const valueAt = (m: Map<number, number>) => (t !== null ? m.get(t) : [...m.values()].pop());
  return (
    <div className="flex flex-wrap items-center gap-1 pointer-events-auto group" aria-label={`Indicator ${label}`}>
      <span style={{ color: spec.visible ? spec.color : "var(--text-dim)" }}>{label}{params ? ` ${params}` : ""}</span>
      {showValues && spec.visible && values && Object.entries(values).slice(0, 4).map(([n, m]) => <span key={n} className="tabular-nums" style={{ color: spec.color }}>{fmtV(valueAt(m))}</span>)}
      {showValues && spec.visible && table && <span className="tabular-nums" style={{ color: spec.color }}>{table.slice(0, 8).map(([k, v]) => `${k} ${v}`).join(" · ")}</span>}
      {!locked && <span className="flex gap-0.5 opacity-60 group-hover:opacity-100">
        <button aria-label={spec.visible ? `Hide ${label}` : `Show ${label}`} title={spec.visible ? "Hide" : "Show"} onClick={() => onChange({ ...spec, visible: !spec.visible })} className="scale-75">{spec.visible ? <Icon.eye /> : <Icon.eyeOff />}</button>
        <button aria-label={`Settings for ${label}`} title="Settings" onClick={onSettings} className="scale-75"><Icon.settings /></button>
        <button aria-label={`Remove ${label}`} title="Remove" onClick={onRemove} className="scale-75"><Icon.close /></button>
      </span>}
    </div>
  );
}

function screenshot(h: ChartHandle, symbol: string, tf: string) {
  const shot = h.chart.takeScreenshot(true, false);
  const c = document.createElement("canvas");
  c.width = shot.width; c.height = shot.height + 28;
  const g = c.getContext("2d");
  if (!g) return;
  g.fillStyle = getComputedStyle(document.body).backgroundColor || "#0b1220"; g.fillRect(0, 0, c.width, c.height);
  g.drawImage(shot, 0, 28);
  const last = h.candles[h.candles.length - 1];
  g.fillStyle = getComputedStyle(document.body).color || "#e2e8f0"; g.font = "14px sans-serif";
  g.fillText(`${symbol.replace(/^IDX:/, "")} · ${tf} · NSE${last ? ` · ${when(last.t, tf)} · close ${last.c}` : ""}`, 10, 19);
  const a = document.createElement("a");
  a.href = c.toDataURL("image/png");
  a.download = `${symbol.replace(/[^A-Za-z0-9]+/g, "_")}_${tf}_${new Date().toISOString().slice(0, 10)}.png`;
  a.click();
}

interface Props {
  index: number; cell: CellState; active: boolean; grid: number;
  onActivate: () => void; onChange: (patch: Partial<CellState>) => void;
  side: Side; setSide: (s: Side) => void; prefs: PatternPrefs; setPrefs: (p: PatternPrefs) => void;
  barEl: HTMLElement | null; subEl: HTMLElement | null; sideEl: HTMLElement | null;
  replayT: number | null; onCandles: (c: ChartCandle[]) => void; picking: boolean; onPick: (t: number) => void;
  bus: CrosshairBus; syncCrosshair: boolean; cmd: CmdBus; settings: ChartSettings;
  onAction: (cell: number) => void; nav: Nav | null; onToolChange: (t: DrawKind | null) => void;
  onScaleMenu: (x: number, y: number) => void; drawPrefs: DrawPrefs; onDrawCount: (n: number) => void; onScreen?: (s: string) => void;
}

export function ChartCell({ index, cell, active, grid, onActivate, onChange, side, setSide, prefs, setPrefs, barEl, subEl, sideEl,
                            replayT, onCandles, picking, onPick, bus, syncCrosshair, cmd, settings, onAction, nav, onToolChange, onScaleMenu, drawPrefs, onDrawCount, onScreen }: Props) {
  const { symbol, tf, specs, compare } = cell;
  const adj = !!cell.adj && !isIndex(symbol);
  const scale = cell.scale ?? DEFAULT_SCALE;
  const overlays = cell.overlays ?? [];
  const [handle, setHandle] = useState<ChartHandle | null>(null);
  const built = isConstructed(cell.type);       // W2: price-built types draw no indicators, comparisons or markers
  // hidden by the Hide menu, or not shown on this interval (W5 visibility)
  const shownSpecs = built ? [] : specs.map((s) => (drawPrefs.hideIndicators || !shownOn(s, tf) ? { ...s, visible: false } : s));
  const { errors, values, tables, strategies } = useIndicatorLayer(handle, symbol, tf, shownSpecs, adj, replayT);
  const [editing, setEditing] = useState<string | null>(null);
  const [alertFor, setAlertFor] = useState<{ initial?: ChartAlert; drawingId?: string } | null>(null);
  const [alertsN, setAlertsN] = useState(0);
  const replaying = replayT !== null;              // W8: every chart in the layout follows the replay
  const catalog = useCatalog();
  // "snap to indicators": the price-pane indicator values on the candle under the pointer
  const priceLines = (t: number) => specs.filter((s) => s.visible && catalog.find((c) => c.id === s.id)?.pane === "price")
    .flatMap((s) => Object.values(values[s.key] ?? {}).map((m) => m.get(t))).filter((v): v is number => v !== undefined);
  const dr = useDrawings(handle, symbol, tf, replaying ? replayT : null, () => onAction(index), isConstructed(cell.type), drawPrefs, priceLines);
  useEffect(() => { if (active) onToolChange(dr.tool); }, [dr.tool, active]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (active) onDrawCount(dr.count); }, [dr.count, active]);   // eslint-disable-line react-hooks/exhaustive-deps
  const cmp = useCompare(handle, symbol, tf, built ? null : compare);
  const ov = useOverlays(handle, symbol, tf, built ? [] : overlays);
  const pat = usePatterns(handle, symbol, tf, active && side === "patterns" && !built, prefs, adj);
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
        const ts = handle.chart.timeScale(), r = ts.getVisibleLogicalRange();
        if (r) { const w = r.to - r.from; ts.setVisibleLogicalRange({ from: r.from - w / 2, to: r.to + w / 2 }); }
      }
      else if (c.type === "reset" && handle) {
        handle.chart.timeScale().setVisibleLogicalRange({ from: Math.max(0, handle.candles.length - 150), to: handle.candles.length + 5 });
        onChange({ scale: { ...scale, auto: true, lockRatio: false } });
      } else if (c.type === "screenshot" && handle) screenshot(handle, symbol, tf);
    };
    cmd.add(fn);
    return () => { cmd.delete(fn); };
  });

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
        {settings.status?.signals !== false && ctx.chips.length > 0 && (
          <div className="flex flex-wrap gap-1 mt-0.5" aria-label="Screener signals">
            {ctx.chips.map((c) => <span key={c.text} title={c.title} className="px-1 rounded pointer-events-auto" style={{ color: DIR[c.dir] ?? DIR.neutral, border: `1px solid ${DIR[c.dir] ?? DIR.neutral}` }}>{c.text}</span>)}
          </div>
        )}
        {evs.map((e) => <div key={e.kind + e.date} style={{ color: EV[e.kind] }}>{e.kind} · {e.date} · {e.text}</div>)}
        {ctx.next && <div style={{ color: "var(--text-dim)" }}>Next results: {ctx.next.date}</div>}
      </>
    );
  };

  const controls = active && barEl ? createPortal(<>
    <IndicatorMenu specs={specs} onChange={setSpecs} errors={errors} intraday={intraday} />
    <button className="stage-pill flex items-center gap-1" onClick={() => setCompareOpen(true)} title="Compare with a stock or NSE index" aria-label="Compare">
      <Icon.plus />{compare ? `vs ${compare.replace(/^IDX:/, "")}${overlays.length ? ` +${overlays.length}` : ""}` : "Compare"}
    </button>
    {sectorIndex && !compare && cmp.available && <button className="stage-pill text-xs" onClick={() => onChange({ compare: sectorIndex })} title="Compare with this stock's NSE sector index">vs {sectorIndex}</button>}
  </>, barEl) : null;

  const need = dr.tool ? NEED[dr.tool] : undefined;
  const sub = active && subEl && (dr.selected || dr.note || dr.tool) ? createPortal(<>
    {dr.tool && <span className="text-xs" style={{ color: "var(--text-dim)" }}>
      {dr.tool === "zoom" ? "Drag over the candles to zoom in" : need === 0 ? "Press and drag to draw" : need === -1 ? "Click each point · double-click or Enter to finish" : `Click ${need ?? 2} point${need === 1 ? "" : "s"}`} · Esc cancels{drawPrefs.stay ? " · stays in drawing mode" : ""}
    </span>}
    {dr.selected && <DrawingBar selected={dr.selected} update={dr.update} remove={dr.remove} tf={tf} reorder={(d) => dr.reorder(dr.selected!.id, d)}
                                onAlert={() => setAlertFor({ drawingId: dr.selected!.id })} />}
    {dr.note && <button className="text-xs" style={{ color: "var(--accent-red)" }} onClick={dr.clearNote}>{dr.note} ✕</button>}
  </>, subEl) : null;

  const today = replaying && (side === "mtf" || side === "sector")
    ? <p className="px-3 py-1 text-xs" style={{ color: "var(--accent-gold-bright)" }}>Replay: this panel shows today's reading, not the replay date's.</p> : null;
  const panel = side === "mtf" ? <MtfPanel symbol={symbol} tf={tf} onTf={(t) => onChange({ tf: t })} onClose={() => setSide(null)} />
    : side === "sector" ? <SectorPanel symbol={symbol} onSymbol={(s) => onChange({ symbol: s })} onClose={() => setSide(null)} />
    : side === "patterns" ? <PatternsPanel tf={tf} intraday={intraday} prefs={prefs} setPrefs={setPrefs} onClose={() => setSide(null)}
                                           all={pat.data?.candlestick ?? []} candles={pat.candles} charts={pat.charts} note={pat.data?.note ?? ""}
                                           error={pat.error} errors={pat.data?.errors} selected={pat.selected} select={pat.setSelected} focus={pat.focus} />
    : side === "objects" ? <ObjectTree drawings={dr.all} selected={dr.selected?.id ?? null} select={dr.select} patch={dr.patchOne} reorder={dr.reorder}
                                       remove={dr.removeOne} lockAll={drawPrefs.lockAll}
                                       specs={specs} labelOf={labelOf} onSpecs={drawPrefs.lockIndicators ? undefined : setSpecs} onClose={() => setSide(null)} />
    : side === "watchlist" ? <WatchlistPanel symbol={symbol} onOpen={(x) => onChange({ symbol: x })} onClose={() => setSide(null)} />
    : side === "hotlists" ? <HotlistsPanel onOpen={(x) => onChange({ symbol: x })} onClose={() => setSide(null)} />
    : side === "calendar" ? <CalendarPanel symbol={symbol} onOpen={(x) => onChange({ symbol: x })} onClose={() => setSide(null)} />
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
                      onUserHover={syncCrosshair ? (t) => bus.forEach((fn) => fn({ t, from: index })) : undefined} />
      {controls}{sub}{sidePanel}
      {editing && specs.find((x) => x.key === editing) && (
        <IndicatorSettings spec={specs.find((x) => x.key === editing)!} item={catalog.find((c) => c.id === specs.find((x) => x.key === editing)!.id)}
                           others={specs.filter((x) => x.key !== editing)} labelOf={labelOf}
                           onChange={(n) => setSpecs(specs.map((x) => (x.key === n.key ? n : x)))} onClose={() => setEditing(null)} />
      )}
      {alertFor && <AlertDialog symbol={symbol} tf={tf} specs={shownSpecs.filter((x) => x.visible)} drawings={dr.all} labelOf={labelOf} lastClose={handle?.candles[handle.candles.length - 1]?.c}
                                initial={alertFor.initial} drawingId={alertFor.drawingId} onClose={() => setAlertFor(null)} onSaved={() => { setAlertsN((n) => n + 1); setSide("alerts"); }} />}
      {compareOpen && <CompareDialog primary={compare} overlays={overlays} onPrimary={(s) => onChange({ compare: s })}
                                     onOverlays={(o) => onChange({ overlays: o })} onClose={() => setCompareOpen(false)} />}
    </div>
  );
}
