// Drawing and measuring on the chart (W3): place points with the chosen tool (tools.ts), select, move, resize, edit,
// delete; pointer modes (cross, dot, arrow, demonstration, eraser), magnet (weak, strong, indicators), stay in drawing
// mode, lock / hide / remove, order, undo and redo. Every drawing is saved per user (PUT with its version; a change
// from another tab reloads the list).
import { useCallback, useEffect, useRef, useState } from "react";
import type { UTCTimestamp } from "lightweight-charts";
import { deleteDrawing, listDrawings, saveDrawing, type ChartTf } from "../chartApi";
import type { ChartHandle } from "../engine/ChartView";
import { DrawingsPrimitive, RULER, envFor, screenPoints, type DrawKind, type Drawing } from "./DrawingsPrimitive";
import { makeMapper, type Pt } from "./geometry";
import { TOOLS, type XY } from "./tools";
import { newLevelStyle } from "./levels";
import { newGannStyle } from "./gann";
import { constrain, dragPoints, freePoint, inScope as scopeOf, pickAt, pickInside, pickable, snapPoint, visibleDrawings } from "./interaction";
import { DEFAULT_COLOR, KIND_COLORS } from "./settings";
import { makeSaveQueue } from "./saveQueue";
import { FREEHAND, simplifyStroke } from "./stroke";
import { EMPTY_STORE, copyOf, groupOf, isPinned, lookOf, patchStyle, restack, withLook, zFor, type DrawStore, type Look, type Order } from "./workflow";

export type PointerMode = "cross" | "dot" | "arrow" | "demo" | "eraser";
export interface DrawPrefs { mode: PointerMode; magnet: "off" | "weak" | "strong"; snapIndicators: boolean; stay: boolean; lockAll: boolean;
  lockIndicators: boolean; hideDrawings: boolean; hideIndicators: boolean; hidePositions: boolean; removeLocked: boolean }
export const DEFAULT_PREFS: DrawPrefs = { mode: "cross", magnet: "off", snapIndicators: false, stay: false, lockAll: false, lockIndicators: false,
  hideDrawings: false, hideIndicators: false, hidePositions: false, removeLocked: false };
/** Kinds that place a fixed number of points (the rest: 0 = drag, -1 = until double-click or Enter). */
export const NEED: Record<string, number> = Object.fromEntries(Object.values(TOOLS).map((t) => [t.kind, t.need]));
export const POSITION_KINDS = ["long_position", "short_position"];

/** The clipboard for drawings: shared by every chart in the window, and kept for the next page load. */
const CLIP_KEY = "chart_drawing_clipboard_v1";
const readClip = (): Drawing[] => { try { return JSON.parse(localStorage.getItem(CLIP_KEY) ?? "[]"); } catch { return []; } };
interface Step { before: Drawing | null; after: Drawing | null }
const MERGE_MS = 900;
/** What an edit changed: quick edits of the same thing (a slider being dragged) are one undo step. */
const changedKeys = (a: Drawing, b: Drawing) => {
  const x = { ...a, ...a.style, style: 0, version: 0 } as Record<string, unknown>, y = { ...b, ...b.style, style: 0, version: 0 } as Record<string, unknown>;
  return a.id + ":" + [...new Set([...Object.keys(x), ...Object.keys(y)])].filter((k) => JSON.stringify(x[k]) !== JSON.stringify(y[k])).sort().join(",");
};

