// E4: the Elliott count on the chart workspace: overlay labels, the drawings "Draw on chart" creates (wave pattern
// plus its Fibonacci tool, partial counts included), and the overlay's rendering (zone, projection, invalidation,
// labels) through the app's mapper.
import assert from "node:assert/strict";
import { test } from "node:test";
import { ElliottPrimitive } from "../../src/pages/technical/chart/elliott/ElliottPrimitive";
import { countDrawings, FIB_FOR, overlayLabels } from "../../src/pages/technical/chart/elliott/ewChart";
import type { EwChartCount } from "../../src/pages/technical/chart/elliott/ewChart";
import { TOOLS } from "../../src/pages/technical/chart/drawings/tools";
import type { EwCount } from "../../src/pages/technical/elliottApi";
import { drawingOf, env, mapper, recordingCtx, tAt, xyOf } from "./fixtures";

const pt = (i: number, price: number, label: string, confirmed = true) => ({ i, date: `2026-01-${String(i + 1).padStart(2, "0")}`, price, label, confirmed, t: tAt(i) });
const count = (over: Partial<EwCount>): EwCount => ({
  setup: "W3", name: "Wave 3 developing", family: "impulse", pattern: "impulse", pattern_name: "Impulse", direction: "up", degree: "minor",
  rare: false, early: false, points: [pt(40, 140, "0"), pt(70, 175, "1"), pt(100, 150, "2"), pt(130, 210, "3", false)],
  rules: [], ratios: [], fit: {}, validity: 72, zone: { low: 200, high: 215, n: 3, strength: 3, single: false, members: [] }, levels: [],
  projection: { price: 206.6, label: "161.8% of W1" }, structure_ref: null, invalidation: { price: 150, side: "below", rule: "below the end of wave 2" }, state: "FORMING",
  distance: { zone_pct: 2, zone_atr: 1, inval_pct: 20, inval_atr: 5 }, implication: "up", context: "up", completed_in_zone: null, why: [], ...over,
});

test("overlay labels: the running point marked ?, alternates in brackets, stacked beyond the primary's on a shared candle", () => {
  const p = count({});
  assert.deepEqual(overlayLabels(p, true, null).map((x) => x.text), ["0", "1", "2", "3?"]);
  const alt = count({ family: "correction", points: [pt(40, 140, "0"), pt(70, 175, "A"), pt(115, 160, "B")] });
  // "0" says the same as the primary's "0": left out; "A" sits on the primary's "1": stacked one row out; "B" is free
  assert.deepEqual(overlayLabels(alt, false, p), [{ text: "", stack: 0 }, { text: "(A)", stack: 1 }, { text: "(B)", stack: 0 }]);
  assert.equal(overlayLabels(alt, false, p, 1)[1].stack, 2, "the second alternate one row further");
});

test("draw on chart: a wave 3 count gives the impulse so far and a trend-based extension from 0, 1, 2", () => {
  const ds = countDrawings(count({}));
  assert.deepEqual(ds.map((d) => d.kind), ["elliott_impulse", "fib_extension"]);
  assert.equal(ds[0].points.length, 4);
  assert.deepEqual(ds[1].points.map((x) => x.p), [140, 175, 150]);
  assert.ok(ds.every((d) => TOOLS[d.kind]), "every kind is a drawing tool");
});

test("draw on chart: a completed ABC keeps four correction points and retraces the whole correction", () => {
  const c = count({ setup: "ABC_DONE", family: "correction", points: [pt(40, 200, "0"), pt(70, 160, "A"), pt(100, 180, "B"), pt(130, 140, "C"), pt(160, 165, "1", false)] });
  const ds = countDrawings(c);
  assert.deepEqual(ds.map((d) => d.kind), ["elliott_correction", "fib_retracement"]);
  assert.deepEqual(ds[0].points.map((x) => x.p), [200, 160, 180, 140]);
  assert.deepEqual(ds[1].points.map((x) => x.p), [200, 140]);
});

test("draw on chart (E7): a triangle gives the ABCDE tool, and its thrust measures wave A backwards from E", () => {
  const tri = [pt(40, 200, "0"), pt(60, 150, "A"), pt(80, 190, "B"), pt(95, 160, "C"), pt(110, 180, "D"), pt(120, 168, "E"), pt(135, 190, "thrust", false)];
  const ds = countDrawings(count({ setup: "TRI_DONE", family: "correction", pattern: "triangle", points: tri }));
  assert.deepEqual(ds.map((d) => d.kind), ["elliott_triangle", "fib_extension"]);
  assert.deepEqual(ds[0].points.map((x) => x.p), [200, 150, 190, 160, 180, 168]);
  assert.deepEqual(ds[1].points.map((x) => x.p), [150, 200, 168]);          // A's end → A's start, from E: points up, as the thrust
  const e = countDrawings(count({ setup: "TRI_E", family: "correction", pattern: "triangle", points: tri.slice(0, 6) }));
  assert.deepEqual(e[1].points.map((x) => x.p), [190, 160, 180]);           // C projected from D's end
  assert.ok(ds.every((d) => TOOLS[d.kind]));
});

