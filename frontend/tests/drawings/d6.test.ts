// D6: Gann box, Gann square (and fixed) and Gann fan with TradingView's levels, fans and arcs (D0 V7). Drawings made
// before D6 draw as they did (the geometry snapshot guards that).
import assert from "node:assert/strict";
import { test } from "node:test";
import { arcRadius, gannSpec, newGannStyle, ratioOf } from "../../src/pages/technical/chart/drawings/gann";
import { TOOLS, type Drawing } from "../../src/pages/technical/chart/drawings/tools";
import { canonicalPoints, drawingOf, env, recordingCtx, xyOf } from "./fixtures";

const fresh = (kind: string, extra: Record<string, unknown> = {}): Drawing => {
  const d = drawingOf(kind, canonicalPoints(kind));
  return { ...d, text: null, style: { ...d.style, ...newGannStyle(kind)!, ...extra } };
};

test("TradingView's Gann defaults", () => {
  const box = newGannStyle("gann_box")! as { levels: { v: number; on: boolean }[]; timeLevels: unknown[]; angles: boolean; fillPrice: boolean; fillTime: boolean };
  assert.deepEqual(box.levels.map((l) => l.v), [0, 0.25, 0.382, 0.5, 0.618, 0.75, 1]);
  assert.ok(box.levels.every((l) => l.on) && box.timeLevels.length === 7 && !box.angles && box.fillPrice && box.fillTime);
  const sq = newGannStyle("gann_square")! as { levels: { v: number }[]; fans: { name: string; on: boolean }[]; arcs: { on: boolean }[] };
  assert.deepEqual(sq.levels.map((l) => l.v), [0, 1, 2, 3, 4, 5]);
  assert.deepEqual(sq.fans.filter((f) => f.on).map((f) => f.name), ["2x1", "1x1", "1x2"]);
  assert.equal(sq.fans.length, 11); assert.equal(sq.arcs.length, 11); assert.ok(sq.arcs.every((a) => a.on));
  const fan = newGannStyle("gann_fan")! as { fans: { on: boolean }[] };
  assert.equal(fan.fans.length, 9); assert.ok(fan.fans.every((f) => f.on));
  assert.deepEqual(ratioOf("1x2"), [1, 2]); assert.equal(arcRadius("3x1"), Math.hypot(3, 1));
  assert.equal(gannSpec(drawingOf("gann_box")).legacy, true);
});

test("Gann box: 7 price and 7 time lines, both backgrounds, angles when on", () => {
  const d = fresh("gann_box"), g = TOOLS.gann_box.geom(d, env(), xyOf(d));
  assert.equal(g.segs.length, 14); assert.equal(g.boxes.length, 1);
  const { ctx, ops } = recordingCtx(); TOOLS.gann_box.render(ctx, d, env(), xyOf(d));
  assert.equal(ops.filter((o) => o.op === "fillRect").length, 12);         // 6 price bands + 6 time bands
  assert.equal(TOOLS.gann_box.geom(fresh("gann_box", { angles: true }), env(), xyOf(d)).segs.length, 16);
});

test("Gann box levels: 0.5 sits half-way in price and time", () => {
  const d = fresh("gann_box"), P = xyOf(d), segs = TOOLS.gann_box.geom(d, env(), P).segs;
  const midY = (P[0][1] + P[1][1]) / 2, midX = (P[0][0] + P[1][0]) / 2;
  assert.ok(segs.some((s) => Math.abs(s[1] - midY) < 1e-6 && Math.abs(s[3] - midY) < 1e-6));
  assert.ok(segs.some((s) => Math.abs(s[0] - midX) < 1e-6 && Math.abs(s[2] - midX) < 1e-6));
});

test("Gann square: 1x1 is the diagonal, fans end on the square's edge, arcs drawn", () => {
  const d = fresh("gann_square"), P = xyOf(d), g = TOOLS.gann_square.geom(d, env(), P);
  const fans = g.segs.slice(-3);                                           // 2x1, 1x1, 1x2
  const one = fans[1];
  assert.ok(Math.abs(one[2] - P[1][0]) < 1e-6 && Math.abs(one[3] - P[1][1]) < 1e-6, `1x1 ends at the far corner ${one}`);
  const steep = fans[0], w = P[1][0] - P[0][0];
  assert.ok(Math.abs(steep[2] - (P[0][0] + w / 2)) < 1e-6 && Math.abs(steep[3] - P[1][1]) < 1e-6, `2x1 reaches the edge half-way ${steep}`);
  const { ctx, ops } = recordingCtx(); TOOLS.gann_square.render(ctx, d, env(), P);
  assert.ok(ops.filter((o) => o.op === "ellipse").length >= 11);
});

test("Gann fan: only the lines that are on; 1x1 runs through the second point", () => {
  const all = fresh("gann_fan"), P = xyOf(all);
  assert.equal(TOOLS.gann_fan.geom(all, env(), P).segs.length, 9);
  const st = newGannStyle("gann_fan")! as { fans: { name: string; on: boolean }[] };
  const only = fresh("gann_fan", { fans: st.fans.map((f) => ({ ...f, on: f.name === "1x1" })) });
  const [s] = TOOLS.gann_fan.geom(only, env(), P).segs;
  const k = (P[1][1] - P[0][1]) / (P[1][0] - P[0][0]);
  assert.ok(Math.abs((s[3] - s[1]) / (s[2] - s[0]) - k) < 1e-9);
});