const uuid = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2)}`);

export function useDrawings(handle: ChartHandle | null, symbol: string, tf: ChartTf, cutoff: number | null = null, onRecord?: () => void, hideAll = false,
                            prefs: DrawPrefs = DEFAULT_PREFS, indicatorLines: (t: number) => number[] = () => [],
                            store: DrawStore = EMPTY_STORE, onLook?: (kind: string, look: Look) => void, active = true) {
  const storeRef = useRef(store); storeRef.current = store;
  const lookCb = useRef(onLook); lookCb.current = onLook;
  const activeRef = useRef(active); activeRef.current = active;
  const recordCb = useRef(onRecord);
  recordCb.current = onRecord;
  const prim = useRef(new DrawingsPrimitive());
  const [all, setAll] = useState<Drawing[]>([]);
  const [tool, setTool] = useState<DrawKind | null>(null);
  const [drafting, setDrafting] = useState(false);                    // a drawing has its first point: menus let clicks through to the chart
  useEffect(() => setDrafting(false), [tool]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [also, setAlso] = useState<string[]>([]);                      // more drawings picked with ⌘ / Ctrl or in the object tree
  const [menuAt, setMenuAt] = useState<{ x: number; y: number } | null>(null);   // a drawing's right-click menu
  const [clickAt, setClickAt] = useState<{ x: number; y: number; at: number } | null>(null);   // where a drawing was picked
  const [settingsId, setSettingsId] = useState<string | null>(null);   // the drawing whose settings dialog is open (D2)
  const [preview, setPreview] = useState<Drawing | null>(null);         // the dialog's unsaved changes, drawn live
  const stockId = useRef<string>("");
  const prefsRef = useRef(prefs);
  prefsRef.current = prefs;
  const linesRef = useRef(indicatorLines);
  linesRef.current = indicatorLines;
  const ref = useRef({ all, tool, selectedId, tf, also });
  ref.current = { all, tool, selectedId, tf, also };

  // undo / redo: each change is (before, after); undo puts `before` back (null = the drawing did not exist)
  // one entry is one thing the person did, however many drawings it touched
  const past = useRef<Step[][]>([]);
  const future = useRef<Step[][]>([]);
  const [histN, setHistN] = useState(0);
  const recordAll = useCallback((steps: Step[]) => {
    if (!steps.length) return;
    past.current.push(steps); if (past.current.length > 100) past.current.shift();
    future.current = []; setHistN((n) => n + 1); recordCb.current?.();
  }, []);
  const record = useCallback((before: Drawing | null, after: Drawing | null) => recordAll([{ before, after }]), [recordAll]);

  const reloadRef = useRef<() => void>(() => {});
  const queue = useRef<ReturnType<typeof makeSaveQueue>>();
  queue.current ??= makeSaveQueue({
    save: saveDrawing, drop: deleteDrawing,
    saved: (id, version) => setAll((cur) => cur.map((x) => (x.id === id ? { ...x, version } : x))),   // only the version: a newer edit may be on screen
    failed: () => { setNote("This drawing could not be saved, or changed in another tab; reloaded."); reloadRef.current(); },
  });
  const reload = useCallback(() => listDrawings(symbol).then((r) => { stockId.current = r.stock_id; queue.current!.reset(r.drawings); setAll(r.drawings); }).catch(() => setAll([])), [symbol]);
  reloadRef.current = reload;
  useEffect(() => { setSelectedId(null); setAlso([]); setTool(null); past.current = []; future.current = []; setHistN(0); reload(); }, [reload]);

  // replay (`cutoff`): a drawing that starts after the replay point is not shown yet
  // hideAll: price-built chart types (W2), where a drawing's time position has no meaning; prefs.hideDrawings: Hide menu
  const inScope = scopeOf(all, tf, cutoff);
  const shownAll = visibleDrawings(inScope, { hideAll, hideDrawings: prefs.hideDrawings, hidePositions: prefs.hidePositions }, POSITION_KINDS);
  const visible = preview ? shownAll.map((d) => (d.id === preview.id ? preview : d)) : shownAll;
  const persist = useCallback((d: Drawing) => queue.current!.put(d), []);
  /** R9: the Plan panel's "Draw on chart": a long or short position from the last candle, 10 bars wide, with the
   *  plan's capital and risk in its settings (theoretical, never an order). One undo step. */
  const addPosition = useCallback((p: { dir: 1 | -1; entry: number; stop: number; target: number; style: Record<string, unknown> }) => {
    const cs = prim.current.state.candles;
    if (!cs.length || !stockId.current) return null;
    const t0 = cs[cs.length - 1].t, step = cs.length > 1 ? cs[cs.length - 1].t - cs[cs.length - 2].t : 86400, end = t0 + step * 10;
    const kind = p.dir > 0 ? "long_position" : "short_position";
    const d: Drawing = { id: uuid(), stock_id: stockId.current, tf_scope: "all", kind,
      points: [{ t: t0, p: p.entry }, { t: end, p: p.target }, { t: end, p: p.stop }, { t: end, p: p.entry }],
      style: { color: TOOLS[kind]?.color ?? DEFAULT_COLOR, width: 1.5, ...p.style } as Drawing["style"], text: null, locked: false, version: 0 };
    setAll((cur) => [...cur, d]); setSelectedId(d.id); record(null, d); persist(d);
    return d.id;
  }, [persist, record]);
  /** E4: the Elliott panel's "Draw on chart": an ordinary drawing of any kind from given points (the wave pattern and
   *  its Fibonacci tool), with the tool's default colour and level set. One undo step each; null while loading. */
  const addDrawing = useCallback((p: { kind: string; points: Pt[]; text?: string | null }) => {
    if (!stockId.current || !TOOLS[p.kind] || p.points.length < 2) return null;
    const lv = newLevelStyle(p.kind) ?? newGannStyle(p.kind);
    const d: Drawing = { id: uuid(), stock_id: stockId.current, tf_scope: "all", kind: p.kind, points: p.points,
      style: { color: TOOLS[p.kind]?.color ?? DEFAULT_COLOR, width: 1.5, ...(lv ?? {}) } as Drawing["style"], text: p.text ?? null, locked: false, version: 0 };
    setAll((cur) => [...cur, d]); setSelectedId(d.id); record(null, d); persist(d);
    return d.id;
  }, [persist, record]);

  // vertical lines through every pane (D4): the price pane draws its own; the panes below get these overlay lines,
  // placed by the same time → x and refreshed on every scroll, zoom or resize
  const [paneLines, setPaneLines] = useState<{ x: number; top: number; height: number; color: string; width: number; dash: string }[]>([]);
  const visRef = useRef<Drawing[]>([]);
  useEffect(() => {
    if (!handle) return;
    const chart = handle.chart, ts = chart.timeScale();
    // the overlay lines are placed inside the chart's own element (x = the time scale's coordinate)
    if (!chart.chartElement().style.position) chart.chartElement().style.position = "relative";
    const calc = () => {
      const m = prim.current.state.mapper, panes = chart.panes();
      if (!m || panes.length < 2) { setPaneLines((cur) => (cur.length ? [] : cur)); return; }
      const top = panes[0].getHeight() + 1, height = panes.slice(1).reduce((a, p) => a + p.getHeight() + 1, 0) - 1;
      const out = visRef.current.filter((d) => (d.kind === "vline" || d.kind === "crossline") && !d.style.hidden && (d.style as { extendPanes?: boolean }).extendPanes !== false && d.points[0])
        .map((d) => {
          const x = m.toX(d.points[0].t), s = d.style as { lineStyle?: string; dash?: boolean; opacity?: number };
          const ls = s.lineStyle ?? (s.dash ? "dashed" : "solid");
          return x === null || x < 0 || x > ts.width() ? null : { x, top, height, color: d.style.color, width: d.style.width ?? 1.5, dash: ls === "solid" ? "solid" : ls };
        }).filter((v): v is NonNullable<typeof v> => v !== null);
      setPaneLines((cur) => (JSON.stringify(cur) === JSON.stringify(out) ? cur : out));
    };
    const onRange = () => requestAnimationFrame(calc);
    ts.subscribeVisibleLogicalRangeChange(onRange);
    const ro = new ResizeObserver(onRange); ro.observe(chart.chartElement());
    const id = window.setInterval(calc, 500);                    // panes added or removed by indicators
    calc();
    return () => { ts.unsubscribeVisibleLogicalRangeChange(onRange); ro.disconnect(); window.clearInterval(id); };
  }, [handle?.chart]);   // eslint-disable-line react-hooks/exhaustive-deps

  // attach the renderer to the price series; keep its candle data and mapper current
  useEffect(() => {
    if (!handle) return;
    const p = prim.current;
    handle.main.attachPrimitive(p);
    return () => { try { handle.main.detachPrimitive(p); } catch { /* series gone */ } };
  }, [handle?.main]);
  useEffect(() => {
    if (!handle) return;
    prim.current.update({ candles: handle.candles, mapper: makeMapper(handle.chart, handle.main, handle.candles.map((c) => c.t)) });
  }, [handle, handle?.candles]);
  useEffect(() => { prim.current.update({ drawings: visible, selected: selectedId, also }); visRef.current = visible; });
  useEffect(() => { if (!selectedId) setAlso((c) => (c.length ? [] : c)); }, [selectedId]);
  const cursorRef = useRef("");
  const zooms = useRef<{ from: number; to: number }[]>([]);             // where each zoom-in box started, to go back exactly

  // the pointer: cross (crosshair lines), dot, arrow, demonstration, eraser
  useEffect(() => {
    if (!handle) return;
    const el = handle.chart.chartElement();
    const dot = "url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='12' height='12'><circle cx='6' cy='6' r='3' fill='%23f5b942'/></svg>\") 6 6, auto";
    const eraser = "url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='18' height='18'><rect x='3' y='7' width='12' height='7' rx='2' fill='%23ef4444' transform='rotate(-30 9 10)'/></svg>\") 9 9, auto";
    const m = prefs.mode;
    cursorRef.current = tool ? "crosshair" : m === "dot" || m === "demo" ? dot : m === "arrow" ? "default" : m === "eraser" ? eraser : "";
    el.style.cursor = cursorRef.current;
    const lines = m === "cross" || !!tool;
    handle.chart.applyOptions({ crosshair: { vertLine: { visible: lines, labelVisible: true }, horzLine: { visible: lines, labelVisible: true } } });
  }, [handle?.chart, prefs.mode, tool]);   // eslint-disable-line react-hooks/exhaustive-deps

  // pointer handling on the chart element (capture phase: the chart does not pan while a drawing is being made or moved)
  useEffect(() => {
    if (!handle) return;
    const el = handle.chart.chartElement(), chart = handle.chart;
    let draft: Drawing | null = null, fixed: Pt[] = [];
    // `rest`: the other selected drawings, which move with the one being dragged
    let drag: { d: Drawing; handle: number | null; x: number; y: number; orig: Pt[]; rest: Drawing[] } | null = null;
    let press: number | undefined;
    let ruler = false;                                              // a finished measurement is on screen until the next click
    let hoverRaf = 0;
    let tap: { id: string; x: number; y: number } | null = null;   // a press inside an unselected filled shape: a click selects it, a drag pans
    const clearRuler = () => { ruler = false; draft = null; fixed = []; prim.current.update({ draft: null }); };
    const pos = (e: PointerEvent | MouseEvent) => { const r = el.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };
    const paneH = () => chart.panes()[0]?.getHeight() ?? 0;
    const inPane = (x: number, y: number) => x < chart.timeScale().width() && y < paneH();
    const mapper = () => prim.current.state.mapper;
    const env = () => envFor(prim.current.state, chart.timeScale().width(), paneH(), () => prim.current.update({}));
    const xyOf = (d: Drawing): XY[] => { const e = env(); return e ? screenPoints(d, e).filter((p): p is XY => p !== null) : []; };
    /** What can be picked is what is on screen: not drawings hidden by the Hide menu, or later than the replay point. */
    const live = () => pickable(prim.current.state.drawings, ref.current.tf);
    /** The candle time and price under the pointer, snapped by the magnet: weak within 14 px, strong always; to
     *  open/high/low/close of the candle there, or to an indicator line when that is on. */
    const pt = (x: number, y: number): Pt | null => snapPoint(mapper(), x, y, prefsRef.current, prim.current.state.candles, linesRef.current);
    const hold = (on: boolean) => chart.applyOptions({ handleScroll: !on, handleScale: !on });
    const finish = (d: Drawing) => {
      draft = null; fixed = []; setDrafting(false);
      prim.current.update({ draft: null });
      const def = TOOLS[d.kind];
      if (def?.build) {
        const m = mapper(), W = chart.timeScale().width(), H = paneH();
        const p0 = m?.fromY(0), p1 = m?.fromY(100), lr = chart.timeScale().getVisibleLogicalRange();
        const screen = p0 != null && p1 != null && lr && W > 0 ? { pricePerPx: Math.abs(p0 - p1) / 100, W, H, barsPerPx: (lr.to - lr.from) / W } : undefined;
        d = { ...d, points: def.build(d.points, { candles: prim.current.state.candles, screen }) };
      }
      if (FREEHAND.has(d.kind)) { const e2 = env(); if (e2) d = { ...d, points: simplifyStroke(d.points, e2.xy) }; }
      const lv = newLevelStyle(d.kind) ?? newGannStyle(d.kind);   // D5/D6: level and Gann tools start with TradingView's sets, editable in settings
      if (lv) d = { ...d, text: null, style: { ...d.style, ...lv, ...storeRef.current.last[d.kind] } as Drawing["style"] };
      if (d.kind === "zoom") {          // Zoom in: the box becomes the visible time range (nothing is saved)
        const [a, b] = [Math.min(d.points[0].t, d.points[1].t), Math.max(d.points[0].t, d.points[1].t)];
        hold(false); setTool(null);
        const now = chart.timeScale().getVisibleLogicalRange(); if (now && b > a) zooms.current.push({ from: now.from, to: now.to });
        if (b > a) try { chart.timeScale().setVisibleRange({ from: a as UTCTimestamp, to: b as UTCTimestamp }); } catch { /* outside the data */ }
        return;
      }
      setAll((cur) => [...cur, d]); setSelectedId(d.id); hold(false);
      if (!prefsRef.current.stay) setTool(null);
      record(null, d);
      persist(d);
    };
    const locked = (d: Drawing) => d.locked || prefsRef.current.lockAll;
    const remove1 = (d: Drawing) => { record(d, null); setAll((cur) => cur.filter((x) => x.id !== d.id)); setSelectedId(null); queue.current!.remove(d.id); };

    /** The ruler: two clicks measure, the next click anywhere clears it. Nothing is saved. */
    const rulerClick = (p: Pt) => {
      fixed.push(p);
      draft = { id: RULER, stock_id: "", tf_scope: "all", kind: "measure", points: fixed.length === 1 ? [p, p] : [...fixed], style: { color: DEFAULT_COLOR, width: 1 }, text: "", locked: false, version: 0 };
      prim.current.update({ draft });
      if (fixed.length === 2) { ruler = true; hold(false); if (!prefsRef.current.stay) setTool(null); }
    };

    const down = (e: PointerEvent) => {
      const { x, y } = pos(e);
      if (!inPane(x, y) || e.button !== 0) return;
      const m = mapper(); if (!m) return;
      if (ruler) { clearRuler(); if (!ref.current.tool) { e.preventDefault(); e.stopPropagation(); return; } }
      if (ref.current.tool === RULER || (draft?.id === RULER && !ref.current.tool)) {
        e.preventDefault(); e.stopPropagation(); hold(true);
        const p = pt(x, y); if (p) rulerClick(p);
        return;
      }
      const { tool: t, selectedId: sel, tf: tfNow } = ref.current;
      if (prefsRef.current.mode === "demo") prim.current.update({ ripples: [...prim.current.state.ripples, { x, y, at: performance.now() }] });
      if (t) {
        e.preventDefault(); e.stopPropagation(); hold(true);
        let p = FREEHAND.has(t) ? freePoint(m, x, y) : pt(x, y); if (!p) return;
        if (e.shiftKey && fixed.length >= 1) p = constrain(t, m, fixed[fixed.length - 1], p);   // Shift: 45° / square (D4)
        const def = TOOLS[t];
        const need = def?.need ?? 2;
        if (isPinned(t)) {                                          // text fixed to the window: where it was clicked, as a fraction of the pane
          return finish({ id: uuid(), stock_id: stockId.current, tf_scope: "all", kind: t, points: [{ t: x / chart.timeScale().width(), p: y / paneH() }],
                          style: { color: DEFAULT_COLOR, ...storeRef.current.last[t] } as Drawing["style"], text: TOOLS[t].text ?? null, locked: false, version: 0 });
        }
        if (!draft) draft = { id: uuid(), stock_id: stockId.current, tf_scope: t === "measure" || t === "date_range" || t === "price_range" ? tfNow : "all", kind: t, points: [],
                              // the look this tool had last (TradingView), over its default
                              style: { color: def?.color ?? (t === "measure" ? "#22c55e" : KIND_COLORS[t] ?? DEFAULT_COLOR), width: def?.width ?? 1.5, ...storeRef.current.last[t] } as Drawing["style"], text: def?.text ?? null, locked: false, version: 0 };
        if (need === 0) { setDrafting(true); fixed = [p]; draft.points = [p]; prim.current.update({ draft }); return; }
        // a polyline closes when the click lands on its first point (TradingView); the shape is then finished
        if (t === "polyline" && fixed.length >= 3) {
          const fx = m.toX(fixed[0].t), fy = m.toY(fixed[0].p);
          if (fx !== null && fy !== null && Math.hypot(fx - x, fy - y) < 9) return finish({ ...draft, points: [...fixed], style: { ...draft.style, closed: true } as Drawing["style"] });
        }
        fixed.push(p);
        if (need > 0 && fixed.length >= need) return finish({ ...draft, points: fixed });
        draft.points = [...fixed, p]; setDrafting(true);
        prim.current.update({ draft });
        return;
      }
      const vis = live();
      const e2 = env(); if (!e2) return;
      const edge = pickAt(vis, e2, xyOf, x, y), inside = edge ? undefined : pickInside(vis, e2, xyOf, x, y);
      const got = edge ?? (inside && (inside.id === sel || e.metaKey || e.ctrlKey) ? inside : undefined);
      tap = inside && !got ? { id: inside.id, x, y } : null;
      if (prefsRef.current.mode === "eraser") {
        if (got && !locked(got)) { e.preventDefault(); e.stopPropagation(); remove1(got); }
        return;
      }
      const selD = vis.find((d) => d.id === sel);
      if (selD && !locked(selD)) {
        const hIdx = isPinned(selD.kind) ? -1 : selD.points.findIndex((q) => { const qx = m.toX(q.t), qy = m.toY(q.p); return qx !== null && qy !== null && Math.hypot(qx - x, qy - y) < 8; });
        if (hIdx >= 0) { e.preventDefault(); e.stopPropagation(); hold(true); drag = { d: selD, handle: hIdx, x, y, orig: selD.points.map((q) => ({ ...q })), rest: [] }; return; }
      }
      // Shift on an empty part of the chart starts the ruler (TradingView)
      if (!got && e.shiftKey) { e.preventDefault(); e.stopPropagation(); hold(true); const p = pt(x, y); if (p) rulerClick(p); return; }
      // ⌘ / Ctrl adds a drawing to the selection, or takes it out
      if (got && (e.metaKey || e.ctrlKey) && sel && got.id !== sel) {
        e.preventDefault(); e.stopPropagation();
        setAlso((c) => (c.includes(got.id) ? c.filter((k) => k !== got.id) : [...c, got.id]));
        return;
      }
      if (got) {
        // a press on one of several selected drawings keeps them all (to drag together); any other press starts afresh
        const group = [sel, ...ref.current.also].filter((id): id is string => !!id), together = group.length > 1 && group.includes(got.id);
        setAlso(together ? group.filter((id) => id !== got.id) : []);
        setSelectedId(got.id);
        setClickAt({ x, y, at: performance.now() });
        if (!locked(got)) { e.preventDefault(); e.stopPropagation(); hold(true); drag = { d: got, handle: null, x, y, orig: got.points.map((q) => ({ ...q })), rest: together ? vis.filter((d) => d.id !== got.id && group.includes(d.id) && !locked(d)) : [] }; }
      } else {
        setSelectedId(null);
        // values tooltip on long press: the candle under the pointer
        window.clearTimeout(press);
        press = window.setTimeout(() => {
          const tt = m.fromX(x); if (tt === null) return;
          const c = prim.current.state.candles.find((k) => k.t === m.snap(tt));
          if (c) setNote(`O ${c.o} · H ${c.h} · L ${c.l} · C ${c.c}${c.v !== null ? ` · Vol ${c.v.toLocaleString("en-IN")}` : ""}`);
        }, 600);
      }
    };

    const move = (e: PointerEvent) => {
      window.clearTimeout(press);
      const { x, y } = pos(e);
      const m = mapper(); if (!m) return;
      if (draft?.id === RULER) {
        if (!ruler) { const p = pt(x, y); if (p) { draft.points = [fixed[0], p]; prim.current.update({ draft }); } }
        return;
      }
      if (draft && ref.current.tool) {
        let p = FREEHAND.has(ref.current.tool) ? freePoint(m, x, y) : pt(x, y); if (!p) return;
        if (e.shiftKey && fixed.length >= 1) p = constrain(ref.current.tool, m, fixed[fixed.length - 1], p);
        if ((TOOLS[ref.current.tool]?.need ?? 2) === 0) {
          if (e.buttons !== 1) return;
          const last = draft.points[draft.points.length - 1], lx = m.toX(last.t), ly = m.toY(last.p);
          if (lx !== null && ly !== null && Math.hypot(lx - x, ly - y) < 3) return;
          draft.points = [...draft.points, p];
        } else draft.points = [...fixed, p];
        prim.current.update({ draft });
        return;
      }
      if (!drag) {
        // the drawing under the pointer shows its points and a hand (once a frame: hit-testing every move is wasteful)
        if (hoverRaf || ref.current.tool || e.buttons) return;
        hoverRaf = requestAnimationFrame(() => {
          hoverRaf = 0;
          const e2 = env(), eraser = prefsRef.current.mode === "eraser";
          const got = e2 && inPane(x, y) ? pickAt(live(), e2, xyOf, x, y) : undefined;
          const id = got?.id ?? null;
          if (prim.current.state.hovered !== id) prim.current.update({ hovered: id });
          if (!eraser) el.style.cursor = got ? "pointer" : cursorRef.current;
        });
        return;
      }
      e.preventDefault(); e.stopPropagation();
      const dx = x - drag.x, dy = y - drag.y;
      let snapped: Pt | null = null;
      if (drag.handle !== null) {
        snapped = pt(x, y); if (!snapped) return;
        if (e.shiftKey && drag.orig.length === 2) snapped = constrain(drag.d.kind, m, drag.orig[1 - drag.handle], snapped);
      }
      const pts = dragPoints(m, drag.d.kind, drag.orig, drag.handle, dx, dy, snapped, { W: chart.timeScale().width(), H: paneH() });
      const size = { W: chart.timeScale().width(), H: paneH() };
      const moved = new Map([[drag.d.id, pts], ...drag.rest.map((r): [string, Pt[]] => [r.id, dragPoints(m, r.kind, r.points, null, dx, dy, null, size)])]);
      setAll((cur) => cur.map((d) => (moved.has(d.id) ? { ...d, points: moved.get(d.id)! } : d)));
    };

    const up = (e: PointerEvent) => {
      window.clearTimeout(press);
      if (tap) { const { x, y } = pos(e); if (Math.hypot(x - tap.x, y - tap.y) < 4) { setSelectedId(tap.id); setClickAt({ x, y, at: performance.now() }); } tap = null; return; }
      if (draft && ref.current.tool && (TOOLS[ref.current.tool]?.need ?? 2) === 0) {
        e.stopPropagation();
        if (draft.points.length > 1) finish({ ...draft }); else { draft = null; setDrafting(false); prim.current.update({ draft: null }); hold(false); }
        return;
      }
      if (!drag) return;
      e.stopPropagation(); hold(false);
      const steps = [{ ...drag.d, points: drag.orig }, ...drag.rest].map((before) => ({ before, after: ref.current.all.find((d) => d.id === before.id) ?? null }))
        .filter((s) => s.after && JSON.stringify(s.after.points) !== JSON.stringify(s.before.points));
      if (steps.length) { recordAll(steps); steps.forEach((s) => persist(s.after!)); }
      else if (drag.rest.length && !e.metaKey && !e.ctrlKey) setAlso([]);        // a plain click on one of several leaves that one selected
      drag = null;
    };

    // open-ended tools (path, polyline, ghost feed) finish on a double-click, Enter or Esc; a polyline finished this way
    // stays open (it closes only on its first point)
    const done = () => {
      if (!(draft && ref.current.tool && (TOOLS[ref.current.tool]?.need ?? 2) === -1 && fixed.length >= 2)) return false;
      finish({ ...draft, points: [...fixed], style: draft.kind === "polyline" ? ({ ...draft.style, closed: false } as Drawing["style"]) : draft.style });
      return true;
    };
    const dbl = (e: MouseEvent) => {
      if (draft) { e.preventDefault(); e.stopPropagation(); done(); return; }
      // a double-click on a drawing opens its settings (as TradingView)
      const { x, y } = pos(e);
      if (!inPane(x, y) || ref.current.tool) return;
      const e2 = env(); if (!e2) return;
      const got = pickAt(live(), e2, xyOf, x, y) ?? pickInside(live(), e2, xyOf, x, y);
      if (got) { e.preventDefault(); e.stopPropagation(); setSelectedId(got.id); setSettingsId(got.id); }
    };

    const key = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement)?.tagName === "INPUT" || (e.target as HTMLElement)?.tagName === "TEXTAREA") return;
      if (e.key === "Enter") done();
      const mod = e.metaKey || e.ctrlKey;
      if (activeRef.current && mod && !e.shiftKey && !e.altKey && e.code === "KeyC" && ref.current.selectedId && !window.getSelection()?.toString()) { e.preventDefault(); clipRef.current.copy(); }
      if (activeRef.current && mod && !e.shiftKey && !e.altKey && e.code === "KeyV" && readClip().length) { e.preventDefault(); clipRef.current.paste(); }
      if (e.key === "Escape") {
        if (draft?.id === RULER || ruler) { clearRuler(); setTool(null); hold(false); return; }
        if (done()) return;                                // Esc finishes a path or polyline (TradingView), not discards it
        draft = null; fixed = []; setDrafting(false); prim.current.update({ draft: null }); setTool(null); setSelectedId(null); hold(false);
      }
      if ((e.key === "Delete" || e.key === "Backspace") && ref.current.selectedId) {
        clipRef.current.removeSelected();
      }
    };
    // right-click a drawing: select it and show its toolbar (the browser menu is not shown over a drawing)
    const ctxMenu = (e: MouseEvent) => {
      const { x, y } = pos(e);
      if (!inPane(x, y)) return;
      const e2 = env(); if (!e2) return;
      const got = pickAt(live(), e2, xyOf, x, y) ?? pickInside(live(), e2, xyOf, x, y);
      if (!got) return;
      e.preventDefault(); e.stopPropagation();
      setSelectedId(got.id); setClickAt({ x, y, at: performance.now() }); setMenuAt({ x, y });
    };
    el.addEventListener("contextmenu", ctxMenu, true);
    el.addEventListener("pointerdown", down, true);
    el.addEventListener("pointermove", move, true);
    el.addEventListener("dblclick", dbl, true);
    window.addEventListener("pointerup", up, true);
    window.addEventListener("keydown", key);
    return () => {
      el.removeEventListener("pointerdown", down, true); el.removeEventListener("pointermove", move, true); el.removeEventListener("dblclick", dbl, true);
      el.removeEventListener("contextmenu", ctxMenu, true);
      window.removeEventListener("pointerup", up, true); window.removeEventListener("keydown", key); hold(false); cancelAnimationFrame(hoverRaf);
    };
  }, [handle?.chart, persist, reload, record]);   // eslint-disable-line react-hooks/exhaustive-deps

  const selected = visible.find((d) => d.id === selectedId) ?? null;
  /** Its look becomes the one this tool starts with next time. */
  const learn = (before: Drawing, d: Drawing) => { const a = JSON.stringify(lookOf(before)), look = lookOf(d); if (JSON.stringify(look) !== a) lookCb.current?.(d.kind, look); };
  const lastEdit = useRef<{ key: string; at: number }>({ key: "", at: 0 });
  const save = (before: Drawing, d: Drawing) => {
    const k = changedKeys(before, d), now = performance.now(), top = past.current[past.current.length - 1];
    if (k === lastEdit.current.key && now - lastEdit.current.at < MERGE_MS && top?.length === 1 && top[0].after?.id === d.id && !future.current.length) top[0] = { before: top[0].before, after: d };
    else record(before, d);
    lastEdit.current = { key: k, at: now }; learn(before, d); setAll((cur) => cur.map((x) => (x.id === d.id ? d : x))); persist(d); };
  const update = (patch: Partial<Drawing>) => { if (selected) save(selected, { ...selected, ...patch }); };
  /** Several drawings at once: one undo step. `null` removes. */
  const changeMany = (ds: Drawing[], to: (d: Drawing) => Drawing | null) => {
    const steps = ds.map((before) => ({ before, after: to(before) })).filter((s) => JSON.stringify(s.before) !== JSON.stringify(s.after));
    if (!steps.length) return;
    recordAll(steps);
    const by = new Map(steps.map((s) => [s.before.id, s.after]));
    setAll((cur) => cur.flatMap((x) => (by.has(x.id) ? (by.get(x.id) ? [by.get(x.id)!] : []) : [x])));
    for (const s of steps) { if (s.after) persist(s.after); else queue.current!.remove(s.before.id); }
    if (steps.some((s) => !s.after && s.before.id === ref.current.selectedId)) setSelectedId(null);
    setAlso((c) => c.filter((id) => by.get(id) !== null));
  };
  const addMany = (ds: Drawing[]) => {
    if (!ds.length) return;
    recordAll(ds.map((after) => ({ before: null, after })));
    setAll((cur) => [...cur, ...ds]); setSelectedId(ds[ds.length - 1].id); setAlso(ds.slice(0, -1).map((d) => d.id));
    ds.forEach(persist);
  };
  const isLocked = (d: Drawing) => d.locked || prefsRef.current.lockAll;
  const picked = () => { const ids = new Set([ref.current.selectedId, ...ref.current.also]); return ref.current.all.filter((d) => ids.has(d.id)); };
  const remove = () => changeMany(picked().filter((d) => !isLocked(d)), () => null);
  const clone = () => addMany(picked().map((d) => copyOf(d, uuid(), stockId.current, prim.current.state.mapper)));
  const copy = () => { const ds = picked(); if (ds.length) localStorage.setItem(CLIP_KEY, JSON.stringify(ds)); return ds.length; };
  const paste = () => {
    if (!stockId.current) return;
    addMany(readClip().filter((d) => TOOLS[d.kind]).map((d) => copyOf(d, uuid(), stockId.current, prim.current.state.mapper)));
  };
  const clipRef = useRef({ copy, paste, removeSelected: remove });
  clipRef.current = { copy, paste, removeSelected: remove };
  /** Put `target` in place of `current` (either may be null: the drawing absent). */
  const apply = (target: Drawing | null, current: Drawing | null) => {
    const id = (target ?? current)?.id;
    if (!id) return;
    const live = ref.current.all.find((x) => x.id === id) ?? null;
    if (!target) {
      setAll((cur) => cur.filter((x) => x.id !== id)); setSelectedId(null);
      queue.current!.remove(id);
      return;
    }
    const d = { ...target, version: live ? live.version : 0 };     // version 0: created again
    setAll((cur) => (live ? cur.map((x) => (x.id === id ? d : x)) : [...cur, d]));
    persist(d);
  };
  const undo = () => { const op = past.current.pop(); if (!op) return; future.current.push(op); [...op].reverse().forEach((s) => apply(s.before, s.after)); setHistN((n) => n + 1); };
  const redo = () => { const op = future.current.pop(); if (!op) return; past.current.push(op); op.forEach((s) => apply(s.after, s.before)); setHistN((n) => n + 1); };
  void histN;

  // Browser tests only (D1): an `e2e` build exposes where things are on screen. In every other build the condition is
  // the constant false and the bundler drops this block (checked by searching the production bundle for the name).
  useEffect(() => {
    if (import.meta.env.MODE !== "e2e" || !handle) return;
    const chart = handle.chart, el = chart.chartElement();
    const paneH = () => chart.panes()[0]?.getHeight() ?? 0;
    (window as unknown as Record<string, unknown>).__drawingsTest = {
      symbol, tf,
      drawings: () => ref.current.all,
      shown: () => prim.current.state.drawings.map((d) => d.id),
      selected: () => ref.current.selectedId,
      candles: () => prim.current.state.candles,
      setTool: (k: string | null) => setTool(k),
      /** page coordinates of a candle time and price */
      toPage: (t: number, p: number) => {
        const m = prim.current.state.mapper, r = el.getBoundingClientRect();
        const x = m?.toX(t), y = m?.toY(p);
        return x == null || y == null ? null : [r.left + x, r.top + y];
      },
      /** page coordinates of a fraction of the price pane (0..1 across, 0..1 down) */
      fromFrac: (fx: number, fy: number) => { const r = el.getBoundingClientRect(); return [r.left + fx * chart.timeScale().width(), r.top + fy * paneH()]; },
      fromPage: (px: number, py: number) => {
        const m = prim.current.state.mapper, r = el.getBoundingClientRect();
        const t = m?.fromX(px - r.left), p = m?.fromY(py - r.top);
        return t == null || p == null ? null : { t, p };
      },
      /** page coordinates where a press takes hold of the drawing's body, away from its points (null: nowhere on screen) */
      grab: (id: string) => {
        const d = ref.current.all.find((x) => x.id === id), W = chart.timeScale().width(), H = paneH(), r = el.getBoundingClientRect();
        const e = envFor(prim.current.state, W, H, () => {}); if (!d || !e) return null;
        const P = screenPoints(d, e).filter((p): p is XY => p !== null), hits: [number, number][] = [];
        for (let y = 70; y < H - 70; y += 5) for (let x = 90; x < W - 20; x += 5)
          if (P.every((q) => Math.hypot(q[0] - x, q[1] - y) > 12) && pickAt([d], e, () => P, x, y)) hits.push([x, y]);
        const at = hits[Math.floor(hits.length / 2)];
        return at ? [r.left + at[0], r.top + at[1]] : null;
      },
      /** page coordinates of a drawing's points as drawn */
      pointsOnPage: (id: string) => {
        const d = ref.current.all.find((x) => x.id === id), r = el.getBoundingClientRect(), e = envFor(prim.current.state, chart.timeScale().width(), paneH(), () => {});
        return d && e ? screenPoints(d, e).map((p) => p && [r.left + p[0], r.top + p[1]]) : null;
      },
      logical: () => { const v = chart.timeScale().getVisibleLogicalRange(); return v ? [v.from, v.to] : null; },
      visibleTimes: () => { const v = chart.timeScale().getVisibleRange(); return v ? [v.from, v.to] : null; },
    };
  });

  // object tree and the Remove / Lock / Hide menus
  const patchOne = (id: string, patch: Partial<Drawing> | ((d: Drawing) => Partial<Drawing>)) => {
    const d = ref.current.all.find((x) => x.id === id); if (!d) return;
    save(d, { ...d, ...(typeof patch === "function" ? patch(d) : patch) });
  };
  const removeAll = (includeLocked: boolean, kinds?: string[]) => {
    const go = inScope.filter((d) => (includeLocked || !d.locked) && (!kinds || kinds.includes(d.kind)));
    changeMany(go, () => null); setSelectedId(null);
    return go.length;
  };
  const removeOne = (id: string) => {
    changeMany(ref.current.all.filter((x) => x.id === id), () => null);
  };
  const setZ = (zs: Record<string, number>) => changeMany(ref.current.all.filter((d) => d.id in zs), (d) => patchStyle(d, { z: zs[d.id] }));
  const reorder = (id: string, where: Order) => setZ(restack(ref.current.all, id, where));
  /** The object tree's order after a drag: ids from the top row to the bottom. */
  const orderAs = (topToBottom: string[]) => setZ(zFor(ref.current.all, [...topToBottom].reverse()));
  /** Several drawings patched as one step (a group's lock, hide, name; a selection's). */
  const patchMany = (ids: string[], to: (d: Drawing) => Drawing) => changeMany(ref.current.all.filter((d) => ids.includes(d.id)), to);
  const removeMany = (ids: string[]) => changeMany(ref.current.all.filter((d) => ids.includes(d.id) && !isLocked(d)), () => null);
  const groupIds = (g: string) => ref.current.all.filter((d) => groupOf(d) === g).map((d) => d.id);
  /** Back to the view before the last zoom-in box; false when there is none. */
  const zoomBack = () => {
    const r = zooms.current.pop(); if (!r || !handle) return false;
    handle.chart.timeScale().setVisibleLogicalRange(r); return true;
  };
  return { tool, setTool, drafting, selected, update, remove, count: visible.length, note, clearNote: () => setNote(null),
           undo, redo, canUndo: past.current.length > 0, canRedo: future.current.length > 0, all: inScope, everything: all,
           also, setAlso, clone, copy, paste, canPaste: () => readClip().length > 0, menuAt: selectedId ? menuAt : null, closeMenu: () => setMenuAt(null),
           orderAs, patchMany, removeMany, groupIds, zoomBack,
           select: setSelectedId, patchOne, removeAll, removeOne, reorder, clickAt: selectedId ? clickAt : null,
           settingsFor: settingsId ? all.find((d) => d.id === settingsId) ?? null : null,
           openSettings: (id: string | null) => { setSettingsId(id); if (!id) setPreview(null); },
           preview: setPreview, paneLines, addPosition, addDrawing,
           /** candle time and price ↔ chart pixels, for the settings dialog (a trend angle typed in degrees) */
           screen: {
             toXY: (t: number, p: number) => { const m = prim.current.state.mapper; const x = m?.toX(t), y = m?.toY(p); return x == null || y == null ? null : [x, y] as [number, number]; },
             fromXY: (x: number, y: number) => { const m = prim.current.state.mapper; const t = m?.fromX(x), p = m?.fromY(y); return t == null || p == null ? null : { t, p }; },
           },
           /** the dialog's Ok: one change (one undo step), saved */
           applySettings: (d: Drawing) => { const cur = ref.current.all.find((x) => x.id === d.id); setPreview(null); setSettingsId(null); if (cur) save(cur, d); },
           /** a template on a drawing: one change, one undo step */
           applyLook: (d: Drawing, look: Look) => save(d, withLook(d, look)) };
}
