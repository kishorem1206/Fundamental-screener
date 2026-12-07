// D3: tools reshaped to match TradingView (docs/development/D0_TRADINGVIEW_VERIFICATION.md).
import assert from "node:assert/strict";
import { test } from "node:test";
import { TOOLS } from "../../src/pages/technical/chart/drawings/tools";
import { candles, drawingOf, env, mapper, recordingCtx, tAt, xyOf } from "./fixtures";

const ops = (kind: string, pts: { t: number; p: number }[], extra: Record<string, unknown> = {}, envExtra: Record<string, unknown> = {}) => {
  const d = drawingOf(kind, pts, extra), r = recordingCtx();
  TOOLS[kind].render(r.ctx, d, { ...env(), ...envExtra }, xyOf(d));
  return { d, ...r };
};

test("disjoint channel: 3 points; the second line starts at the first point's time with the mirrored slope", () => {
  const d = drawingOf("disjoint_channel", [{ t: tAt(10), p: 100 }, { t: tAt(30), p: 140 }, { t: tAt(15), p: 200 }]);
  const [, s2] = TOOLS.disjoint_channel.geom(d, env(), xyOf(d)).segs;
  assert.equal(s2[0], mapper.toX(tAt(10)));                         // the first point's time
  assert.equal(mapper.fromY(s2[1]), 200);                           // the third point's price
  assert.equal(s2[2], mapper.toX(tAt(30)));
  assert.equal(mapper.fromY(s2[3]), 160);                           // the first rises 40, so this falls 40
  const old = drawingOf("disjoint_channel", [{ t: tAt(10), p: 100 }, { t: tAt(30), p: 140 }, { t: tAt(12), p: 180 }, { t: tAt(40), p: 170 }]);
  const [, o2] = TOOLS.disjoint_channel.geom(old, env(), xyOf(old)).segs;   // saved with 4 free points before D3
  assert.deepEqual([mapper.fromY(o2[1]), mapper.fromY(o2[3])], [180, 170]);
});

test("Fib circles: centred on the midpoint; level 1 is inscribed in the two points' box; 11 levels", () => {
  const { ops: o } = ops("fib_circles", [{ t: tAt(10), p: 100 }, { t: tAt(30), p: 160 }]);
  const els = o.filter((x) => x.op === "ellipse").map((x) => x.args as number[]);
  assert.equal(els.length, 11);
  const one = els[5];                                                // level 1
  assert.deepEqual(one.slice(0, 4), [200, 1000 - 2 * 130, 100, 60]);
});

test("time cycles: semicircles as wide as the interval, both directions", () => {
  const { ops: o } = ops("time_cycles", [{ t: tAt(100), p: 150 }, { t: tAt(110), p: 150 }]);
  const arcs = o.filter((x) => x.op === "arc").map((x) => x.args as number[]);
  assert.ok(arcs.length > 20);
  assert.ok(arcs.some((a) => a[0] < 1000) && arcs.some((a) => a[0] > 1100), "arcs before and after the first point");
  for (const a of arcs) { assert.equal(a[2], 50); assert.equal(a[3], Math.PI); }   // radius half the 100 px interval, upper half
});

test("price note: the label sits where the second click put it; older one-point notes as before", () => {
  const two = ops("price_note", [{ t: tAt(100), p: 150 }, { t: tAt(140), p: 200 }]);
  const lt = two.ops.filter((x) => x.op === "lineTo").map((x) => x.args as number[]);
  assert.ok(lt.some((a) => a[0] === 1400 && a[1] === 600), "line to the label point");
  const one = ops("price_note", [{ t: tAt(100), p: 150 }]);
  assert.ok(one.ops.some((x) => x.op === "lineTo" && (x.args as number[])[0] === 1014));
});

test("signpost: straight up or down to the second click; emoji on the anchor when chosen", () => {
  const down = drawingOf("signpost", [{ t: tAt(100), p: 150 }, { t: tAt(105), p: 120 }]);
  const g = TOOLS.signpost.geom(down, env(), xyOf(down)).segs[0];
  assert.deepEqual(g, [1000, 700, 1000, 760]);                      // vertical, to the second point's price (below)
  const { texts } = ops("signpost", [{ t: tAt(100), p: 150 }, { t: tAt(105), p: 180 }], { style: { color: "#2962ff", showEmoji: true, emoji: "🚀" } });
  assert.ok(texts.includes("🚀"));
});

test("pin: the note shows only while the pin is selected", () => {
  const pts = [{ t: tAt(100), p: 150 }];
  assert.deepEqual(ops("pin", pts, { text: "Watch this" }).texts, []);
  const sel = ops("pin", pts, { id: "pin-1", text: "Watch this" }, { selected: "pin-1" });
  assert.ok(sel.texts.includes("Watch this"));
});

test("bars pattern: two clicks; the copy is placed just after the source bars, opening at the first source open", () => {
  const pts = TOOLS.bars_pattern.build!([{ t: tAt(10), p: 0 }, { t: tAt(19), p: 0 }], { candles });
  assert.equal(pts.length, 3);
  assert.equal(pts[2].t, tAt(21));
  assert.equal(pts[2].p, candles[10].o);
});

test("Elliott waves: no label on the starting point", () => {
  const pts = [100, 160, 130, 190, 170, 220].map((p, i) => ({ t: tAt(10 + 10 * i), p }));
  const { texts } = ops("elliott_impulse", pts);
  assert.deepEqual(texts.filter((t) => t.trim()), ["(1)", "(2)", "(3)", "(4)", "(5)"]);
});
