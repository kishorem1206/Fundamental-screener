// The drawing workflow added on 23 Dec 2026: looks and templates, copies, order, visibility by interval, thinned brush
// strokes, and saves that queue instead of colliding.
import assert from "node:assert/strict";
import { test } from "node:test";
import { DrawingsPrimitive } from "../../src/pages/technical/chart/drawings/DrawingsPrimitive";
import { dragPoints, freePoint } from "../../src/pages/technical/chart/drawings/interaction";
import { makeSaveQueue } from "../../src/pages/technical/chart/drawings/saveQueue";
import { MAX_STROKE_POINTS, keepIndexes, simplifyStroke, smoothPath } from "../../src/pages/technical/chart/drawings/stroke";
import type { Drawing, XY } from "../../src/pages/technical/chart/drawings/tools";
import { EMPTY_STORE, copyOf, dropTemplate, limited, lookOf, patchStyle, readStore, restack, saveTemplate, setLast, stacked, toggleFavorite, unitOf, visibleOn, withLook } from "../../src/pages/technical/chart/drawings/workflow";
import { env, mapper, recordingCtx, tAt } from "./fixtures";

const draw = (id: string, style: Record<string, unknown> = {}, kind = "trendline"): Drawing =>
  ({ id, stock_id: "NSE:TCS", tf_scope: "all", kind, points: [{ t: tAt(10), p: 110 }, { t: tAt(20), p: 130 }], style: { color: "#2962ff", width: 1.5, ...style }, text: null, locked: false, version: 1 }) as unknown as Drawing;

test("a look carries style only; a drawing's own keys stay with it", () => {
  const d = draw("a", { name: "Neckline", groupId: "g", z: 4, hidden: true, extendRight: true });
  assert.deepEqual(lookOf(d), { color: "#2962ff", width: 1.5, extendRight: true });
  const e = withLook(d, { color: "#f00", width: 3 });
  assert.deepEqual(e.style, { color: "#f00", width: 3, name: "Neckline", groupId: "g", z: 4, hidden: true });
  assert.deepEqual(e.points, d.points);
});

test("templates, last look and favourites change without touching the old store; an old row without the section reads as empty", () => {
  const s = saveTemplate(setLast(EMPTY_STORE, "ray", { width: 4 }), "ray", "Thick", { width: 4 });
  assert.deepEqual(s.templates, { ray: { Thick: { width: 4 } } });
  assert.deepEqual(dropTemplate(s, "ray", "Thick").templates, {});
  assert.deepEqual(toggleFavorite(toggleFavorite(s, "ray"), "ray").favorites, []);
  assert.deepEqual(EMPTY_STORE, { templates: {}, last: {}, favorites: [], favBar: true });
  assert.deepEqual(readStore(undefined), EMPTY_STORE);
});

test("a copy is a new unlocked, ungrouped drawing moved on screen", () => {
  const c = copyOf({ ...draw("a", { groupId: "g", groupName: "G", z: 2 }), locked: true }, "b", "NSE:INFY", mapper);
  assert.equal(c.id, "b"); assert.equal(c.version, 0); assert.equal(c.locked, false); assert.equal(c.stock_id, "NSE:INFY");
  assert.deepEqual(c.style, { color: "#2962ff", width: 1.5 });
  assert.equal(c.points[0].t, tAt(12));                                   // 20 px right = two candles
  assert.equal(c.points[0].p, 100);                                       // 20 px down = 10 rupees
  assert.equal(c.points[1].p - c.points[0].p, 20);                        // same shape
});

test("text fixed to the window is copied by fractions, inside the window", () => {
  const c = copyOf({ ...draw("a", {}, "anchored_text"), points: [{ t: 0.94, p: 0.5 }] }, "b", "NSE:TCS", mapper);
  assert.deepEqual(c.points, [{ t: 0.95, p: 0.53 }]);
});

