// Drawing and measuring on the chart (W3): place points with the chosen tool (tools.ts), select, move, resize, edit,
// delete; pointer modes (cross, dot, arrow, demonstration, eraser), magnet (weak, strong, indicators), stay in drawing
// mode, lock / hide / remove, order, undo and redo. Every drawing is saved per user (PUT with its version; a change
// from another tab reloads the list).
import { useCallback, useEffect, useRef, useState } from "react";
import type { UTCTimestamp } from "lightweight-charts";
import { deleteDrawing, listDrawings, saveDrawing, type ChartTf } from "../chartApi";
import type { ChartHandle } from "../engine/ChartView";
import { DrawingsPrimitive, envFor, type DrawKind, type Drawing } from "./DrawingsPrimitive";
import { makeMapper, type Pt } from "./geometry";
import { TOOLS, type XY } from "./tools";
import { newLevelStyle } from "./levels";
import { newGannStyle } from "./gann";
import { constrain, dragPoints, inScope as scopeOf, pickAt, pickable, snapPoint, visibleDrawings } from "./interaction";
import { DEFAULT_COLOR, KIND_COLORS } from "./settings";

export type PointerMode = "cross" | "dot" | "arrow" | "demo" | "eraser";
export interface DrawPrefs { mode: PointerMode; magnet: "off" | "weak" | "strong"; snapIndicators: boolean; stay: boolean; lockAll: boolean;
  lockIndicators: boolean; hideDrawings: boolean; hideIndicators: boolean; hidePositions: boolean; removeLocked: boolean }
export const DEFAULT_PREFS: DrawPrefs = { mode: "cross", magnet: "off", snapIndicators: false, stay: false, lockAll: false, lockIndicators: false,
  hideDrawings: false, hideIndicators: false, hidePositions: false, removeLocked: false };
/** Kinds that place a fixed number of points (the rest: 0 = drag, -1 = until double-click or Enter). */
export const NEED: Record<string, number> = Object.fromEntries(Object.values(TOOLS).map((t) => [t.kind, t.need]));
export const POSITION_KINDS = ["long_position", "short_position"];