test("draw on chart (E7): a double three gives the WXY tool and projects W from X", () => {
  const ds = countDrawings(count({ setup: "Y", family: "correction", pattern: "double_three",
    points: [pt(40, 200, "0"), pt(70, 150, "W"), pt(90, 180, "X"), pt(110, 155, "Y", false)] }));
  assert.deepEqual(ds.map((d) => d.kind), ["elliott_double_combo", "fib_extension"]);
  assert.deepEqual(ds[0].points.map((x) => x.p), [200, 150, 180, 155]);
  assert.deepEqual(ds[1].points.map((x) => x.p), [200, 150, 180]);
});

test("draw on chart: no Fibonacci tool when the count lacks the points it needs", () => {
  const ds = countDrawings(count({ setup: "W5", points: [pt(40, 140, "0"), pt(70, 175, "1"), pt(100, 150, "2")] }));
  assert.deepEqual(ds.map((d) => d.kind), ["elliott_impulse"]);
  for (const [setup, f] of Object.entries(FIB_FOR)) assert.ok(f.idx.length === (f.kind === "fib_extension" ? 3 : 2), setup);
});

test("a partial impulse drawing renders as far as its points go", () => {
  const d = drawingOf("elliott_impulse", countDrawings(count({}))[0].points);
  const { ctx, texts } = recordingCtx();
  TOOLS.elliott_impulse.render(ctx, d, env(), xyOf(d));
  assert.ok(texts.includes("(1)") && texts.includes("(3)"), texts.join(","));
});

test("overlay: zone, projection, invalidation and labels are drawn at the mapped prices", () => {
  const prim = new ElliottPrimitive();
  const data = { symbol: "X", timeframe: "1D", available: true, disclaimer: "", primary: count({}), alternates: [] } as EwChartCount;
  prim.update({ count: data, mapper, colors: { wave: "rgb(1,1,1)", alt: "rgb(2,2,2)", invalid: "rgb(3,3,3)", proj: "rgb(4,4,4)", zone: "rgba(0,0,0,0.1)", zoneEdge: "rgba(0,0,0,0.3)", bg: "rgb(0,0,0)" } });
  const { ctx, ops, texts } = recordingCtx();
  const target = { useMediaCoordinateSpace: (f: (s: { context: CanvasRenderingContext2D; mediaSize: { width: number; height: number } }) => void) => f({ context: ctx, mediaSize: { width: 3000, height: 1000 } }) };
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  prim.paneViews()[0].renderer()!.draw(target as any, false as any);
  assert.ok(texts.some((t) => t.startsWith("zone ₹200.00–215.00 · 3 independent relationships")), texts.join(" | "));
  assert.ok(texts.includes("161.8% of W1 · ₹206.60"));
  assert.ok(texts.includes("count invalid below ₹150.00"));
  assert.ok(["0", "1", "2", "3?"].every((l) => texts.includes(l)));
  const zone = ops.find((o) => o.op === "fillRect")!;
  assert.deepEqual(zone.args.slice(0, 2), [1300, 1000 - 2 * 215]);   // from the last point (index 130) at the zone's top
  prim.update({ show: { alternates: true, zone: false, projection: false } });
  const r2 = recordingCtx();
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  prim.paneViews()[0].renderer()!.draw({ useMediaCoordinateSpace: (f: any) => f({ context: r2.ctx, mediaSize: { width: 3000, height: 1000 } }) } as any, false as any);
  assert.ok(!r2.texts.some((t) => t.startsWith("zone")) && !r2.texts.some((t) => t.includes("161.8%")), "zone and projection toggled off");
  assert.ok(r2.texts.includes("count invalid below ₹150.00"), "the invalidation line always shows");
});

test("overlay wording: reference levels only", () => {
  const src = [ElliottPrimitive.toString(), countDrawings.toString()].join(" ").toLowerCase();
  for (const w of ["buy", "sell", "target", "stop loss", "entry"]) assert.ok(!src.includes(w), w);
});

test("a strict cycle shares wave 5 and uses only 5 to C for the retracement", () => {
  const points = [100, 120, 110, 150, 130, 160, 140, 150, 125].map((v,i) => pt(10*i, v, "012345ABC"[i]));
  const ds = countDrawings(count({ setup: "ABC_DONE", family: "correction", points }));
  assert.deepEqual(ds.map(d => d.points.map(x => x.p)), [[100,120,110,150,130,160],[160,140,150,125],[160,125]]);
  assert.deepEqual(ds[0].points[5], ds[1].points[0]);
});
