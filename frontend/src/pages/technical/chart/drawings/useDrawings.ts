// Drawing and measuring on the chart: place points with the chosen tool, select, move, resize, edit, delete. Every
// drawing is saved per user (PUT with its version; a change from another tab reloads the list).
import { useCallback, useEffect, useRef, useState } from "react";
import { deleteDrawing, listDrawings, normalizeTf, saveDrawing, type ChartTf } from "../chartApi";
import type { ChartHandle } from "../engine/ChartView";
import { DrawingsPrimitive, FIB_RET, type DrawKind, type Drawing } from "./DrawingsPrimitive";
import { distToSegment, makeMapper, type Mapper, type Pt } from "./geometry";

export const NEED: Record<DrawKind, number> = { trendline: 2, ray: 2, arrow: 2, hline: 1, vline: 1, rect: 2, channel: 3, fib_retracement: 2,
  fib_extension: 3, text: 1, measure: 2, regression: 2, freehand: 0 };

const uuid = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2)}`);

function hit(d: Drawing, m: Mapper, x: number, y: number, W: number): boolean {
  const P = d.points.map((p) => [m.toX(p.t), m.toY(p.p)] as [number | null, number | null]);
  const ok = (i: number) => P[i] && P[i][0] !== null && P[i][1] !== null;
  const seg = (i: number, j: number) => ok(i) && ok(j) && distToSegment(x, y, P[i][0]!, P[i][1]!, P[j][0]!, P[j][1]!) < 6;
  switch (d.kind) {
    case "hline": return ok(0) && Math.abs(y - P[0][1]!) < 6;
    case "vline": return ok(0) && Math.abs(x - P[0][0]!) < 6;
    case "rect": case "measure": return ok(0) && ok(1) && x >= Math.min(P[0][0]!, P[1][0]!) - 4 && x <= Math.max(P[0][0]!, P[1][0]!) + 4 && y >= Math.min(P[0][1]!, P[1][1]!) - 4 && y <= Math.max(P[0][1]!, P[1][1]!) + 4;
    case "text": return ok(0) && x >= P[0][0]! - 4 && x <= P[0][0]! + 8 * Math.max(4, (d.text || "Text").length) && y >= P[0][1]! - 16 && y <= P[0][1]! + 4;
    case "fib_retracement": {
      if (!ok(0) || !ok(1) || x < Math.min(P[0][0]!, P[1][0]!) - 4) return false;
      return FIB_RET.some((f) => { const yy = m.toY(d.points[1].p + (d.points[0].p - d.points[1].p) * f); return yy !== null && Math.abs(y - yy) < 5; });
    }
    case "ray": return seg(0, 1) || (ok(0) && ok(1) && (() => { const dx = P[1][0]! - P[0][0]!, dy = P[1][1]! - P[0][1]!; const k = dx ? (W - P[0][0]!) / dx : 0; return distToSegment(x, y, P[0][0]!, P[0][1]!, P[0][0]! + dx * k, P[0][1]! + dy * k) < 6; })());
    case "freehand": return d.points.some((_, i) => i > 0 && seg(i - 1, i));
    default: return seg(0, 1) || seg(1, 2);
  }
}

export function useDrawings(handle: ChartHandle | null, symbol: string, tf: ChartTf, cutoff: number | null = null, onRecord?: () => void, hideAll = false) {
  const recordCb = useRef(onRecord);
  recordCb.current = onRecord;
  const prim = useRef(new DrawingsPrimitive());
  const [all, setAll] = useState<Drawing[]>([]);
  const [tool, setTool] = useState<DrawKind | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const stockId = useRef<string>("");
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
  // hideAll: price-built chart types (W2), where a drawing's time position has no meaning
  const visible = hideAll ? [] : all.filter((d) => (d.tf_scope === "all" || normalizeTf(d.tf_scope) === tf) && (cutoff === null || !d.points.length || Math.min(...d.points.map((p) => p.t)) <= cutoff));
  const persist = useCallback((d: Drawing) => {
    saveDrawing(d).then((saved) => setAll((cur) => cur.map((x) => (x.id === saved.id ? saved : x))))
      .catch(() => { setNote("This drawing changed in another tab; reloaded."); reload(); });
  }, [reload]);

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
  useEffect(() => { prim.current.update({ drawings: visible, selected: selectedId }); });

  // pointer handling on the chart element (capture phase: the chart does not pan while a drawing is being made or moved)
  useEffect(() => {
    if (!handle) return;
    const el = handle.chart.chartElement(), chart = handle.chart;
    let draft: Drawing | null = null, fixed: Pt[] = [];
    let drag: { d: Drawing; handle: number | null; x: number; y: number; orig: Pt[] } | null = null;
    const pos = (e: PointerEvent) => { const r = el.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };
    const inPane = (x: number, y: number) => x < chart.timeScale().width() && y < (chart.panes()[0]?.getHeight() ?? 0);
    const mapper = () => prim.current.state.mapper;
    const pt = (x: number, y: number): Pt | null => { const m = mapper(); if (!m) return null; const t = m.fromX(x), p = m.fromY(y); return t === null || p === null ? null : { t: m.snap(t), p }; };
    const hold = (on: boolean) => chart.applyOptions({ handleScroll: !on, handleScale: !on });
    const finish = (d: Drawing) => {
      draft = null; fixed = [];
      prim.current.update({ draft: null });
      setAll((cur) => [...cur, d]); setSelectedId(d.id); setTool(null); hold(false);
      record(null, d);
      persist(d);
    };

    const down = (e: PointerEvent) => {
      const { x, y } = pos(e);
      if (!inPane(x, y) || e.button !== 0) return;
      const m = mapper(); if (!m) return;
      const { tool: t, all: drawings, selectedId: sel, tf: tfNow } = ref.current;
      if (t) {
        e.preventDefault(); e.stopPropagation(); hold(true);
        const p = pt(x, y); if (!p) return;
        if (!draft) draft = { id: uuid(), stock_id: stockId.current, tf_scope: t === "measure" ? tfNow : "all", kind: t, points: [], style: { color: t === "measure" ? "#22c55e" : "#f5b942", width: 1.5 }, text: t === "text" ? "Text" : null, locked: false, version: 0 };
        if (t === "freehand") { fixed = [p]; draft.points = [p]; prim.current.update({ draft }); return; }
        fixed.push(p);
        if (fixed.length >= NEED[t]) return finish({ ...draft, points: fixed });
        draft.points = [...fixed, p];
        prim.current.update({ draft });
        return;
      }
      const vis = drawings.filter((d) => d.tf_scope === "all" || normalizeTf(d.tf_scope) === tfNow);
      const selD = vis.find((d) => d.id === sel);
      if (selD && !selD.locked) {
        const hIdx = selD.points.findIndex((q) => { const qx = m.toX(q.t), qy = m.toY(q.p); return qx !== null && qy !== null && Math.hypot(qx - x, qy - y) < 8; });
        if (hIdx >= 0) { e.preventDefault(); e.stopPropagation(); hold(true); drag = { d: selD, handle: hIdx, x, y, orig: selD.points.map((q) => ({ ...q })) }; return; }
      }
      const W = chart.timeScale().width();
      const got = [...vis].reverse().find((d) => hit(d, m, x, y, W));
      if (got) {
        setSelectedId(got.id);
        if (!got.locked) { e.preventDefault(); e.stopPropagation(); hold(true); drag = { d: got, handle: null, x, y, orig: got.points.map((q) => ({ ...q })) }; }
      } else setSelectedId(null);
    };

    const move = (e: PointerEvent) => {
      const { x, y } = pos(e);
      const m = mapper(); if (!m) return;
      if (draft && ref.current.tool) {
        const p = pt(x, y); if (!p) return;
        if (ref.current.tool === "freehand") {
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
      let pts: Pt[];
      if (drag.handle !== null) {
        const p = pt(x, y); if (!p) return;
        pts = drag.orig.map((q, i) => (i === drag!.handle ? (drag!.d.kind === "hline" ? { t: q.t, p: p.p } : drag!.d.kind === "vline" ? { t: p.t, p: q.p } : p) : q));
      } else {
        pts = drag.orig.map((q) => {
          const qx = m.toX(q.t), qy = m.toY(q.p);
          const t = qx === null ? q.t : (m.fromX(qx + dx) ?? q.t), p = qy === null ? q.p : (m.fromY(qy + dy) ?? q.p);
          return { t: drag!.d.kind === "hline" ? q.t : t, p: drag!.d.kind === "vline" ? q.p : p };
        });
      }
      const moved = { ...drag.d, points: pts };
      setAll((cur) => cur.map((d) => (d.id === moved.id ? moved : d)));
    };

    const up = (e: PointerEvent) => {
      if (draft && ref.current.tool === "freehand") {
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

    const key = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement)?.tagName === "INPUT" || (e.target as HTMLElement)?.tagName === "TEXTAREA") return;
      if (e.key === "Escape") { draft = null; fixed = []; prim.current.update({ draft: null }); setTool(null); setSelectedId(null); hold(false); }
      if ((e.key === "Delete" || e.key === "Backspace") && ref.current.selectedId) {
        const d = ref.current.all.find((x) => x.id === ref.current.selectedId);
        if (d && !d.locked) { record(d, null); setAll((cur) => cur.filter((x) => x.id !== d.id)); setSelectedId(null); deleteDrawing(d.id).catch(() => reload()); }
      }
    };
    el.addEventListener("pointerdown", down, true);
    el.addEventListener("pointermove", move, true);
    window.addEventListener("pointerup", up, true);
    window.addEventListener("keydown", key);
    return () => {
      el.removeEventListener("pointerdown", down, true); el.removeEventListener("pointermove", move, true);
      window.removeEventListener("pointerup", up, true); window.removeEventListener("keydown", key); hold(false);
    };
  }, [handle?.chart, persist, reload, record]);

  const selected = visible.find((d) => d.id === selectedId) ?? null;
  const update = (patch: Partial<Drawing>) => {
    if (!selected) return;
    const d = { ...selected, ...patch };
    record(selected, d);
    setAll((cur) => cur.map((x) => (x.id === d.id ? d : x)));
    persist(d);
  };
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
  return { tool, setTool, selected, update, remove, count: visible.length, note, clearNote: () => setNote(null),
           undo, redo, canUndo: past.current.length > 0, canRedo: future.current.length > 0, all: visible };
}