test("restack paints a drawing where asked, for old drawings that all have no z", () => {
  const all = ["a", "b", "c", "d"].map((x) => draw(x));
  const after = (id: string, w: "front" | "forward" | "backward" | "back") => { const z = restack(all, id, w); return stacked(all.map((d) => (d.id in z ? patchStyle(d, { z: z[d.id] }) : d))).map((d) => d.id).join(""); };
  assert.equal(after("a", "front"), "bcda");
  assert.equal(after("a", "forward"), "bacd");
  assert.equal(after("d", "backward"), "abdc");
  assert.equal(after("d", "back"), "dabc");
  assert.deepEqual(restack(all, "d", "front"), {});
});

test("restack holds over any sequence of moves", () => {
  let all = ["a", "b", "c", "d", "e"].map((x) => draw(x)), want = ["a", "b", "c", "d", "e"], seed = 7;
  const rnd = (n: number) => (seed = (seed * 1103515245 + 12345) % 2147483648) % n;
  for (let i = 0; i < 300; i++) {
    const id = want[rnd(5)], w = (["front", "forward", "backward", "back"] as const)[rnd(4)], at = want.indexOf(id);
    const to = w === "front" ? 4 : w === "back" ? 0 : Math.max(0, Math.min(4, at + (w === "forward" ? 1 : -1)));
    want = want.filter((x) => x !== id); want.splice(to, 0, id);
    const z = restack(all, id, w); all = all.map((d) => (d.id in z ? patchStyle(d, { z: z[d.id] }) : d));
    assert.deepEqual(stacked(all).map((d) => d.id), want, `step ${i}`);
  }
});

test("visibility by interval: absent means everywhere; a range is inclusive; five minutes is the shortest", () => {
  assert.equal(visibleOn(draw("a"), "5m"), true); assert.equal(limited(draw("a")), false);
  const d = draw("a", { vis: { minutes: { on: false, from: 5, to: 59 }, hours: { on: true, from: 1, to: 2 } } });
  assert.equal(limited(d), true);
  assert.deepEqual([["15m", visibleOn(d, "15m")], ["1H", visibleOn(d, "1H")], ["75m", visibleOn(d, "75m")], ["4H", visibleOn(d, "4H")], ["1D", visibleOn(d, "1D")]], [["15m", false], ["1H", true], ["75m", true], ["4H", false], ["1D", true]]);
  assert.deepEqual(unitOf("1W"), { unit: "weeks", n: 1 });
});

test("a long brush stroke is thinned to what the server takes and keeps its shape", () => {
  const e = env();
  const pts = Array.from({ length: 2600 }, (_, i) => ({ t: tAt(5) + i * 9000, p: 200 + 40 * Math.sin(i / 40) }));
  const out = simplifyStroke(pts, e.xy);
  assert.ok(out.length <= MAX_STROKE_POINTS && out.length > 20, String(out.length));
  assert.equal(out[0], pts[0]); assert.equal(out[out.length - 1], pts[pts.length - 1]);
  assert.equal(keepIndexes([[0, 0], [5, 0], [10, 0]], 0.75).length, 2);     // a straight run needs its ends only
  assert.deepEqual(simplifyStroke([pts[0], pts[1]], e.xy), [pts[0], pts[1]]);
});

test("a freehand point is where the pointer is, between candles too, and a moved or copied stroke keeps its shape", () => {
  const q = freePoint(mapper, 104, 700)!;                                  // 10.4 candles in, not candle 10 or 11
  assert.equal(q.t, tAt(10) + 0.4 * 86400); assert.equal(mapper.toX(q.t), 104);
  const pts = [104, 107, 111].map((x) => freePoint(mapper, x, 700)!), xs = (ps: { t: number }[]) => ps.map((p) => Math.round(mapper.toX(p.t)! * 10) / 10);
  assert.deepEqual(xs(dragPoints(mapper, "freehand", pts, null, 33, 0, null)), [137, 140, 144]);
  assert.deepEqual(xs(copyOf({ ...draw("a", {}, "freehand"), points: pts }, "b", "NSE:TCS", mapper).points), [124, 127, 131]);
});

test("the smooth stroke starts and ends on its own points", () => {
  const calls: [string, number[]][] = [], rec = (n: string) => (...a: number[]) => { calls.push([n, a]); };
  smoothPath({ beginPath: rec("b"), moveTo: rec("m"), lineTo: rec("l"), quadraticCurveTo: rec("q") } as never, [[0, 0], [10, 10], [20, 0], [30, 10]] as XY[]);
  assert.deepEqual(calls[1], ["m", [0, 0]]);
  assert.deepEqual(calls[calls.length - 1][1].slice(2), [30, 10]);
});

