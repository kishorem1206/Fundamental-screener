// U2 geometry snapshot, U3 rendering robustness, U20 hit-testing, U21 front-most pick, for every tool.
import assert from "node:assert/strict";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { pickAt } from "../../src/pages/technical/chart/drawings/interaction";
import { TOOLS, hitTool, type Geom } from "../../src/pages/technical/chart/drawings/tools";
import { drawingOf, env, recordingCtx, round, xyOf } from "./fixtures";

const SNAP = join(process.env.DRAWINGS_TEST_ROOT ?? ".", "tests", "drawings", "__snapshots__", "geometry.json");
const kinds = Object.keys(TOOLS).sort();
const r = (g: Geom) => ({ segs: g.segs.map((s) => s.map((v) => round(v))), boxes: g.boxes.map((s) => s.map((v) => round(v))), circles: g.circles.map((s) => s.map((v) => round(v))) });

test("U2: every tool's geometry equals the committed snapshot", () => {
  const got: Record<string, unknown> = {};
  for (const k of kinds) { const d = drawingOf(k); got[k] = { points: d.points.length, ...r(TOOLS[k].geom(d, env(), xyOf(d))) }; }
  if (process.env.UPDATE_SNAPSHOTS || !existsSync(SNAP)) {
    mkdirSync(join(SNAP, ".."), { recursive: true });
    writeFileSync(SNAP, JSON.stringify(got, null, 1) + "\n");
    return;
  }
  const want = JSON.parse(readFileSync(SNAP, "utf8"));
  for (const k of kinds) assert.deepEqual(got[k], want[k], `geometry of ${k} changed (UPDATE_SNAPSHOTS=1 to accept)`);
  assert.deepEqual(Object.keys(want).sort(), kinds, "tools added or removed since the snapshot");
});

test("U3: every tool renders with all its points, without throwing, and draws something", () => {
  for (const k of kinds) {
    const d = drawingOf(k), { ctx, ops } = recordingCtx();
    assert.doesNotThrow(() => TOOLS[k].render(ctx, d, env(), xyOf(d)), k);
    assert.ok(ops.some((o) => /stroke|fill|fillRect|strokeRect|fillText|drawImage/.test(o.op)), `${k} drew nothing`);
  }
});

// KNOWN-MISMATCH (D3): these throw while still being placed (their ratio labels read points not yet placed). The
// chart swallows the error (DrawingsPrimitive wraps render in try/catch), so the preview is just incomplete. The list
// may only shrink.
const THROWS_WHILE_PLACED = ["abcd:2", "abcd:3", "three_drives:2", "three_drives:3", "three_drives:4", "three_drives:5"];

test("U3: every tool renders while being placed (each partial point count) and with empty text", () => {
  const threw: string[] = [];
  for (const k of kinds) {
    const full = drawingOf(k);
    for (let n = 1; n < full.points.length; n++) {
      const d = { ...full, points: full.points.slice(0, n) }, { ctx } = recordingCtx();
      try { TOOLS[k].render(ctx, d, env(), xyOf(d)); } catch { threw.push(`${k}:${n}`); }
      assert.doesNotThrow(() => TOOLS[k].geom(d, env(), xyOf(d)), `${k} geometry with ${n} points`);
    }
    const blank = { ...full, text: "" }, { ctx } = recordingCtx();
    assert.doesNotThrow(() => TOOLS[k].render(ctx, blank, env(), xyOf(blank)), `${k} with empty text`);
  }
  assert.deepEqual(threw, THROWS_WHILE_PLACED);
});

test("U3: a drawing far outside the view renders without throwing", () => {
  for (const k of kinds) {
    const d = drawingOf(k);
    const far = { ...d, points: d.points.map((p) => ({ t: p.t + 5000 * 86400, p: p.p * 50 })) }, { ctx } = recordingCtx();
    assert.doesNotThrow(() => TOOLS[k].render(ctx, far, env(), xyOf(far)), k);
  }
});

/** A point on the drawing: a segment's midpoint, a box's centre, or a circle's edge. */
function onPoint(g: Geom): [number, number] | null {
  if (g.segs.length) { const [a, b, c, d] = g.segs[0]; return [(a + c) / 2, (b + d) / 2]; }
  if (g.boxes.length) { const [x, y, w, h] = g.boxes[0]; return [x + w / 2, y + h / 2]; }
  if (g.circles.length) { const [x, y, rr] = g.circles[0]; return [x + rr, y]; }
  return null;
}

test("U20: every tool is hit on its own geometry and missed far away", () => {
  for (const k of kinds) {
    const d = drawingOf(k), P = xyOf(d), g = TOOLS[k].geom(d, env(), P), at = onPoint(g);
    assert.ok(at, `${k} has no geometry to hit`);
    assert.ok(hitTool(d, env(), P, at![0], at![1]), `${k} not hit at its own geometry`);
    assert.ok(!hitTool(d, env(), P, -5000, -5000), `${k} hit far away`);
  }
});

test("U20: a trendline is missed 30 px to the side of its middle", () => {
  const d = drawingOf("trendline"), P = xyOf(d);
  const [x1, y1] = P[0], [x2, y2] = P[1], mx = (x1 + x2) / 2, my = (y1 + y2) / 2, len = Math.hypot(x2 - x1, y2 - y1);
  const nx = -(y2 - y1) / len, ny = (x2 - x1) / len;
  assert.ok(hitTool(d, env(), P, mx + nx * 3, my + ny * 3));
  assert.ok(!hitTool(d, env(), P, mx + nx * 30, my + ny * 30));
});

test("U21: where two drawings overlap, the front-most (higher z) is picked", () => {
  const a = drawingOf("rect", undefined, { id: "back", style: { color: "#000", z: 1 } });
  const b = drawingOf("rect", undefined, { id: "front", style: { color: "#000", z: 5 } });
  // on the shared top edge: a rectangle is picked on its outline only (KNOWN-MISMATCH (D3): not inside its fill)
  const P = xyOf(a), cx = (P[0][0] + P[1][0]) / 2, cy = P[0][1];
  assert.equal(pickAt([a, b], env(), xyOf, cx, (P[0][1] + P[1][1]) / 2), undefined);
  assert.equal(pickAt([a, b], env(), xyOf, cx, cy)?.id, "front");
  assert.equal(pickAt([b, a], env(), xyOf, cx, cy)?.id, "front");
  assert.equal(pickAt([a, b], env(), xyOf, -5000, -5000), undefined);
});
