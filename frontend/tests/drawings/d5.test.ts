// D5: level sets for the Fib tools, pitchforks and pitchfan. New drawings start with TradingView's defaults (D0 V3, V7);
// a drawing made before D5 reads as a legacy set and draws exactly as before (the geometry snapshot guards that too).
import assert from "node:assert/strict";
import { test } from "node:test";
import { LEVEL_DEFAULTS, LEVEL_KINDS, levelLabel, levelSpec, newLevelStyle, typedLevels } from "../../src/pages/technical/chart/drawings/levels";
import { TOOLS, type Drawing } from "../../src/pages/technical/chart/drawings/tools";
import { canonicalPoints, drawingOf, env, recordingCtx, tAt, xyOf } from "./fixtures";

const fresh = (kind: string, extra: Record<string, unknown> = {}, points = canonicalPoints(kind)): Drawing => {
  const d = drawingOf(kind, points);
  return { ...d, text: null, style: { ...d.style, ...newLevelStyle(kind)!, ...extra } };
};
const onValues = (kind: string) => LEVEL_DEFAULTS[kind].levels().filter((l) => l.on).map((l) => l.v);

test("TradingView's default level sets", () => {
  assert.deepEqual(onValues("fib_retracement"), [0, 0.382, 0.5, 0.618, 1]);
  assert.equal(LEVEL_DEFAULTS.fib_retracement.levels().length, 24);
  assert.deepEqual(onValues("fib_extension"), [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1]);
  assert.equal(onValues("fib_channel").length, 11);
  assert.deepEqual(onValues("trend_fib_time").includes(0.5), false);
  assert.deepEqual(onValues("pitchfork"), [0.5, 1]);
  assert.equal(LEVEL_DEFAULTS.pitchfork.levels().length, 9);
  assert.ok(newLevelStyle("fib_speed_fan")!.timeLevels);
  assert.equal(newLevelStyle("trendline"), null);
});

test("a drawing from before D5 is a legacy set: its typed list, one colour, the old look", () => {
  const old = drawingOf("fib_retracement", undefined, { text: "0, 0.5, 1" });
  const sp = levelSpec(old);
  assert.equal(sp.legacy, true);
  assert.deepEqual(sp.levels.map((l) => l.v), [0, 0.5, 1]);
  assert.equal(levelLabel(sp, 0.618, 1234.5), "61.8%  1,234.50");
  assert.deepEqual(typedLevels("0, ,0.5 x 1"), [0, 0.5, 1]);
  assert.equal(levelSpec({ ...old, text: null }).levels.length, 7);          // the old built-in list
});

test("new labels: value and price, or as %", () => {
  const sp = levelSpec(fresh("fib_retracement"));
  assert.equal(sp.legacy, false);
  assert.equal(levelLabel(sp, 0.618, 150), "0.618 (150.00)");
  assert.equal(levelLabel({ ...sp, asPercent: true, showPrices: false }, 0.618, 150), "61.8%");
});

test("retracement: one line per level that is on, in its own colour; reverse flips the prices", () => {
  const d = fresh("fib_retracement"), { ctx, ops, texts } = recordingCtx();
  TOOLS.fib_retracement.render(ctx, d, env(), xyOf(d));
  const levelTexts = texts.filter((t) => /\(/.test(t));
  assert.equal(levelTexts.length, 5);
  assert.equal(TOOLS.fib_retracement.geom(d, env(), xyOf(d)).segs.length, 5);
  assert.ok(!ops.some((o) => o.op === "fillRect"), "background off by default");
  const [a, b] = d.points.map((p) => p.p);
  assert.ok(texts.some((t) => t.startsWith("0 (") && t.includes(b.toFixed(2))), `level 0 at point 2: ${texts}`);
  const { texts: rev } = recordingCtx(); const r = recordingCtx();
  TOOLS.fib_retracement.render(r.ctx, fresh("fib_retracement", { reverse: true }), env(), xyOf(d));
  assert.ok(r.texts.some((t) => t.startsWith("0 (") && t.includes(a.toFixed(2))), `reversed: ${r.texts}`);
  void rev;
});

test("adding a level, background between levels, extend right", () => {
  const base = fresh("fib_retracement"), lv = [...levelSpec(base).levels, { v: 1.5, on: true, color: "#ff0000" }];
  const d = fresh("fib_retracement", { levels: lv, fill: true, extendRight: true });
  const { ctx, ops } = recordingCtx();
  TOOLS.fib_retracement.render(ctx, d, env(), xyOf(d));
  assert.equal(ops.filter((o) => o.op === "fillRect").length, 5);          // 6 levels on, 5 bands
  const segs = TOOLS.fib_retracement.geom(d, env(), xyOf(d)).segs;
  assert.equal(segs.length, 6);
  assert.ok(segs.every((s) => s[2] === env().W), "extended to the right edge");
});

test("pitchfork: the 0.5 and 1 sets on each side of the median, and the variant can change", () => {
  for (const kind of ["pitchfork", "schiff_pitchfork", "modified_schiff_pitchfork", "inside_pitchfork"]) {
    const d = fresh(kind), g = TOOLS[kind].geom(d, env(), xyOf(d));
    assert.equal(g.segs.length, 1 + 4 + 2, kind);                           // median + (0.5, 1) × 2 sides + the A–B–C handle
    const { ctx, ops } = recordingCtx(); TOOLS[kind].render(ctx, d, env(), xyOf(d));
    assert.ok(ops.some((o) => o.op === "fill"), `${kind} background on`);
  }
});

test("time zones and the speed fan use their own lists", () => {
  const tz = fresh("fib_time_zone", {}, [{ t: tAt(10), p: 100 }, { t: tAt(11), p: 100 }]);
  assert.equal(TOOLS.fib_time_zone.geom(tz, env(), xyOf(tz)).segs.length, 11);
  const fan = fresh("fib_speed_fan");
  const n = TOOLS.fib_speed_fan.geom(fan, env(), xyOf(fan)).segs.length;
  assert.equal(n, 14);                                                     // 7 price + 7 time (0 is the flat and the upright ray)
  const fewer = fresh("fib_speed_fan", { timeLevels: [{ v: 0.5, on: true }] });
  assert.equal(TOOLS.fib_speed_fan.geom(fewer, env(), xyOf(fewer)).segs.length, 8);
});

test("every level tool draws a new-style drawing without errors", () => {
  for (const kind of LEVEL_KINDS) {
    const d = fresh(kind), { ctx } = recordingCtx();
    assert.doesNotThrow(() => TOOLS[kind].render(ctx, d, env(), xyOf(d)), kind);
    assert.ok(TOOLS[kind].geom(d, env(), xyOf(d)), kind);
  }
});