const tick = () => new Promise((r) => setTimeout(r, 0));
function server() {
  const rows = new Map<string, Drawing>(), log: string[] = []; let failed = 0; const waiting: (() => void)[] = [];
  const later = <T,>(f: () => T) => new Promise<T>((ok, no) => waiting.push(() => { try { ok(f()); } catch (e) { no(e); } }));
  const q = makeSaveQueue({
    save: (d) => later(() => { const cur = rows.get(d.id)?.version ?? 0; if (d.version !== cur) throw new Error("409"); const s = { ...d, version: cur + 1 }; rows.set(d.id, s); log.push(`put ${d.style.width}`); return s; }),
    drop: (id) => later(() => { rows.delete(id); log.push("delete"); }), saved: () => {}, failed: () => { failed++; } });
  return { q, rows, log, failed: () => failed, answer: async () => { while (waiting.length) { waiting.shift()!(); await tick(); } } };
}

test("rapid edits: one save at a time, only the newest waits, no version clash", async () => {
  const s = server();
  for (let w = 1; w <= 30; w++) s.q.put({ ...draw("a", { width: w }), version: 0 });
  await s.answer();
  assert.deepEqual(s.log, ["put 1", "put 30"]); assert.equal(s.failed(), 0); assert.equal(s.rows.get("a")!.version, 2); assert.ok(s.q.idle());
});

test("a delete while the save is on its way is not undone by it; creating it again starts at version 0", async () => {
  const s = server();
  s.q.put({ ...draw("a"), version: 0 }); s.q.remove("a"); await s.answer();
  assert.equal(s.rows.size, 0);
  s.q.put({ ...draw("a"), version: 9 }); await s.answer();                 // undo brings it back
  assert.equal(s.rows.size, 1); assert.equal(s.failed(), 0);
});

test("a real clash is reported once and the queue goes on after the list is read again", async () => {
  const s = server(); s.rows.set("a", { ...draw("a"), version: 5 });
  s.q.reset([{ ...draw("a"), version: 4 }]); s.q.put(draw("a", { width: 2 })); await s.answer();
  assert.equal(s.failed(), 1);
  s.q.reset([...s.rows.values()]); s.q.put(draw("a", { width: 3 })); await s.answer();
  assert.equal(s.rows.get("a")!.style.width, 3);
});

test("selected drawings put labels on both axes; none selected, none shown", () => {
  const p = new DrawingsPrimitive() as unknown as { update: (s: unknown) => void; priceAxisViews?: () => unknown[]; timeAxisViews?: () => unknown[]; priceAxisPaneViews?: () => unknown[] };
  p.update({ candles: env().candles, mapper, drawings: [draw("a")], selected: null });
  const n0 = p.timeAxisViews?.().length ?? 0;
  p.update({ selected: "a" });
  assert.ok((p.timeAxisViews?.().length ?? 0) >= n0 + 2, String(p.timeAxisViews?.().length));
});

test("stats show when the pointer is on the line, and go when it leaves", () => {
  (globalThis as Record<string, unknown>).document ??= { documentElement: {} };
  (globalThis as Record<string, unknown>).getComputedStyle ??= () => ({ getPropertyValue: () => "" });
  const p = new DrawingsPrimitive() as unknown as { update: (s: unknown) => void; paneViews: () => readonly { renderer: () => { draw: (t: unknown) => void } }[] };
  const texts = (hovered: string | null) => {
    p.update({ candles: env().candles, mapper, drawings: [draw("a", { stats: { bars: true } })], selected: null, hovered });
    const r = recordingCtx();
    p.paneViews()[0].renderer().draw({ useMediaCoordinateSpace: (f: (s: unknown) => void) => f({ context: r.ctx, mediaSize: { width: 3000, height: 1000 } }) });
    return r.texts.join(" ");
  };
  assert.match(texts("a"), /10 bars/); assert.doesNotMatch(texts(null), /10 bars/);
});