const uuid = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2)}`);

export function useDrawings(handle: ChartHandle | null, symbol: string, tf: ChartTf, cutoff: number | null = null, onRecord?: () => void, hideAll = false,
                            prefs: DrawPrefs = DEFAULT_PREFS, indicatorLines: (t: number) => number[] = () => []) {
  const recordCb = useRef(onRecord);
  recordCb.current = onRecord;
  const prim = useRef(new DrawingsPrimitive());
  const [all, setAll] = useState<Drawing[]>([]);
  const [tool, setTool] = useState<DrawKind | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [clickAt, setClickAt] = useState<{ x: number; y: number; at: number } | null>(null);   // where a drawing was picked
  const [settingsId, setSettingsId] = useState<string | null>(null);   // the drawing whose settings dialog is open (D2)
  const [preview, setPreview] = useState<Drawing | null>(null);         // the dialog's unsaved changes, drawn live
  const stockId = useRef<string>("");
  const prefsRef = useRef(prefs);
  prefsRef.current = prefs;
  const linesRef = useRef(indicatorLines);
  linesRef.current = indicatorLines;
  const ref = useRef({ all, tool, selectedId, tf });
  ref.current = { all, tool, selectedId, tf };

  // undo / redo: each change is (before, after); undo puts `before` back (null = the drawing did not exist)
  const past = useRef<{ before: Drawing | null; after: Drawing | null }[]>([]);
  const future = useRef<{ before: Drawing | null; after: Drawing | null }[]>([]);
  const [histN, setHistN] = useState(0);
  const record = useCallback((before: Drawing | null, after: Drawing | null) => {
    past.current.push({ before, after }); if (past.current.length > 100) past.current.shift();
    future.current = []; setHistN((n) => n + 1); recordCb.current?.();
  }, []);

  const reload = useCallback(() => listDrawings(symbol).then((r) => { stockId.current = r.stock_id; setAll(r.drawings); }).catch(() => setAll([])), [symbol]);
  useEffect(() => { setSelectedId(null); setTool(null); past.current = []; future.current = []; setHistN(0); reload(); }, [reload]);

  // replay (`cutoff`): a drawing that starts after the replay point is not shown yet
  // hideAll: price-built chart types (W2), where a drawing's time position has no meaning; prefs.hideDrawings: Hide menu
  const inScope = scopeOf(all, tf, cutoff);
  const shownAll = visibleDrawings(inScope, { hideAll, hideDrawings: prefs.hideDrawings, hidePositions: prefs.hidePositions }, POSITION_KINDS);
  const visible = preview ? shownAll.map((d) => (d.id === preview.id ? preview : d)) : shownAll;
  const persist = useCallback((d: Drawing) => {
    saveDrawing(d).then((saved) => setAll((cur) => cur.map((x) => (x.id === saved.id ? saved : x))))
      .catch(() => { setNote("This drawing changed in another tab; reloaded."); reload(); });
  }, [reload]);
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
  useEffect(() => { prim.current.update({ drawings: visible, selected: selectedId }); visRef.current = visible; });

  // the pointer: cross (crosshair lines), dot, arrow, demonstration, eraser
  useEffect(() => {
    if (!handle) return;
    const el = handle.chart.chartElement();
    const dot = "url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='12' height='12'><circle cx='6' cy='6' r='3' fill='%23f5b942'/></svg>\") 6 6, auto";
    const eraser = "url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='18' height='18'><rect x='3' y='7' width='12' height='7' rx='2' fill='%23ef4444' transform='rotate(-30 9 10)'/></svg>\") 9 9, auto";
    const m = prefs.mode;
    el.style.cursor = tool ? "crosshair" : m === "dot" || m === "demo" ? dot : m === "arrow" ? "default" : m === "eraser" ? eraser : "";
    const lines = m === "cross" || !!tool;
    handle.chart.applyOptions({ crosshair: { vertLine: { visible: lines, labelVisible: true }, horzLine: { visible: lines, labelVisible: true } } });
  }, [handle?.chart, prefs.mode, tool]);   // eslint-disable-line react-hooks/exhaustive-deps

  // pointer handling on the chart element (capture phase: the chart does not pan while a drawing is being made or moved)
  useEffect(() => {
    if (!handle) return;
    const el = handle.chart.chartElement(), chart = handle.chart;
    let draft: Drawing | null = null, fixed: Pt[] = [];
    let drag: { d: Drawing; handle: number | null; x: number; y: number; orig: Pt[] } | null = null;
    let press: number | undefined;
    const pos = (e: PointerEvent | MouseEvent) => { const r = el.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };
    const paneH = () => chart.panes()[0]?.getHeight() ?? 0;
    const inPane = (x: number, y: number) => x < chart.timeScale().width() && y < paneH();
    const mapper = () => prim.current.state.mapper;
    const env = () => envFor(prim.current.state, chart.timeScale().width(), paneH(), () => prim.current.update({}));
    const xyOf = (d: Drawing): XY[] => { const e = env(); return e ? d.points.map(e.xy).filter((p): p is XY => p !== null) : []; };
    /** The candle time and price under the pointer, snapped by the magnet: weak within 14 px, strong always; to
     *  open/high/low/close of the candle there, or to an indicator line when that is on. */
    const pt = (x: number, y: number): Pt | null => snapPoint(mapper(), x, y, prefsRef.current, prim.current.state.candles, linesRef.current);
    const hold = (on: boolean) => chart.applyOptions({ handleScroll: !on, handleScale: !on });
    const finish = (d: Drawing) => {
      draft = null; fixed = [];
      prim.current.update({ draft: null });
      const def = TOOLS[d.kind];
      if (def?.build) {
        const m = mapper(), W = chart.timeScale().width(), H = paneH();
        const p0 = m?.fromY(0), p1 = m?.fromY(100), lr = chart.timeScale().getVisibleLogicalRange();
        const screen = p0 != null && p1 != null && lr && W > 0 ? { pricePerPx: Math.abs(p0 - p1) / 100, W, H, barsPerPx: (lr.to - lr.from) / W } : undefined;
        d = { ...d, points: def.build(d.points, { candles: prim.current.state.candles, screen }) };
      }
      const lv = newLevelStyle(d.kind) ?? newGannStyle(d.kind);   // D5/D6: level and Gann tools start with TradingView's sets, editable in settings
      if (lv) d = { ...d, text: null, style: { ...d.style, ...lv } };
      if (d.kind === "zoom") {          // Zoom in: the box becomes the visible time range (nothing is saved)
        const [a, b] = [Math.min(d.points[0].t, d.points[1].t), Math.max(d.points[0].t, d.points[1].t)];
        hold(false); setTool(null);
        if (b > a) try { chart.timeScale().setVisibleRange({ from: a as UTCTimestamp, to: b as UTCTimestamp }); } catch { /* outside the data */ }
        return;
      }
      setAll((cur) => [...cur, d]); setSelectedId(d.id); hold(false);
      if (!prefsRef.current.stay) setTool(null);
      record(null, d);
      persist(d);
    };
    const locked = (d: Drawing) => d.locked || prefsRef.current.lockAll;
    const remove1 = (d: Drawing) => { record(d, null); setAll((cur) => cur.filter((x) => x.id !== d.id)); setSelectedId(null); deleteDrawing(d.id).catch(() => reload()); };

    const down = (e: PointerEvent) => {
      const { x, y } = pos(e);
      if (!inPane(x, y) || e.button !== 0) return;
      const m = mapper(); if (!m) return;
      const { tool: t, all: drawings, selectedId: sel, tf: tfNow } = ref.current;
      if (prefsRef.current.mode === "demo") prim.current.update({ ripples: [...prim.current.state.ripples, { x, y, at: performance.now() }] });
      if (t) {
        e.preventDefault(); e.stopPropagation(); hold(true);
        let p = pt(x, y); if (!p) return;
        if (e.shiftKey && fixed.length >= 1) p = constrain(t, m, fixed[fixed.length - 1], p);   // Shift: 45° / square (D4)
        const def = TOOLS[t];
        const need = def?.need ?? 2;
        if (!draft) draft = { id: uuid(), stock_id: stockId.current, tf_scope: t === "measure" || t === "date_range" || t === "price_range" ? tfNow : "all", kind: t, points: [],
                              style: { color: def?.color ?? (t === "measure" ? "#22c55e" : KIND_COLORS[t] ?? DEFAULT_COLOR), width: def?.width ?? 1.5 }, text: def?.text ?? null, locked: false, version: 0 };
        if (need === 0) { fixed = [p]; draft.points = [p]; prim.current.update({ draft }); return; }
        // a polyline closes when the click lands on its first point (TradingView); the shape is then finished
        if (t === "polyline" && fixed.length >= 3) {
          const fx = m.toX(fixed[0].t), fy = m.toY(fixed[0].p);
          if (fx !== null && fy !== null && Math.hypot(fx - x, fy - y) < 9) return finish({ ...draft, points: [...fixed], style: { ...draft.style, closed: true } as Drawing["style"] });
        }
        fixed.push(p);
        if (need > 0 && fixed.length >= need) return finish({ ...draft, points: fixed });
        draft.points = [...fixed, p];
        prim.current.update({ draft });
        return;
      }
      const vis = pickable(drawings, tfNow);
      const e2 = env(); if (!e2) return;
      const got = pickAt(vis, e2, xyOf, x, y);
      if (prefsRef.current.mode === "eraser") {
        if (got && !locked(got)) { e.preventDefault(); e.stopPropagation(); remove1(got); }
        return;
      }
      const selD = vis.find((d) => d.id === sel);
      if (selD && !locked(selD)) {
        const hIdx = selD.points.findIndex((q) => { const qx = m.toX(q.t), qy = m.toY(q.p); return qx !== null && qy !== null && Math.hypot(qx - x, qy - y) < 8; });
        if (hIdx >= 0) { e.preventDefault(); e.stopPropagation(); hold(true); drag = { d: selD, handle: hIdx, x, y, orig: selD.points.map((q) => ({ ...q })) }; return; }
      }
      if (got) {
        setSelectedId(got.id);
        setClickAt({ x, y, at: performance.now() });
        if (!locked(got)) { e.preventDefault(); e.stopPropagation(); hold(true); drag = { d: got, handle: null, x, y, orig: got.points.map((q) => ({ ...q })) }; }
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
      if (draft && ref.current.tool) {
        let p = pt(x, y); if (!p) return;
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
      if (!drag) return;
      e.preventDefault(); e.stopPropagation();
      const dx = x - drag.x, dy = y - drag.y;
      let snapped: Pt | null = null;
      if (drag.handle !== null) {
        snapped = pt(x, y); if (!snapped) return;
        if (e.shiftKey && drag.orig.length === 2) snapped = constrain(drag.d.kind, m, drag.orig[1 - drag.handle], snapped);
      }
      const pts = dragPoints(m, drag.d.kind, drag.orig, drag.handle, dx, dy, snapped);
      const moved = { ...drag.d, points: pts };
      setAll((cur) => cur.map((d) => (d.id === moved.id ? moved : d)));
    };

    const up = (e: PointerEvent) => {
      window.clearTimeout(press);
      if (draft && ref.current.tool && (TOOLS[ref.current.tool]?.need ?? 2) === 0) {
        e.stopPropagation();
        if (draft.points.length > 1) finish({ ...draft }); else { draft = null; prim.current.update({ draft: null }); hold(false); }
        return;
      }
      if (!drag) return;
      e.stopPropagation(); hold(false);
      const cur = ref.current.all.find((d) => d.id === drag!.d.id);
      if (cur && JSON.stringify(cur.points) !== JSON.stringify(drag.orig)) { record({ ...drag.d, points: drag.orig }, cur); persist(cur); }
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
      const got = pickAt(pickable(ref.current.all, ref.current.tf), e2, xyOf, x, y);
      if (got) { e.preventDefault(); e.stopPropagation(); setSelectedId(got.id); setSettingsId(got.id); }
    };

    const key = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement)?.tagName === "INPUT" || (e.target as HTMLElement)?.tagName === "TEXTAREA") return;
      if (e.key === "Enter") done();
      if (e.key === "Escape") {
        if (done()) return;                                // Esc finishes a path or polyline (TradingView), not discards it
        draft = null; fixed = []; prim.current.update({ draft: null }); setTool(null); setSelectedId(null); hold(false);
      }
      if ((e.key === "Delete" || e.key === "Backspace") && ref.current.selectedId) {
        const d = ref.current.all.find((x) => x.id === ref.current.selectedId);
        if (d && !locked(d)) remove1(d);
      }
    };
    // right-click a drawing: select it and show its toolbar (the browser menu is not shown over a drawing)
    const ctxMenu = (e: MouseEvent) => {
      const { x, y } = pos(e);
      if (!inPane(x, y)) return;
      const e2 = env(); if (!e2) return;
      const { all: drawings, tf: tfNow } = ref.current;
      const got = pickAt(pickable(drawings, tfNow), e2, xyOf, x, y);
      if (!got) return;
      e.preventDefault(); e.stopPropagation();
      setSelectedId(got.id); setClickAt({ x, y, at: performance.now() });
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
      window.removeEventListener("pointerup", up, true); window.removeEventListener("keydown", key); hold(false);
    };
  }, [handle?.chart, persist, reload, record]);   // eslint-disable-line react-hooks/exhaustive-deps

  const selected = visible.find((d) => d.id === selectedId) ?? null;
  const save = (before: Drawing, d: Drawing) => { record(before, d); setAll((cur) => cur.map((x) => (x.id === d.id ? d : x))); persist(d); };
  const update = (patch: Partial<Drawing>) => { if (selected) save(selected, { ...selected, ...patch }); };
  const remove = () => {
    if (!selected) return;
    record(selected, null);
    setAll((cur) => cur.filter((x) => x.id !== selected.id)); setSelectedId(null);
    deleteDrawing(selected.id).catch(() => reload());
  };
  /** Put `target` in place of `current` (either may be null: the drawing absent). */
  const apply = (target: Drawing | null, current: Drawing | null) => {
    const id = (target ?? current)?.id;
    if (!id) return;
    const live = ref.current.all.find((x) => x.id === id) ?? null;
    if (!target) {
      setAll((cur) => cur.filter((x) => x.id !== id)); setSelectedId(null);
      deleteDrawing(id).catch(() => reload());
      return;
    }
    const d = { ...target, version: live ? live.version : 0 };     // version 0: created again
    setAll((cur) => (live ? cur.map((x) => (x.id === id ? d : x)) : [...cur, d]));
    persist(d);
  };
  const undo = () => { const op = past.current.pop(); if (!op) return; future.current.push(op); apply(op.before, op.after); setHistN((n) => n + 1); };
  const redo = () => { const op = future.current.pop(); if (!op) return; past.current.push(op); apply(op.after, op.before); setHistN((n) => n + 1); };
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
    for (const d of go) { record(d, null); deleteDrawing(d.id).catch(() => reload()); }
    const ids = new Set(go.map((d) => d.id));
    setAll((cur) => cur.filter((x) => !ids.has(x.id))); setSelectedId(null);
    return go.length;
  };
  const removeOne = (id: string) => {
    const d = ref.current.all.find((x) => x.id === id); if (!d) return;
    record(d, null); setAll((cur) => cur.filter((x) => x.id !== id)); if (ref.current.selectedId === id) setSelectedId(null);
    deleteDrawing(id).catch(() => reload());
  };
  const reorder = (id: string, dir: 1 | -1) => {
    const zs = inScope.map((d) => d.style.z ?? 0);
    patchOne(id, (d) => ({ style: { ...d.style, z: (dir > 0 ? Math.max(...zs) : Math.min(...zs)) + dir } }));
  };
  return { tool, setTool, selected, update, remove, count: visible.length, note, clearNote: () => setNote(null),
           undo, redo, canUndo: past.current.length > 0, canRedo: future.current.length > 0, all: inScope,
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
           applySettings: (d: Drawing) => { const cur = ref.current.all.find((x) => x.id === d.id); setPreview(null); setSettingsId(null); if (cur) save(cur, d); } };
}
